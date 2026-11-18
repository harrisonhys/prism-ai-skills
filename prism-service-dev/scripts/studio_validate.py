#!/usr/bin/env python3
"""Read-only PRISM validation client. Never sends live-run or asset-write requests."""
import argparse
from dataclasses import dataclass
from decimal import Decimal
import json
from pathlib import Path
import sys
from urllib import error, parse, request


@dataclass(frozen=True)
class RawJSON:
    text: str


def read_json(path):
    """Keep source numeric tokens intact, including large integers and decimals."""
    text = Path(path).read_text(encoding='utf-8')
    json.loads(text, parse_float=Decimal, parse_constant=reject_constant)
    return RawJSON(text)


def reject_constant(value):
    raise ValueError('non-JSON numeric constant')


def encode(value):
    if isinstance(value, RawJSON):
        return value.text
    if isinstance(value, dict):
        return '{' + ','.join(json.dumps(k) + ':' + encode(v) for k, v in value.items()) + '}'
    if isinstance(value, list):
        return '[' + ','.join(encode(v) for v in value) + ']'
    return json.dumps(value, allow_nan=False)


class NoRedirect(request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ValueError('redirects are not allowed')


class Studio:
    def __init__(self, url, timeout):
        parts = parse.urlsplit(url)
        if (parts.scheme != 'http' or parts.hostname not in ('127.0.0.1', 'localhost', '::1')
                or parts.username or parts.password or parts.query or parts.fragment
                or parts.path not in ('', '/')):
            raise ValueError('use a loopback Studio URL without credentials, path, query or fragment')
        if not 0 < timeout <= 120:
            raise ValueError('timeout must be between 0 and 120 seconds')
        self.url = url.rstrip('/')
        self.timeout = timeout
        # No inherited outbound proxy and no redirect to a different destination.
        self.opener = request.build_opener(request.ProxyHandler({}), NoRedirect())

    def call(self, path, payload=None):
        if payload is None:
            if path not in ('/api/env', '/api/features', '/api/plugins'):
                raise ValueError('GET path is not allowed')
        elif path not in ('/api/validate', '/api/run') and not (
                path.startswith('/api/feature/') and path.endswith('/validate-jq')):
            raise ValueError('POST path is not allowed')
        req = request.Request(self.url + path,
                              data=encode(payload).encode() if payload is not None else None,
                              headers={'Content-Type': 'application/json'})
        with self.opener.open(req, timeout=self.timeout) as response:
            data = response.read(8 * 1024 * 1024 + 1)
            if len(data) > 8 * 1024 * 1024:
                raise ValueError('Studio response is too large')
            result = json.loads(data, parse_float=Decimal, parse_constant=reject_constant)
            if not isinstance(result, dict):
                raise ValueError('Studio response must be an object')
            return result

    def capabilities(self):
        env = self.call('/api/env')
        caps = env.get('validationCapabilities', {})
        if not isinstance(caps, dict) or caps.get('protocolVersion') != '1' or not all(
                caps.get(key) is True for key in (
                    'dryRunStopsBeforeNetwork', 'jqFieldScopes', 'draftConfig', 'mock')):
            raise ValueError('Studio validation protocol v1 is required; upgrade/restart Studio')
        return env


def parser():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--url', default='http://127.0.0.1:8080')
    ap.add_argument('--timeout', type=float, default=30)
    actions = ap.add_subparsers(dest='action', required=True)
    actions.add_parser('doctor')
    jq = actions.add_parser('jq')
    jq.add_argument('--feature', required=True)
    jq.add_argument('--plugin', required=True)
    jq.add_argument('--field', required=True)
    jq.add_argument('--expression', required=True, help='path to .jq expression')
    jq.add_argument('--input', help='optional sample input JSON')
    for action in ('compile', 'dry-run', 'mock'):
        cmd = actions.add_parser(action)
        cmd.add_argument('--feature', required=True)
        source = cmd.add_mutually_exclusive_group(required=True)
        source.add_argument('--draft', help='draft config JSON path; never saved by this helper')
        source.add_argument('--config', help='existing config name in Studio feature')
        if action == 'compile':
            continue
        cmd.add_argument('--method')
        cmd.add_argument('--path')
        cmd.add_argument('--body', help='sample request JSON path')
        cmd.add_argument('--headers', help='request headers as a JSON object of strings')
        cmd.add_argument('--query', help='query parameters as a JSON object of strings')
        cmd.add_argument('--expect-request', help='JSON containing method, url and/or body to assert')
        if action == 'mock':
            cmd.add_argument('--response', required=True, help='mock backend response JSON path')
            cmd.add_argument('--status', type=int, default=200)
            cmd.add_argument('--expect-response', help='expected final response JSON path')
            cmd.add_argument('--expect-failure', action='store_true', help='expect a failed pipeline with a checked response')
    return ap


def object_of_strings(path):
    value = json.loads(read_json(path).text)
    if not isinstance(value, dict) or not all(isinstance(v, str) for v in value.values()):
        raise ValueError('headers/query must be an object of strings')
    return value


def json_equal(actual, expected):
    """Compare JSON values without Python's True == 1 / False == 0 coercion."""
    if isinstance(actual, bool) or isinstance(expected, bool):
        return type(actual) is type(expected) and actual == expected
    if isinstance(actual, (int, Decimal)) and isinstance(expected, (int, Decimal)):
        return actual == expected
    if isinstance(actual, dict) and isinstance(expected, dict):
        return actual.keys() == expected.keys() and all(
            json_equal(actual[key], expected[key]) for key in actual)
    if isinstance(actual, list) and isinstance(expected, list):
        return len(actual) == len(expected) and all(
            json_equal(a, e) for a, e in zip(actual, expected))
    return type(actual) is type(expected) and actual == expected


def check_equal(actual, file):
    expected = json.loads(read_json(file).text, parse_float=Decimal)
    return json_equal(actual, expected)


def run(args):
    studio = Studio(args.url, args.timeout)
    studio.capabilities()  # Fail before any POST against old/unknown Studio versions.
    if args.action == 'doctor':
        features = studio.call('/api/features').get('features', [])
        plugins = studio.call('/api/plugins').get('types', [])
        return {'ok': True, 'operation': 'doctor', 'protocolVersion': '1',
                'features': [f['name'] for f in features], 'pluginCount': len(plugins)}
    if args.action == 'jq':
        payload = {'jq': Path(args.expression).read_text(encoding='utf-8'),
                   'plugin': args.plugin, 'field': args.field, 'usePredefinedFunctions': True}
        if args.input:
            payload['input'] = read_json(args.input)
        result = studio.call('/api/feature/' + parse.quote(args.feature, safe='') + '/validate-jq', payload)
        # Only structured status is emitted. Engine error strings can contain expanded secrets.
        return {'ok': result.get('ok') is True, 'operation': 'jq',
                'stage': result.get('stage', ''), 'problemCount': len(result.get('problems') or [])}
    payload = {'feature': args.feature}
    if args.draft:
        payload['draftConfig'] = read_json(args.draft)
    else:
        payload['config'] = args.config
    if args.action == 'compile':
        result = studio.call('/api/validate', payload)
        return {'ok': result.get('ok') is True, 'operation': 'compile'}
    if args.method:
        payload['method'] = args.method
    if args.path:
        payload['path'] = args.path
    if args.body:
        payload['body'] = read_json(args.body)
    for key in ('headers', 'query'):
        if getattr(args, key):
            payload[key] = object_of_strings(getattr(args, key))
    if args.action == 'mock':
        if args.expect_failure and not args.expect_response:
            raise ValueError('--expect-failure requires --expect-response')
        if not 100 <= args.status <= 599:
            raise ValueError('invalid mock HTTP status')
        payload['mock'] = {'status': args.status, 'body': read_json(args.response)}
    trace = studio.call('/api/run', payload)
    wanted_mode = 'mock' if args.action == 'mock' else 'dry_run'
    expected_status = 'error' if getattr(args, 'expect_failure', False) else 'ok'
    ok = trace.get('mode') == wanted_mode and trace.get('status') == expected_status
    steps = trace.get('steps') or []
    checks = {}
    if args.expect_request:
        expected = json.loads(read_json(args.expect_request).text, parse_float=Decimal)
        if not isinstance(expected, dict) or not expected or set(expected) - {'method', 'url', 'body'}:
            raise ValueError('request expectation must contain method, url and/or body')
        preview = trace.get('requestPreview')
        checks['request'] = isinstance(preview, dict) and all(k in preview and json_equal(preview[k], v) for k, v in expected.items())
    if getattr(args, 'expect_response', None):
        actual = None
        found = False
        for step in steps:
            output = step.get('output')
            if isinstance(output, dict) and 'responseBody' in output:
                actual, found = output['responseBody'], True
        checks['response'] = found and check_equal(actual, args.expect_response)
    report = {'ok': ok and all(checks.values()), 'operation': args.action,
              'mode': trace.get('mode'), 'status': trace.get('status'),
              'previewAvailable': isinstance(trace.get('requestPreview'), dict),
              'steps': [{'plugin': s.get('plugin'), 'phase': s.get('phase'), 'status': s.get('status')}
                        for s in steps], 'contractChecks': checks,
              'limits': ['dry-run stops before the first network step',
                         'mock skips collection_log_*; does not prove trace service behavior',
                         'without contractChecks, success only proves execution, not mapping correctness']}
    return report


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        report = run(args)
    except error.HTTPError as exc:
        report = {'ok': False, 'error': 'studio_http_error', 'httpStatus': exc.code}
    except (OSError, ValueError, TypeError, KeyError) as exc:
        # Never print raw HTTP bodies, expressions, aliases, trace data or exception messages.
        report = {'ok': False, 'error': type(exc).__name__,
                  'guidance': 'Check input JSON, loopback Studio URL and validation protocol v1; use Studio UI for redacted diagnostics.'}
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report['ok'] else 1


if __name__ == '__main__':
    sys.exit(main())

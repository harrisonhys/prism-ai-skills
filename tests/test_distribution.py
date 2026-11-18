"""Behavior tests for the portable PRISM skill; use isolated homes and servers."""
import contextlib
import json
import subprocess
import sys
import tempfile
import threading
import unittest
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HELPER = ROOT / 'prism-service-dev' / 'scripts' / 'studio_validate.py'
CAPABILITIES = {'protocolVersion': '1', 'dryRunStopsBeforeNetwork': True,
                'jqFieldScopes': True, 'draftConfig': True, 'mock': True}


def cli(script, *args):
    return subprocess.run([sys.executable, str(script), *map(str, args)],
                          capture_output=True, text=True, timeout=15)


@contextlib.contextmanager
def studio(capabilities=CAPABILITIES, result=None, redirect=False):
    calls = []
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass
        def do_GET(self):
            calls.append(('GET', self.path, None))
            if redirect:
                self.send_response(302)
                self.send_header('Location', '/api/live-run')
                self.end_headers()
                return
            self.send_response(200)
            self.end_headers()
            self.wfile.write(json.dumps({'mode': 'viewer', 'engineVersion': 'fixture',
                                         'validationCapabilities': capabilities}).encode())
        def do_POST(self):
            raw = self.rfile.read(int(self.headers['Content-Length']))
            payload = json.loads(raw)
            calls.append(('WIRE', self.path, raw.decode()))
            calls.append(('POST', self.path, payload))
            response = {'ok': True}
            if self.path == '/api/run':
                response = {'mode': 'mock' if 'mock' in payload else 'dry_run', 'status': 'ok',
                            'steps': [{'plugin': 'http_call', 'phase': 'main', 'status': 'skipped',
                                       'input': {'token': 'DO-NOT-PRINT-THIS'}}],
                            'requestPreview': {'method': 'POST', 'url': 'http://fixture.invalid',
                                               'headers': {'Authorization': 'DO-NOT-PRINT-THIS'},
                                               'body': payload.get('body')}}
            self.send_response(200)
            self.end_headers()
            self.wfile.write(json.dumps(result if result is not None else response).encode())
    server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield 'http://127.0.0.1:' + str(server.server_port), calls
    finally:
        server.shutdown()
        server.server_close()
        thread.join()


class DistributionTests(unittest.TestCase):
    def test_install_three_hosts_without_touching_real_home(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = cli(ROOT / 'install.py', '--target', 'all', '--home', tmp)
            self.assertEqual(result.returncode, 0, result.stderr)
            for host in ('.claude', '.agents', '.kiro'):
                self.assertTrue((Path(tmp)/host/'skills/prism-service-dev/SKILL.md').is_file())
            again = cli(ROOT / 'install.py', '--target', 'all', '--home', tmp)
            self.assertNotEqual(again.returncode, 0, 'existing installs must not be overwritten')

    def test_project_plan_does_not_write_anything(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = cli(ROOT/'install.py', '--target', 'codex', '--project', tmp, '--dry-run')
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(list(Path(tmp).iterdir()), [])

    def test_package_is_self_contained_and_no_workspace_secrets(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = cli(ROOT/'build.py', '--output', tmp)
            self.assertEqual(result.returncode, 0, result.stderr)
            archives = list(Path(tmp).glob('*.zip'))
            self.assertEqual(len(archives), 2)
            for archive in archives:
                with zipfile.ZipFile(archive) as z:
                    self.assertTrue(any(x.endswith('/SKILL.md') for x in z.namelist()))
                    self.assertFalse(any('/.env' in x or '/.git/' in x or '__pycache__' in x for x in z.namelist()))
                    self.assertFalse(any(x.startswith('/') or '..' in Path(x).parts for x in z.namelist()))

    def test_dry_run_posts_draft_preserves_integer_and_suppresses_payload(self):
        with tempfile.TemporaryDirectory() as tmp, studio() as (url, calls):
            draft = Path(tmp)/'draft.json'; draft.write_text('{"swagger":"2.0"}')
            body = Path(tmp)/'body.json'; body.write_text('{"id":9007199254740993}')
            result = cli(HELPER, '--url', url, 'dry-run', '--feature', 'fixture',
                         '--draft', draft, '--method', 'POST', '--path', '/test', '--body', body)
            self.assertEqual(result.returncode, 0, result.stderr)
            post = [x for x in calls if x[0] == 'POST']
            self.assertEqual(post[0][1], '/api/run')
            self.assertEqual(post[0][2]['body']['id'], 9007199254740993)
            self.assertIn('draftConfig', post[0][2])
            self.assertNotIn('DO-NOT-PRINT-THIS', result.stdout + result.stderr)
            report = json.loads(result.stdout)
            self.assertTrue(report['ok'])
            self.assertTrue(report['previewAvailable'])

    def test_old_studio_is_refused_before_run(self):
        with studio({}) as (url, calls):
            result = cli(HELPER, '--url', url, 'dry-run', '--feature', 'fixture', '--config', 'echo.json')
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse(any(x[0] == 'POST' for x in calls))

    def test_helper_does_not_expose_live_or_write_actions(self):
        for action in ('live-run', 'save', 'delete'):
            result = cli(HELPER, action)
            self.assertNotEqual(result.returncode, 0)
        result = cli(HELPER, '--url', 'http://example.com', 'doctor')
        self.assertNotEqual(result.returncode, 0)

    def test_jq_field_scope_is_forwarded(self):
        with tempfile.TemporaryDirectory() as tmp, studio() as (url, calls):
            expr = Path(tmp)/'condition.jq'; expr.write_text('select($custom_context.enabled)')
            result = cli(HELPER, '--url', url, 'jq', '--feature', 'fixture',
                         '--plugin', 'collection_log_validate', '--field', 'execution_criteria.jq',
                         '--expression', expr)
            self.assertEqual(result.returncode, 0, result.stderr)
            post = [x for x in calls if x[0] == 'POST'][0]
            self.assertEqual(post[2]['field'], 'execution_criteria.jq')
            self.assertEqual(post[2]['usePredefinedFunctions'], True)


    def test_contract_assertions_distinguish_booleans_from_numbers(self):
        trace = {'mode': 'mock', 'status': 'ok',
                 'requestPreview': {'method': 'POST', 'body': {'nested': [True]}},
                 'steps': [{'plugin': 'transform_response_body', 'phase': 'post', 'status': 'ok',
                            'output': {'responseBody': {'nested': [True]}}}]}
        with tempfile.TemporaryDirectory() as tmp, studio(result=trace) as (url, calls):
            response = Path(tmp)/'response.json'; response.write_text('{}')
            expected = Path(tmp)/'expected.json'; expected.write_text('{"nested":[1]}')
            req = Path(tmp)/'expected-request.json'; req.write_text('{"body":{"nested":[1]}}')
            result = cli(HELPER, '--url', url, 'mock', '--feature', 'fixture', '--config', 'echo.json',
                         '--response', response, '--expect-response', expected, '--expect-request', req)
            self.assertNotEqual(result.returncode, 0)
            checks = json.loads(result.stdout)['contractChecks']
            self.assertEqual(checks, {'request': False, 'response': False})

    def test_redirect_is_not_followed(self):
        with studio(redirect=True) as (url, calls):
            result = cli(HELPER, '--url', url, 'doctor')
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(len(calls), 1)

    def test_http_200_compile_failure_is_not_success_and_error_is_not_printed(self):
        with studio(result={'ok':False,'error':'DO-NOT-PRINT-THIS'}) as (url, calls):
            result = cli(HELPER, '--url', url, 'compile', '--feature', 'fixture', '--config', 'broken.json')
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse(json.loads(result.stdout)['ok'])
            self.assertNotIn('DO-NOT-PRINT-THIS', result.stdout+result.stderr)

    def test_raw_decimal_digits_reach_studio(self):
        with tempfile.TemporaryDirectory() as tmp, studio() as (url, calls):
            body = Path(tmp)/'body.json'; body.write_text('{"amount":0.12345678901234567890123456789}')
            result = cli(HELPER, '--url', url, 'dry-run', '--feature', 'fixture', '--config', 'echo.json', '--body', body)
            self.assertEqual(result.returncode, 0, result.stderr)
            wire = [x[2] for x in calls if x[0]=='WIRE'][0]
            self.assertIn('0.12345678901234567890123456789', wire)

    def test_all_target_install_preflights_existing_destination(self):
        with tempfile.TemporaryDirectory() as tmp:
            existing = Path(tmp)/'.agents/skills/prism-service-dev'; existing.mkdir(parents=True)
            (existing/'keep').write_text('keep')
            result = cli(ROOT/'install.py', '--target','all','--home',tmp)
            self.assertNotEqual(result.returncode,0)
            self.assertFalse((Path(tmp)/'.claude').exists())
            self.assertEqual((existing/'keep').read_text(),'keep')


    def test_release_build_needs_no_studio_checkout(self):
        import shutil
        with tempfile.TemporaryDirectory() as tmp:
            isolated = Path(tmp)/'standalone'
            isolated.mkdir()
            for name in ('build.py','install.py','README.md'):
                shutil.copy2(ROOT/name,isolated/name)
            shutil.copytree(ROOT/'prism-service-dev',isolated/'prism-service-dev',
                            ignore=shutil.ignore_patterns('__pycache__','*.pyc'))
            result = cli(isolated/'build.py','--output',isolated/'dist')
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertEqual(len(list((isolated/'dist').glob('*.zip'))),2)


    def test_reference_import_never_writes_through_destination_symlink(self):
        import shutil
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            isolated = root/'standalone'
            isolated.mkdir()
            for name in ('build.py','install.py','README.md'):
                shutil.copy2(ROOT/name,isolated/name)
            shutil.copytree(ROOT/'prism-service-dev',isolated/'prism-service-dev',
                            ignore=shutil.ignore_patterns('__pycache__','*.pyc'))
            studio_root = root/'studio'
            refs = ROOT/'prism-service-dev/references'
            for path in refs.glob('0[1-6]-*.md'):
                dest = studio_root/'agent'/path.name
                dest.parent.mkdir(parents=True,exist_ok=True)
                shutil.copy2(path,dest)
            for name,dest in {
                'plugins.json':'internal/plugincatalog/plugins.json',
                'engine-changes.md':'docs/ENGINE-CHANGES-2026-10-11.md',
                'engine-sync-testing.md':'docs/testing/engine-sync.tdd.md',
            }.items():
                target = studio_root/dest
                target.parent.mkdir(parents=True,exist_ok=True)
                shutil.copy2(refs/name,target)
            outside = root/'outside.txt'
            outside.write_text('keep outside unchanged')
            target = isolated/'prism-service-dev/references/01-anatomi-config.md'
            target.unlink()
            target.symlink_to(outside)
            result = cli(isolated/'build.py','--sync-from-studio',studio_root,'--check')
            self.assertNotEqual(result.returncode,0)
            self.assertEqual(outside.read_text(),'keep outside unchanged')


if __name__ == '__main__':
    unittest.main()

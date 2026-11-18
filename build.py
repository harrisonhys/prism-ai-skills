#!/usr/bin/env python3
"""Build standalone PRISM skill releases; optionally import references from Studio."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys
import zipfile

ROOT = Path(__file__).resolve().parent
NAME = 'prism-service-dev'
VERSION = '0.1.0'
SOURCE = ROOT / NAME
REFERENCE_FILES = (
    '01-anatomi-config.md', '02-katalog-plugin.md', '03-jq-alias.md',
    '04-konvensi.md', '05-resep.md', '06-sumber-dan-konflik.md',
    'plugins.json', 'engine-changes.md', 'engine-sync-testing.md',
)

AUTHORED = ['SKILL.md', 'agents/openai.yaml', 'scripts/studio_validate.py',
            'references/studio-validation.md', 'references/example-requests.md']


def render_reference(path):
    text = path.read_text(encoding='utf-8')
    return text.replace('../docs/ENGINE-CHANGES-2026-10-11.md', 'engine-changes.md').replace(
        '../agent/', '').replace('(testing/engine-sync.tdd.md)', '(engine-sync-testing.md)')


def import_references(studio_root):
    """Explicit maintenance operation; normal build/check never accesses Studio."""
    studio = Path(studio_root).expanduser().resolve(strict=True)
    origins = {
        **{name: studio / 'agent' / name for name in REFERENCE_FILES[:6]},
        'plugins.json': studio / 'internal/plugincatalog/plugins.json',
        'engine-changes.md': studio / 'docs/ENGINE-CHANGES-2026-10-11.md',
        'engine-sync-testing.md': studio / 'docs/testing/engine-sync.tdd.md',
    }
    # Read all inputs first so a missing source cannot cause a partial import.
    rendered = {name: render_reference(path) for name, path in origins.items()}
    destinations = {name: SOURCE / 'references' / name for name in rendered}
    for target in destinations.values():
        local_chain = [target, *target.parents]
        if (not target.resolve().is_relative_to(SOURCE.resolve()) or any(
                part.is_symlink() for part in local_chain if part.is_relative_to(SOURCE))):
            raise ValueError('symlink or escaped reference destination: ' + target.name)
    for name, content in rendered.items():
        destinations[name].write_text(content, encoding='utf-8')


def payload():
    items = {}
    for name in AUTHORED + ['references/' + x for x in REFERENCE_FILES]:
        path = SOURCE / name
        if path.is_symlink() or not path.resolve().is_relative_to(SOURCE.resolve()):
            raise ValueError('symlink or escaped skill source: ' + name)
        items[name] = path.read_bytes()
    # Every file link in the installed skill must stay inside this package.
    for name, data in items.items():
        if not name.endswith('.md'):
            continue
        for match in re.finditer(r'\[[^\]]+\]\(([^)]+)\)', data.decode()):
            link = match[1]
            if '://' in link or link.startswith('#'):
                continue
            resolved = (SOURCE / name).parent.joinpath(link.split('#')[0]).resolve()
            if not resolved.is_relative_to(SOURCE.resolve()) or resolved.relative_to(SOURCE).as_posix() not in items:
                raise ValueError('broken/nonportable reference in ' + name + ': ' + link)
    baseline = json.loads(items['references/plugins.json'])['engineVersionTested']
    manifest = {'name': NAME, 'version': VERSION, 'studioValidationProtocol': '1',
                'engineBaseline': baseline,
                'sha256': {name: hashlib.sha256(data).hexdigest() for name, data in sorted(items.items())}}
    items['release.json'] = (json.dumps(manifest, ensure_ascii=False, indent=2) + '\n').encode()
    return items


def archive(path, root, items):
    with zipfile.ZipFile(path, 'w') as z:
        for name, data in sorted(items.items()):
            info = zipfile.ZipInfo(root + '/' + name, date_time=(2026, 11, 18, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            z.writestr(info, data)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--sync-from-studio', type=Path, help='explicitly import baseline references from an existing Studio checkout')
    ap.add_argument('--check', action='store_true', help='validate local package files and portability without building')
    ap.add_argument('--output', type=Path, default=ROOT / 'dist')
    args = ap.parse_args(argv)
    try:
        if args.sync_from_studio:
            import_references(args.sync_from_studio)
        items = payload()
        if args.check:
            print('Standalone skill files and package links are valid.')
            return 0
        args.output.mkdir(parents=True, exist_ok=True)
        skill_zip = args.output / (NAME + '-' + VERSION + '.zip')
        bundle_zip = args.output / ('prism-ai-skills-' + VERSION + '.zip')
        archive(skill_zip, NAME, items)
        bundle = {NAME + '/' + k: v for k, v in items.items()}
        bundle['install.py'] = (ROOT / 'install.py').read_bytes()
        bundle['README.md'] = (ROOT / 'README.md').read_bytes()
        archive(bundle_zip, 'prism-ai-skills-' + VERSION, bundle)
        checksums = ''.join(hashlib.sha256(p.read_bytes()).hexdigest() + '  ' + p.name + '\n'
                            for p in (skill_zip, bundle_zip))
        (args.output / 'SHA256SUMS').write_text(checksums, encoding='ascii')
        print(json.dumps({'version': VERSION, 'archives': [str(skill_zip), str(bundle_zip)]}, indent=2))
        return 0
    except (OSError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())

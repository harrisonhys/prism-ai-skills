#!/usr/bin/env python3
"""Install the bundled PRISM skill for Claude Code, Codex or Kiro CLI."""
import argparse
import json
from pathlib import Path
import shutil
import sys
import tempfile

SKILL = 'prism-service-dev'
TARGETS = {'claude': '.claude/skills', 'codex': '.agents/skills', 'kiro': '.kiro/skills'}


def install(target, home, project=None, dry_run=False):
    source = Path(__file__).resolve().parent / SKILL
    if not (source / 'SKILL.md').is_file():
        raise ValueError('skill bundle missing; extract the complete distribution first')
    files = list(source.rglob('*'))
    if any(p.is_symlink() for p in files):
        raise ValueError('symlinks in skill sources are not supported')
    base = Path(project).expanduser().resolve(strict=True) if project else Path(home).expanduser().resolve()
    names = list(TARGETS) if target == 'all' else [target]
    destinations = [base / TARGETS[name] / SKILL for name in names]
    for dest in destinations:
        if dest.exists() or dest.is_symlink():
            raise ValueError('skill already exists at ' + str(dest) + '; back it up outside skills before upgrading')
        # Refuse symlinked parents to avoid writing into an unrelated checkout/home.
        if any(p.is_symlink() for p in (dest.parent, *dest.parent.parents) if p != base.parent):
            raise ValueError('symlinked installation parent is not supported')
    if dry_run:
        return destinations
    installed = []
    try:
        for dest in destinations:
            dest.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(prefix='.prism-install-', dir=dest.parent) as tmp:
                staged = Path(tmp) / SKILL
                shutil.copytree(source, staged, ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
                staged.rename(dest)
            installed.append(dest)
    except OSError:
        for dest in installed:
            shutil.rmtree(dest)
        raise
    return destinations


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--target', required=True, choices=[*TARGETS, 'all'])
    ap.add_argument('--home', type=Path, default=Path.home(), help='user home (override for isolated tests)')
    ap.add_argument('--project', type=Path, help='existing project root; otherwise install for the user')
    ap.add_argument('--dry-run', action='store_true')
    args = ap.parse_args(argv)
    try:
        paths = install(args.target, args.home, args.project, args.dry_run)
    except (OSError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    print(json.dumps({'installed': not args.dry_run, 'paths': [str(p) for p in paths]}, indent=2))
    return 0


if __name__ == '__main__':
    sys.exit(main())

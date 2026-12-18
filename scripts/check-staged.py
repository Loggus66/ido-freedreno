#!/usr/bin/env python3
"""Read-only check for accidental artifacts in the index or a delivery range."""
import argparse
import os
from pathlib import Path
import subprocess as sp
import sys

ROOT = Path(__file__).resolve().parents[1]
SUFFIXES = ('.log', '.tmp', '.bak', '.orig', '.rej', '.swp', '~', '.o', '.a', '.so',
            '.ko', '.pyc', '.dtb', '.dtbo', '.img', '.gz-dtb', '.zip', '.gz', '.xz',
            '.tar', '.zst', '.bundle', '.mbn', '.bin', '.core')


def problems(diff, ignored):
    for record in diff.split(b'\0'):
        if not record:
            continue
        added, removed, raw = record.split(b'\t', 2)
        path = Path(os.fsdecode(raw))
        if raw in ignored or path.parts[0] in ('work', 'out', '.tools', '.cache', 'inputs'):
            yield f'protected or ignored path {path!s}'
        elif path.name in ('Image', 'vmlinux', '.config', 'core') or path.name.endswith(SUFFIXES):
            yield f'possible temporary or generated file {path!s}'
        elif b'-' in (added, removed):
            yield f'binary diff {path!s}'


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base', help='compare index with a base commit instead of HEAD')
    args = parser.parse_args()
    base = [] if not args.base else [sp.check_output(
        ['git', 'rev-parse', '--verify', '--end-of-options', args.base + '^{commit}'],
        cwd=ROOT, text=True).strip()]
    ignored = sp.check_output(['git', 'ls-files', '-ci', '--exclude-standard', '-z'], cwd=ROOT)
    diff = sp.check_output(['git', 'diff', '--cached', '--no-renames', '--numstat', '-z',
                            *base, '--'], cwd=ROOT)
    errors = list(problems(diff, set(ignored.split(b'\0'))))
    if errors:
        sys.exit('\n'.join(errors))
    count = diff.count(b'\0')
    print(f'Checked {count} changed paths. Review names and text manually too.')

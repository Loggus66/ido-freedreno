#!/usr/bin/env python3
"""Read the Git checkpoint and checklist without running builds or changing status."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / 'evidence'
STATES = {'HOST', 'PARTIAL', 'BLOCKED', 'UNTESTED', 'PLAN'}


def git(*args):
    return subprocess.check_output(['git', '--no-optional-locks', *args], cwd=ROOT, text=True).strip()


def inventory():
    data = (EVIDENCE / 'CHECKLIST.md').read_text()
    rev, = re.findall(r'`([a-f0-9]{40})`', data)
    tasks = {}
    for line in data.splitlines():
        if not line.startswith('|') or line.startswith(('| ID |', '|---')):
            continue
        key, status, title, result, link = (x.strip() for x in line.strip('|').split('|'))
        if not re.fullmatch('[A-Z][0-9]{2}', key) or key in tasks or status not in STATES:
            raise ValueError(f'Invalid task: {line}')
        evidence = re.fullmatch(r'\[[^]]+\]\(([-A-Z0-9]+\.md)\)', link)
        if not title or not result or not evidence or not (EVIDENCE / evidence[1]).is_file():
            raise ValueError(f'Missing result or evidence: {line}')
        tasks[key] = dict(status=status, title=title, result=result, evidence=evidence[1])
    if not tasks:
        raise ValueError('Empty checklist')
    return rev, tasks


def snapshot():
    rev, tasks = inventory()
    branch = git('branch', '--show-current')
    head = git('rev-parse', 'HEAD')
    problems = []
    if branch != 'freedreno-6.1':
        problems.append('Проверь ветку или detached HEAD')
    if subprocess.run(['git', 'merge-base', '--is-ancestor', rev, head], cwd=ROOT).returncode:
        problems.append('Контрольная ревизия отсутствует в истории HEAD')
    else:
        paths = ['inputs', 'manifests', 'linux-overlay', 'android-overlay', 'patches',
                 'scripts', ':(exclude)scripts/resume.py']
        changed = set(git('diff', '--name-only', rev, '--', *paths).splitlines())
        changed.update(git('ls-files', '--others', '--exclude-standard', '--', *paths).splitlines())
        changed.update(git('diff', '--cached', '--name-only', '--', *paths).splitlines())
        if changed:
            problems.append('Изменились исходники или тесты. Перепроверь затронутые пункты: ' +
                            ', '.join(sorted(changed)[:10]))
    return dict(branch=branch, head=head, checkpoint=rev, problems=problems,
                worktree=git('status', '--short').splitlines(), tasks=tasks,
                next=(EVIDENCE / 'NEXT.md').read_text())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--json', action='store_true', help='machine-readable checkpoint')
    args = parser.parse_args()
    state = snapshot()
    if args.json:
        print(json.dumps(state, ensure_ascii=False, indent=2))
    else:
        print(state['branch'] or 'detached', state['head'], '• проверка', state['checkpoint'][:12])
        print('Рабочее дерево:', ', '.join(state['worktree']) or 'чисто')
        for problem in state['problems']:
            print('ВНИМАНИЕ', problem)
        print(state['next'])
        print('Чек-лист из evidence/CHECKLIST.md • проверки не перезапускались')
        for key, task in state['tasks'].items():
            print(key, task['status'].ljust(8), task['title'])
        print(dict(Counter(task['status'] for task in state['tasks'].values())))
    return int(bool(state['problems']))


if __name__ == '__main__':
    sys.exit(main())

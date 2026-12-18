#!/usr/bin/env python3
"""Check all changed Linux schemas and count unfiltered diagnostics on six ido DTBs."""
import argparse
from collections import Counter
from pathlib import Path
import subprocess
import sys
import tempfile

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--linux', type=Path, default=Path('work/linux'))
parser.add_argument('--out', type=Path, default=Path('out/kernel'))
args = parser.parse_args()
root = Path(__file__).resolve().parents[1]
bindings = Path('Documentation/devicetree/bindings')
overlay = root / 'linux-overlay'
files = {p.relative_to(overlay) for p in (overlay / bindings).rglob('*.yaml')}
for patch in (root / 'patches/linux').glob('*.patch'):
    for line in patch.read_text().splitlines():
        if line.startswith(f'+++ b/{bindings}/') and line.endswith('.yaml'):
            files.add(Path(line.removeprefix('+++ b/')))
dtbs = sorted((args.out / 'arch/arm64/boot/dts/qcom').glob('msm8939-xiaomi-ido-*.dtb'))
if len(dtbs) != 6:
    sys.exit(f'Expected six ido DTBs, found {len(dtbs)}')


def run(module, *params, **kwargs):
    return subprocess.run([sys.executable, '-c', f'from dtschema.{module} import main; main()',
                           *params], check=True, text=True, **kwargs)


run('doc_validate', *(args.linux / p for p in sorted(files)))
print(f'{len(files)} binding documents passed', flush=True)
with tempfile.TemporaryDirectory() as temp:
    schema = Path(temp) / 'schema.json'
    run('mk_schema', '-j', '-o', schema, args.linux / bindings)
    result = run('dtb_validate', '-s', schema, *dtbs, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
# dt-validate can exit successfully despite diagnostics. Keep full output for review.
print(result.stdout, end='')
lines = result.stdout.splitlines()
counts = Counter(line.split()[-1] for line in lines if 'from schema $id:' in line)
for name, count in counts.most_common():
    print(count, name)
print('DTB diagnostics:', sum('.dtb:' in line for line in lines))
sys.exit(int(bool(result.stdout.strip())))

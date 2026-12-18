#!/usr/bin/env python3
"""Exercise the handoff checker on temporary DTB copies only, without booting."""
from pathlib import Path
import subprocess
import sys
import tempfile

checker = Path(__file__).with_name('check-ido-handoff.py')
out = Path(sys.argv[1] if len(sys.argv) > 1 else 'out/kernel')
dtbs = sorted((out / 'arch/arm64/boot/dts/qcom').glob('msm8939-xiaomi-ido-*.dtb'))
if len(dtbs) != 6:
    sys.exit('Expected six ido DTBs')


def check(files, reason=None, layout=False):
    mode = ['--layout-only'] if layout else []
    result = subprocess.run([sys.executable, checker, *mode, *files], capture_output=True, text=True)
    if result.returncode != int(bool(reason)) or (reason and result.stderr.count(reason) != len(files)):
        sys.exit(f'unexpected result for {reason}: {result.stdout} {result.stderr}')


check(dtbs, layout=True)
check(dtbs, 'empty RAM or size placeholder')
with tempfile.TemporaryDirectory() as tmp:
    mock = Path(tmp) / 'synthetic.dtb'
    source = subprocess.check_output(['dtc', '-q', '-I', 'dtb', '-O', 'dts', dtbs[0]], text=True)
    source = source.replace('/dts-v1/;', '/dts-v1/;\n/memreserve/ 0x81000000 0x1000;', 1)
    subprocess.run(['dtc', '-q', '-I', 'dts', '-O', 'dtb', '-o', mock, '-'],
                   input=source, text=True, check=True)

    def put(node, prop, *cells):
        subprocess.run(['fdtput', '-t', 'x', mock, node, prop, *cells], check=True)

    put('/memory@80000000', 'reg', '0', '80000000', '0', '80000000')
    check([mock], 'cpu@101 missing cpu-release-addr')
    for cpu in ('0', '1', '2', '3', '101', '102', '103'):
        put('/cpus/cpu@' + cpu, 'cpu-release-addr', '0', '81000000')
    check([mock])
    for address, reason in [('81000001', 'bad release address'), ('81001000', 'outside /memreserve/'),
                            ('7ffffff8', 'outside RAM')]:
        put('/cpus/cpu@2', 'cpu-release-addr', '0', address)
        check([mock], reason)
    put('/reserved-memory/reserved@83000000', 'reg', '0', '83000000', '0', '1000000')
    check([mock], 'changed fixed reservations', layout=True)
print('Six static maps OK. Six raw handoffs rejected. Synthetic valid and invalid cases OK.')

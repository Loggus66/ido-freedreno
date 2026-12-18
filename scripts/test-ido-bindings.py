#!/usr/bin/env python3
"""Check all changed Linux schemas and count unfiltered diagnostics on six ido DTBs."""
import argparse
from collections import Counter
from pathlib import Path
import subprocess
import sys
import tempfile

from dtschema import DTValidator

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
qcom = Path('arch/arm64/boot/dts/qcom')
dtbs = sorted((args.out / qcom).glob('msm8939-xiaomi-ido-*.dtb'))
expected = {p.stem for p in (overlay / qcom).glob('msm8939-xiaomi-ido-*.dts')}
if len(expected) != 6 or {p.stem for p in dtbs} != expected:
    sys.exit('Expected one compiled DTB for each of the six ido variants')


def run(module, *params, **kwargs):
    return subprocess.run([sys.executable, '-c', f'from dtschema.{module} import main; main()',
                           *params], check=True, text=True, **kwargs)


def check_constraints(schema):
    """Mutate decoded nodes in memory, leaving the full-tree checks independent."""
    validator = DTValidator([str(schema)])
    for path in files:
        name = path.relative_to(bindings)
        if f'http://devicetree.org/schemas/{name}' not in validator.schemas:
            sys.exit(f'Changed binding absent from compiled schema: {name}')

    def positive(node):
        errors = list(validator.iter_errors(node))
        if errors:
            sys.exit(f'Unexpected control error: {errors[0].message}')

    def negative(node, binding, rule, path, prop=''):
        for error in validator.iter_errors(node):
            if (error.schema_file.endswith('/' + binding) and error.validator == rule and
                    list(error.absolute_path) == path and prop in error.message):
                return
        sys.exit(f'Missing expected {rule} diagnostic in {binding} for {path} {prop}')

    # This unmodified board is also produced by the Linux 6.1 dtbs target.
    # Only the root-level CPR contract is under test here.
    qcs, = validator.decode_dtb((args.out / qcom / 'qcs404-evb-1000.dtb').read_bytes())
    positive(qcs)
    for parent, key, prop in [('cpus', 'cpu@100', 'power-domains'),
                              ('cpus', 'cpu@101', 'power-domain-names'),
                              ('opp-table-cpu', 'opp-1094400000', 'required-opps')]:
        node = qcs[parent][key]
        original = node.pop(prop)
        negative(qcs, 'cpufreq/qcom-cpufreq-nvmem.yaml', 'required', [parent, key], prop)
        node[prop] = original

    ido, = validator.decode_dtb(dtbs[0].read_bytes())
    soc = ido['soc@0']
    usb = soc['usb@78d9000']
    if usb['status'] != ['disabled'] or usb['ahb-burst-config'] != 0:
        sys.exit('Review the USB controller state and burst override')
    positive(usb)
    usb['ahb-burst-config'] = 7
    positive(usb)
    usb['ahb-burst-config'] = 8
    negative(usb, 'usb/ci-hdrc-usb2.yaml', 'maximum', ['ahb-burst-config'])

    dsi = soc['display-subsystem@1a00000']['dsi@1a98000']
    del dsi['vdda-supply']
    negative(dsi, 'display/msm/dsi-controller-main.yaml', 'required', [], 'vdda-supply')
    bias = soc['i2c@78b6000']['regulator@3e']
    del bias['vccio-supply']
    negative(bias, 'regulator/xiaomi,ido-tps65132.yaml', 'required', [], 'vccio-supply')
    print('CPR, USB, DSI and bias schema controls passed')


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
    if result.stdout.strip():
        sys.exit(1)
    check_constraints(schema)

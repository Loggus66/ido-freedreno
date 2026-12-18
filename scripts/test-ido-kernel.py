#!/usr/bin/env python3
"""Check the linked image and each compiled ido DTB against the panel inventory."""
from pathlib import Path
import runpy
import subprocess
import sys

root = Path(__file__).resolve().parents[1]
out = Path(sys.argv[1] if len(sys.argv) > 1 else 'out/kernel')
boot = out / 'arch/arm64/boot'
subprocess.run(['gzip', '-t', boot / 'Image.gz'], check=True)
config = (out / '.config').read_text().splitlines()
for line in (root / 'linux-overlay/arch/arm64/configs/ido_freedreno_defconfig').read_text().splitlines():
    if line.startswith('CONFIG_'):
        assert line in config, line
symbols = subprocess.check_output(['aarch64-linux-gnu-nm', out / 'vmlinux'], text=True)
for symbol in ('ido_probe', 'a4xx_gpu_init', 'msm_dsi_host_init', 'tps65132_probe', 'gcc_msm8939_probe'):
    assert ' ' + symbol + '\n' in symbols, symbol

mdss = '/soc@0/display-subsystem@1a00000'
mdp = mdss + '/display-controller@1a01000'
dsi = mdss + '/dsi@1a98000'
panel = dsi + '/panel@0'
tx = dsi + '/ports/port@1/endpoint'
rx = panel + '/port/endpoint'
gpu = '/soc@0/gpu@1c00000'
bias = '/soc@0/i2c@78b6000/regulator@3e'


def check(profile):
    dtb = boot / 'dts/qcom' / ('msm8939-xiaomi-ido-' + profile['name'] + '.dtb')

    def get(node, prop, kind='u'):
        return subprocess.check_output(['fdtget', '-t', kind, dtb, node, prop], text=True).strip()

    for node in (gpu, mdss, dsi, mdss + '/phy@1a98300', '/soc@0/mmc@7824900',
                 '/soc@0/serial@78b0000', '/soc@0/i2c@78b6000'):
        assert get(node, 'status', 's') == 'okay', node
    assert get('/', 'compatible', 's') == 'xiaomi,ido qcom,msm8939'
    assert get(gpu, 'compatible', 's').startswith('qcom,adreno-405.0 ')
    assert get(gpu, 'iommus').split()[1::2] == ['1', '2']
    assert get(mdp, 'iommus').split()[1:] == ['4']
    for node in (gpu, mdp, dsi):
        assert get(node, 'clocks')
    tsens = '/soc@0/thermal-sensor@4a9000'
    calib = '/soc@0/qfprom@5c000/calib@a0'
    assert get(tsens, '#qcom,sensors') == '10'
    assert get(tsens, 'nvmem-cells') == get(calib, 'phandle')
    assert get(calib, 'reg') == '160 92'
    assert get(tx, 'remote-endpoint') == get(rx, 'phandle')
    assert get(rx, 'remote-endpoint') == get(tx, 'phandle')
    assert get(tx, 'data-lanes').split() == list(map(str, range(profile['lanes'])))
    assert get(panel, 'compatible', 's') == 'xiaomi,ido-' + profile['name']
    assert get(panel, 'reset-gpios').split()[1:] == ['25', '1']
    assert get(panel, 'vddio-supply') == get(dsi, 'vddio-supply')
    for supply, output, pin in [('vsp', 'outp', '97'), ('vsn', 'outn', '98')]:
        reg = bias + '/' + output
        assert get(panel, supply + '-supply') == get(reg, 'phandle')
        assert get(reg, 'enable-gpios').split()[1:] == [pin, '0']
        assert get(reg, 'regulator-max-microvolt') == '5000000'
    props = subprocess.check_output(['fdtget', '-p', dtb, panel], text=True).split()
    assert ('backlight' in props) == bool(profile['pwm'])
    if profile['pwm']:
        assert get(panel, 'backlight') == get('/backlight', 'phandle')
        assert get('/backlight', 'pwms').split()[1:] == ['0', str(profile['pwm'] * 1000)]
    print(dtb.name, 'OK')


for item in runpy.run_path(str(root / 'scripts/ido-panels.py'))['panels']():
    check(item)

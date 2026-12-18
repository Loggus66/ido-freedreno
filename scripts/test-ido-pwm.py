#!/usr/bin/env python3
"""Replay Linux 6.1 duty rounding for the built PWM DTBs without driving the PMIC."""
import hashlib
from pathlib import Path
import re
import subprocess as sp
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
PINS = {
    'drivers/leds/rgb/leds-qcom-lpg.c': '94238572316e96b3ead9991764373e4d36952583165561839e7e34a667bea5ed',
    'drivers/video/backlight/pwm_bl.c': '8feff2885e4c9451376051bd4444177434d8363b444adfd93cc3e86a14c9bbd4',
    'drivers/pwm/core.c': '5bac32b8fa634798c84fd946157ba2a186033ae00ec014f3cdcda8150120a35e',
    'include/linux/pwm.h': '2600a89283862c6acf8d055e28cd17666d70108fb46d11f56bdbed4b8d88abc1',
}


def pinned(path):
    data = (ROOT / 'work/linux' / path).read_bytes()
    if hashlib.sha256(data).hexdigest() != PINS[path]:
        sys.exit(f'Review the new PWM implementation before compiling {path}')
    return data.decode()


def function(src, signature):
    start = src.index(signature)
    return src[start:src.index('\n}\n', start) + 3]


def build(tmp):
    lpg, backlight, core, pwm = (pinned(path) for path in PINS)
    assert 'state->period = args.period;' in pwm and 'pwm->state = *state;' in core
    assert 'lpg_calc_duty(chan, state->duty_cycle);' in lpg
    assert 'state.duty_cycle = compute_duty_cycle(pb, brightness);' in backlight
    parts = re.findall(r'^#define LPG_(?:RESOLUTION|MAX_M)\s+\d+$', lpg, re.M)
    parts += re.findall(r'^static const unsigned int lpg_(?:clk_rates|pre_divs)\[\] = .*;', lpg, re.M)
    assert len(parts) == 4
    parts += [function(pwm, 'static inline void pwm_get_state('),
              function(backlight, 'static int compute_duty_cycle('),
              function(lpg, 'static int lpg_calc_freq('),
              function(lpg, 'static void lpg_calc_duty(')]
    (tmp / 'pwm-functions.inc').write_text('\n'.join(parts))
    sp.run(['cc', '-std=gnu11', '-Wall', '-Wextra', '-Werror', '-I', tmp,
            ROOT / 'tests/ido-pwm.c', '-o', tmp / 'pwm'], cwd=tmp, check=True)


def check(tmp):
    base = ROOT / 'out/kernel/arch/arm64/boot/dts/qcom'
    profiles = []
    for path in sorted(base.glob('msm8939-xiaomi-ido-*.dtb')):
        if 'backlight' not in sp.check_output(['fdtget', '-l', path, '/'], text=True).split():
            assert path.stem.endswith('nt35596-1080p-skuk')
            profiles.append('DCS')
            continue

        def cells(prop, node='/backlight', kind='u'):
            return sp.check_output(['fdtget', '-t', kind, path, node, prop], text=True).split()

        phandle, channel, period = cells('pwms')
        lpg = '/soc@0/spmi@200f000/pmic@1/pwm'
        assert [phandle] == cells('phandle', lpg) and channel == '0'
        assert cells('compatible', lpg, 's') == ['qcom,pm8916-pwm']
        assert cells('status', lpg, 's') == ['okay']
        levels = cells('brightness-levels')
        assert len(levels) == 11 and levels[0] == '0' and levels[-1] == '255'

        def replay(request):
            output = sp.check_output([tmp / 'pwm', str(request), *levels], cwd=tmp, text=True)
            actual, clock, divider, exponent, *codes = map(int, output.split())
            return actual, (clock, divider, exponent), codes

        actual, clock_config, codes = replay(period)
        assert len(codes) == 11 and codes == sorted(codes) and codes[0] == 0 and codes[1] > 0
        # These are regression checks for the saturation finding, not acceptance.
        first = codes.index(511)
        assert (actual, first) == {'40000': (26667, 8), '100000': (80000, 9)}[period]
        print(path.stem.removeprefix('msm8939-xiaomi-ido-'), period, '->', actual, 'ns', codes)
        # A counterfactual request only. Never edit the original DTB.
        same_period, same_clock, control = replay(actual)
        assert (same_period, same_clock) == (actual, clock_config)
        assert len(control) == 11 and control[0] == 0 and control[-1] == 511
        assert all(a < b for a, b in zip(control, control[1:]))
        print('  control at', actual, 'ns with same clock settings', control)
        profiles.append(period)
    assert sorted(profiles) == ['100000'] * 3 + ['40000'] * 2 + ['DCS']
    print('Reproduced upper-end saturation on five PWM tables. DCS excluded. No hardware tested.')


if __name__ == '__main__':
    if not __debug__:
        sys.exit('Run tests without Python optimization')
    with tempfile.TemporaryDirectory(dir=ROOT / 'work') as directory:
        build(Path(directory))
        check(Path(directory))

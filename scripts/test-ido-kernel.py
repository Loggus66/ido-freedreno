#!/usr/bin/env python3
"""Check the linked image and each compiled ido DTB against the panel inventory."""
from pathlib import Path
import runpy
import subprocess
import sys

if not __debug__:
    sys.exit('Run tests without Python optimization')
root = Path(__file__).resolve().parents[1]
out = Path(sys.argv[1] if len(sys.argv) > 1 else 'out/kernel')
boot = out / 'arch/arm64/boot'
subprocess.run(['gzip', '-t', boot / 'Image.gz'], check=True)
config = (out / '.config').read_text().splitlines()
for line in (root / 'linux-overlay/arch/arm64/configs/ido_freedreno_defconfig').read_text().splitlines():
    if line.startswith('CONFIG_'):
        assert line in config, line
symbols = subprocess.check_output(['aarch64-linux-gnu-nm', out / 'vmlinux'], text=True)
for symbol in ('ido_probe', 'a4xx_gpu_init', 'msm_dsi_host_init', 'tps65132_probe', 'gcc_msm8939_probe',
               'qcom_a53pll_probe', 'qcom_apcs_ipc_probe', 'qcom_apcs_msm8916_clk_probe',
               'qcom_smd_probe', 'qcom_smd_rpm_probe', 'qcom_smem_probe', 'qcom_hwspinlock_probe',
               'rpm_smd_clk_probe', 'rpmpd_probe', 'rpm_reg_probe', 'qcom_icc_rpm_smd_probe',
               'qcom_iommu_ctx_probe', 'qcom_iommu_device_probe', 'qcom_scm_probe',
               'msm8916_pinctrl_probe', 'lpg_probe', 'pwm_backlight_probe', 'mdp5_dev_probe',
               'dsi_dev_probe', 'dsi_phy_driver_probe', 'qup_i2c_probe', 'sdhci_msm_probe',
               'msm_serial_probe', 'qfprom_probe', 'tsens_probe', 'tps65132_ido_enable',
               'msm_serial_early_console_setup_dm', 'msm_uart_driver', 'vfat_fs_type',
               'init_nls_cp437', 'init_nls_iso8859_1', 'zram_init', 'loop_init'):
    assert ' ' + symbol + '\n' in symbols, symbol
for line in ('CONFIG_SERIAL_EARLYCON=y', 'CONFIG_EFI_PARTITION=y', 'CONFIG_MMC_BLOCK=y',
             'CONFIG_FAT_DEFAULT_CODEPAGE=437', 'CONFIG_FAT_DEFAULT_IOCHARSET="iso8859-1"',
             'CONFIG_ZRAM_DEF_COMP="lz4"', 'CONFIG_ZSMALLOC=y'):
    assert line in config, line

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
    uart = get('/aliases', 'serial0', 's')
    assert uart == '/soc@0/serial@78b0000'
    assert get('/chosen', 'stdout-path', 's') == 'serial0:115200n8'
    assert get(uart, 'compatible', 's') == 'qcom,msm-uartdm-v1.4 qcom,msm-uartdm'
    assert get(uart, 'reg', 'x') == '78b0000 200'
    pins = '/soc@0/pinctrl@1000000/'
    uart_pins = pins + 'blsp-uart2-default-state'
    assert get(uart, 'pinctrl-0') == get(uart_pins, 'phandle')
    assert get(uart_pins, 'pins', 's') == 'gpio4 gpio5'
    assert get(uart_pins, 'function', 's') == 'blsp_uart2'
    # of_device_make_bus_id() uses the node basename without reg and
    # the first translated address otherwise. Android depends on both.
    mmc = get('/aliases', 'mmc0', 's')
    assert mmc == '/soc@0/mmc@7824900'
    assert 'reg' not in subprocess.check_output(['fdtget', '-p', dtb, '/soc@0'], text=True).split()
    assert get('/soc@0', 'ranges', 'x') == '0 0 0 ffffffff'
    assert get(mmc, 'reg', 'x') == '7824900 11c 7824000 800'
    assert get(mmc, 'compatible', 's') == 'qcom,msm8916-sdhci qcom,sdhci-msm-v4'
    assert get(mmc, 'bus-width') == '8' and get(mmc, 'non-removable') == ''
    assert get(mmc, 'pinctrl-0') == get(pins + 'sdc1-default-state', 'phandle')
    # A DT fstab would take precedence over the first-stage ramdisk file.
    assert 'android' not in subprocess.check_output(['fdtget', '-l', dtb, '/firmware'], text=True).split()
    rpm = '/smd/rpm/rpm-requests/pm8916-regulators/'
    for supply, rail in [('vmmc', 'l8'), ('vqmmc', 'l5')]:
        assert get(mmc, supply + '-supply') == get(rpm + rail, 'phandle')
    for cluster in range(2):
        for core in range(4):
            addr = cluster * 256 + core
            cpu = f'/cpus/cpu@{addr:x}'
            assert int(get(cpu, 'reg')) == addr
            assert get(cpu, 'enable-method', 's') == 'spin-table'
            entry = f'/cpus/cpu-map/cluster{cluster}/core{core}'
            assert get(entry, 'cpu') == get(cpu, 'phandle')
    for consumer, address, sid, banks in [
        (mdp, '1ef0000', 17, [(4, 0x1e24000, 58)]),
        (gpu, '1f08000', 18, [(1, 0x1f09000, 241), (2, 0x1f0a000, 242)])
    ]:
        iommu = '/soc@0/iommu@' + address
        assert int(get(iommu, 'qcom,iommu-secure-id')) == sid
        start, base, size = map(int, get(iommu, 'ranges').split())
        expected = []
        for bank, physical, irq in banks:
            off = bank * 4096
            expected.extend([get(iommu, 'phandle'), str(bank)])
            node = iommu + f'/iommu-ctx@{off:x}'
            assert get(node, 'reg') == f'{off} 4096'
            assert start <= off <= start + size - 4096 and base + off - start == physical
            assert get(node, 'interrupts') == f'0 {irq} 4'
            assert get(node, 'compatible', 's') == 'qcom,msm-iommu-v1-ns'
        assert get(consumer, 'iommus').split() == expected
    table = gpu + '/opp-table'
    rates = [19200000, 220000000, 400000000, 465000000, 550000000]
    children = subprocess.check_output(['fdtget', '-l', dtb, table], text=True).split()
    assert set(children) == {f'opp-{r}' for r in rates}
    for rate in rates:
        opp = table + f'/opp-{rate}'
        assert get(opp, 'opp-hz') == f'0 {rate}'
        status = subprocess.check_output(['fdtget', '-d', 'okay', dtb, opp, 'status'], text=True)
        assert status.strip() == ('disabled' if rate > 220000000 else 'okay')
    assert get(dsi, 'clock-names', 's') == 'mdp_core iface bus byte pixel core'
    assert get(dsi, 'vdda-supply') == get(rpm + 'l2', 'phandle')
    assert get(bias, 'compatible', 's') == 'xiaomi,ido-tps65132 ti,tps65132'
    assert get(bias, 'vccio-supply') == get(dsi, 'vddio-supply') == get(rpm + 'l6', 'phandle')
    assert get(panel, 'vdd-supply') == get(rpm + 'l17', 'phandle')
    for node in (gpu, mdp, dsi):
        assert get(node, 'clocks')
    tsens = '/soc@0/thermal-sensor@4a9000'
    calib = '/soc@0/qfprom@5c000/calib@a0'
    assert get(tsens, '#qcom,sensors') == '10'
    assert get(tsens, 'nvmem-cells') == get(calib, 'phandle')
    assert get(calib, 'reg') == '160 92'
    for sensor, name in zip([5, 6, 7, 8, 9, 3], ['cpu0', 'cpu1', 'cpu2', 'cpu3', 'cpu4567', 'gpu']):
        zone = '/thermal-zones/' + name + '-thermal'
        trip = zone + '/trips/' + ('gpu-crit' if name == 'gpu' else 'trip1')
        assert get(zone, 'thermal-sensors') == get(tsens, 'phandle') + ' ' + str(sensor)
        assert get(zone, 'polling-delay') == '250'
        assert get(trip, 'type', 's') == 'critical' and get(trip, 'temperature') == '80000'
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
    # Ideal 28nm PLL ratios only. No CCF rounding or measured lock implied.
    pixel = profile['clock'] * 1000
    byte = pixel * 3 // profile['lanes']
    vco = byte * (4 if byte * 4 >= 350000000 else 8)
    assert 350000000 <= vco <= 750000000 and vco % pixel == 0
    print(dtb.name, 'OK, ideal pixel/byte/VCO Hz', pixel, byte, vco)


for item in runpy.run_path(str(root / 'scripts/ido-panels.py'))['panels']():
    check(item)

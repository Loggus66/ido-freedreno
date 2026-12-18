#!/usr/bin/env python3
"""Replay Android 11 memtrack errors and check the Linux 6.1 data boundary."""
import argparse
import hashlib
from pathlib import Path
import re
import subprocess as sp
import sys
import tempfile

from ido_refs import pinned_files

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'inputs/lineageos'


def android(tmp, fetch):
    def sources(cache, name):
        return pinned_files(ROOT / 'work' / cache, ROOT / f'manifests/{name}-SOURCES.tsv', fetch)

    adapter = sources('a06', 'LEGACY')['Memtrack.cpp'].decode()
    sources('a09', 'DISPLAY')
    refs = {k: v.decode() for k, v in sources('a11', 'MEMTRACK').items()}
    assert 'srcs: ["Memtrack.cpp"]' in refs['Android.bp']
    assert 'defaultPassthroughServiceImplementation<IMemtrack>()' in refs['service.cpp']
    assert 'getMemory_cb _hidl_cb' in refs['Memtrack.h']
    enums = re.findall(r'^enum Memtrack\w+ : uint32_t \{.*?^\};', refs['types.hal'], re.M | re.S)
    assert len(enums) == 3
    (tmp / 'enums.inc').write_text('\n'.join(e.replace('enum ', 'enum class ', 1) for e in enums))
    start = adapter.index('Return<void> Memtrack::getMemory(')
    (tmp / 'adapter.inc').write_text(adapter[start:adapter.index('\n}', start) + 2])
    client = refs['libmemtrack.cpp']
    structs = client[client.index('struct memtrack_proc_type {'):client.index('//TODO')]
    (tmp / 'client.inc').write_text(structs + client[client.index('static int memtrack_proc_get_type('):])

    flags = ['-Wall', '-Werror', '-I', SRC / 'hardware/libhardware/include',
             '-I', SRC / 'system/core/libcutils/include', '-I', SRC / 'system/core/libsystem/include']
    caf = ROOT / 'work/a09'
    sp.run(['cc', '-std=gnu11', *flags, '-DIDO_CAF_8916', '-DIDO_MEMTRACK_CLIENT', '-c',
            ROOT / 'tests/ido-memtrack.c', caf / 'kgsl.c', caf / 'memtrack_msm.c'], cwd=tmp, check=True)
    sp.run(['c++', '-std=c++17', *flags, '-I', tmp, ROOT / 'tests/ido-memtrack-client.cpp',
            'ido-memtrack.o', 'kgsl.o', 'memtrack_msm.o', '-Wl,--wrap=fopen', '-o', 'client'],
           cwd=tmp, check=True)
    sp.run([tmp / 'client'], cwd=tmp, check=True)


PINS = {
    'drivers/gpu/drm/msm/msm_gpu.c': 'b3bc3bd1e570c6010478a8829df9b82ca885f18ef170262ef05015aa8b0f9229',
    'drivers/gpu/drm/msm/msm_drv.c': '396d401463dbf4823da610c58dc718e0a0a269bf0b31521d87d10b4be41351ff',
    'drivers/gpu/drm/msm/msm_gem.c': '67f9cd341b539c13d37772ac7be9f3dafd03e7ad1091a34cce62a3eba67dc5d1',
    'drivers/gpu/drm/drm_prime.c': '71263f6c072610336a152b1db7b268919f0ab534c3bdd4ef94d0b1745bc12f11',
    'drivers/dma-buf/dma-buf.c': '60bbe58ce55c1c728841222c284012447c787e74f608b79558a0f43fb0e1ae12',
    'fs/proc/fd.c': '39d1faa4f3555d804a877666da63511af39d7a0ca928b0769f9293a021496d29',
}


def kernel(tmp):
    files = {}
    for name, digest in PINS.items():
        data = (ROOT / 'work/linux' / name).read_bytes()
        if hashlib.sha256(data).hexdigest() != digest:
            sys.exit(f'Review the fdinfo evidence before using {name}')
        files[Path(name).name] = data.decode()

    def function(name, signature):
        source = files[name]
        start = source.index(signature)
        return source[start:source.index('\n}', start) + 2]

    assert '.show_fdinfo = msm_fop_show_fdinfo' in files['msm_drv.c']
    assert 'if (!priv->gpu)' in function('msm_drv.c', 'static void msm_fop_show_fdinfo(')
    assert 'drm_gem_handle_create(file, obj, handle)' in function('msm_gem.c', 'int msm_gem_new_handle(')
    assert 'get_dma_buf(obj->dma_buf)' in files['drm_prime.c']
    assert 'get_dma_buf(dma_buf)' in function('drm_prime.c', 'static int drm_prime_add_buf_handle(')
    assert 'drm_prime_add_buf_handle(' in function('drm_prime.c', 'int drm_gem_prime_fd_to_handle(')
    assert 'ptrace_may_access(task, PTRACE_MODE_READ_FSCREDS)' in files['fd.c']
    assert 'file_inode(file)->i_ino' in files['fd.c']
    assert 'inode->i_ino = atomic64_add_return(1, &dmabuf_inode)' in files['dma-buf.c']
    config = (ROOT / 'out/kernel/.config').read_text().splitlines()
    for key in ('PROC_FS', 'DMA_SHARED_BUFFER', 'DRM_MSM'):
        assert f'CONFIG_{key}=y' in config
    assert '# CONFIG_DMABUF_SYSFS_STATS is not set' in config
    symbols = sp.check_output(['aarch64-linux-gnu-nm', ROOT / 'out/kernel/vmlinux'], text=True)
    for symbol in ('msm_gpu_show_fdinfo', 'msm_fop_show_fdinfo', 'dma_buf_show_fdinfo'):
        assert f' {symbol}\n' in symbols

    (tmp / 'fdinfo.inc').write_text(function('msm_gpu.c', 'void msm_gpu_show_fdinfo(') + '\n' +
                                    function('dma-buf.c', 'static void dma_buf_show_fdinfo('))
    sp.run(['cc', '-std=gnu11', '-Wall', '-Wextra', '-Werror', '-I', tmp,
            ROOT / 'tests/ido-fdinfo.c', '-o', 'fdinfo'], cwd=tmp, check=True)
    raw = sp.check_output([tmp / 'fdinfo'], cwd=tmp, text=True)
    drm, buf, named = [dict(line.split(':\t', 1) for line in part.splitlines())
                       for part in raw.split('\n\n')]
    assert drm == {'drm-driver': 'msm', 'drm-client-id': '7', 'drm-engine-gpu': '1000 ns',
                   'drm-cycles-gpu': '100', 'drm-maxfreq-gpu': '400000000 Hz'}
    assert buf == {'size': '8192', 'count': '4', 'exp_name': 'drm'}
    assert named == {**buf, 'name': 'optional label'}
    print('6.1 MSM fdinfo: five fields, no GEM sizes. DMA-BUF: size, count, exporter, optional name.')
    aliases(drm, buf)


def aliases(drm, buf):
    # Synthetic procfs keys for one stable instant. Both cases have two FDs
    # and two kernel references. The latter is held by the first process.
    for second_pid, expected_pss in [(123, 8192), (456, 4096)]:
        snapshot = {(123, 5): (42, buf), (second_pid, 6): (42, buf)}
        objects = {ino: int(row['size']) for ino, row in snapshot.values()}
        assert sum(int(row['size']) for _, row in snapshot.values()) == 16384
        assert sum(objects.values()) == 8192
        owners = {pid for pid, _ in snapshot}
        assert objects[42] // len(owners) == expected_pss
        assert objects[42] // int(buf['count']) != expected_pss

    # Two open DRM clients, identical counters, two DMA-BUF FDs in PID 123.
    # Either client could have exported the GEM object. Move the only GEM
    # handle between them, keeping the visible descriptors identical.
    def observation(exporter_pid):
        clients = {123: (drm, exporter_pid == 123),
                   456: ({**drm, 'drm-client-id': '8'}, exporter_pid == 456)}
        visible = {(pid, 3): fields for pid, (fields, _) in clients.items()}
        visible.update({(123, fd): {**buf, 'ino': '42'} for fd in (5, 6)})
        holders = {123} | {pid for pid, (_, has_handle) in clients.items() if has_handle}
        return visible, int(buf['size']) // len(holders)

    private, whole = observation(123)
    shared, half = observation(456)
    assert private == shared and (whole, half) == (8192, 4096)
    print('Two FDs: 16384 summed, 8192 unique. Same fdinfo admits shares of 8192 or 4096.')


if __name__ == '__main__':
    if not __debug__:
        sys.exit('Run tests without Python optimization')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fetch', action='store_true')
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(dir=ROOT / 'work') as directory:
        kernel(Path(directory))
        android(Path(directory), args.fetch)

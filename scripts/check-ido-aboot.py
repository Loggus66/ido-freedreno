#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Regression checks for the reviewed ido MIUI A32 paths. No firmware execution."""
import gzip
import hashlib
from pathlib import Path
import runpy
import struct
import subprocess
import zlib

from capstone import Cs, CS_ARCH_ARM, CS_MODE_ARM
from capstone.arm import ARM_OP_IMM, ARM_REG_R0, ARM_REG_R4, ARM_REG_R5, ARM_REG_R6

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / 'work/k10'
BUILD = ROOT / 'out/kernel/arch/arm64/boot'
BASE = 0x8f600000 - 0x8000  # ELF VA minus file offset for the executable LOAD
MD = Cs(CS_ARCH_ARM, CS_MODE_ARM)
MD.detail = True


def require(ok, msg):
    if not ok:
        raise SystemExit(msg)


def pinned(name, digest):
    data = (CACHE / name).read_bytes()
    require(hashlib.sha256(data).hexdigest() == digest, f'unreviewed {name}')
    return data


def word(data, pos):
    return struct.unpack_from('<I', data, pos)[0]


def pointer(data, pos):
    dest = word(data, pos) - BASE
    require(0x8000 <= dest < 0x819e0, f'bad file pointer at {pos:#x}')
    return dest


def string(data, pos):
    return data[pos:data.index(b'\0', pos, pos + 80)].decode('ascii')


def ins(data, pos, mnemonic):
    inst, = MD.disasm(data[pos:pos+4], pos)
    require(inst.mnemonic == mnemonic, f'unexpected instruction at {pos:#x}')
    return inst


def jump(data, pos, index):
    # A32 PC points two words ahead. The table entries are absolute VAs.
    require(word(data, pos) == 0x979ff103, f'expected ldrls pc at {pos:#x}')
    bound = ins(data, pos-4, 'cmp').operands[1].imm
    require(0 <= index <= bound, f'out of range at {pos:#x}')
    return pointer(data, pos + 8 + 4 * index)


def descriptor(data, case):
    # Only track literal assignments in these straight-line case bodies.
    regs, fields = {}, {}
    wanted = {(ARM_REG_R4, 0), (ARM_REG_R6, 0x100), (ARM_REG_R6, 0x108)}
    for inst in MD.disasm(data[case:case+0x100], case):
        op = inst.operands
        if inst.mnemonic == 'add' and op[0].reg == ARM_REG_R0:
            regs.pop(ARM_REG_R0, None)
            continue
        if inst.mnemonic == 'bl':
            regs.clear()
        elif inst.mnemonic in ('movw', 'mov') and op[1].type == ARM_OP_IMM:
            regs[op[0].reg] = op[1].imm
        elif inst.mnemonic == 'movt':
            reg = op[0].reg
            if reg in regs:
                regs[reg] = (op[1].imm << 16) | (regs[reg] & 0xffff)
        elif inst.mnemonic == 'str':
            key = op[1].mem.base, op[1].mem.disp
            if key in wanted:
                fields[key] = regs[op[0].reg]
        elif inst.mnemonic == 'b' and op[0].imm == 0xa02c:
            break
        else:
            raise SystemExit(f'unreviewed case instruction at {inst.address:#x}')
    else:
        raise SystemExit(f'unterminated case {case:#x}')
    return (fields[ARM_REG_R4, 0] - BASE, fields[ARM_REG_R6, 0x100],
            fields[ARM_REG_R6, 0x108] - BASE)


def panels(data):
    for pos, target in [(0x9d68, 0x2e61c), (0x2e65c, 0x9ea4), (0x9ef4, 0x2f150),
                        (0x2129c, 0x20ef8), (0x2e53c, 0x87a4)]:
        require(ins(data, pos, 'bl').operands[0].imm == target, hex(pos))
    profiles = runpy.run_path(str(ROOT / 'scripts/ido-panels.py'))
    supplied = {p['node'] for p in profiles['panels']()}
    nodes = subprocess.check_output(['fdtget', '-l', CACHE / 'stock-msm8939.dtb',
                                     profiles['MDP']], text=True).splitlines()
    stock = {n for n in nodes if n.startswith('qcom,mdss_dsi_') and
             n.endswith('_video') and '_sim_' not in n}
    names = {word(data, p + 64): string(data, p) for p in range(0x6fc58, 0x6fc58+22*68, 68)}
    require(set(names) == set(range(22)), 'explicit selector map changed')
    require(ins(data, 0x9fc8, 'cmp').operands[1].imm == 11, 'board type')
    subtype_base = ins(data, 0x9fd8, 'sub').operands[2].imm
    path = jump(data, 0x9fe8, 11 - subtype_base)
    require(path == 0xa0d4, 'unexpected subtype handler')
    require(ins(data, path+20, 'cmp').operands[1].imm == 5, 'retry bound')
    auto = set()
    for i, expected in enumerate((0x23c, 0x5596, 0x83940f, 0x5521, 0x1285, 0x9881)):
        handler = jump(data, path+24, i)
        pid = ins(data, handler, 'mov').operands[1].imm
        require(ins(data, handler+4, 'mov').operands[1].imm == i and
                word(data, handler+8) == 0xe5872000 and
                ins(data, handler+12, 'b').operands[0].imm == 0xa09c, 'retry index')
        case = jump(data, 0x9f44, pid)
        desc, sig, config = descriptor(data, case)
        name = string(data, pointer(data, desc))
        require(sig == expected and string(data, pointer(data, desc+4)) == 'dsi:0:'
                and word(data, desc+48) & 0x1a == 0 and not word(data, desc+60), name)
        auto.add(name)
        packets = []
        for j in range(word(data, config+0xb4)):
            p = config + 0x50 + 16*j
            dest = pointer(data, p+4)
            packets.append(data[dest:dest+word(data, p)].hex())
        print(i, pid, f'{handler:#x} {case:#x} {desc:#x} {config:#x}', names[pid],
              name, hex(sig), *packets)
    otm = 'qcom,mdss_dsi_otm1285a_tianma_720p_video'
    skuk = 'qcom,mdss_dsi_nt35596_1080p_skuk_video'
    require(len(stock) == 7 and supplied == stock - {otm} and auto == stock - {skuk},
            'inconsistent panel sets')
    print('Stock DTB 7, supplied DTB 6 (no OTM), conditional auto list 6 (no SKUK)')


def check_appended(image):
    compressed = (BUILD / 'Image.gz').read_bytes()
    files = sorted((BUILD / 'dts/qcom').glob('msm8939-xiaomi-ido-*.dtb'))
    require(len(files) == 6, 'expected six ido DTBs')
    for dtb in [CACHE / 'stock-msm8939.dtb', *files]:
        for key, expected in [('qcom,msm-id', 'ef 30000 f1 30000 107 30000'),
                              ('qcom,board-id', '1000b b 2000b b'), ('qcom,pmic-id', '-')]:
            value = subprocess.check_output(['fdtget', '-tx', '-d', '-', dtb, '/', key],
                                            text=True).strip()
            require(value == expected, f'{dtb} {key} mismatch')
        if dtb in files:
            blob = dtb.read_bytes()
            stream = zlib.decompressobj(31)
            require(stream.decompress(compressed + blob) == image and stream.eof and
                    stream.unused_data == blob and
                    struct.unpack_from('>II', blob) == (0xd00dfeed, len(blob)), dtb.name)
    print(f'Six separate gzip + FDT boundaries at {len(compressed):#x}, identical board keys')


def placement(data, boot):
    for pos, target in [(0x288a8, 0x52c10), (0x28b88, 0x52aa8), (0x288f8, 0x273f8),
                        (0x28aa8, 0x1de44), (0x28abc, 0x1df10), (0x28a40, 0x1d2a8),
                        (0x27f98, 0x1e61c)]:
        require(ins(data, pos, 'bl').operands[0].imm == target, hex(pos))
    require(ins(data, 0x289e4, 'ldr').operands[1].mem.disp == 40 and
            ins(data, 0x289f4, 'bne').operands[0].imm == 0x28a84, 'dt_size branch')
    magic = (ins(data, 0x288dc, 'movw').operands[1].imm |
             ins(data, 0x288e0, 'movt').operands[1].imm << 16)
    page = word(boot, 36)
    old = gzip.decompress(boot[page:page+word(boot, 8)])
    image = (BUILD / 'Image').read_bytes()
    check_appended(image)
    require(word(old, 56) == word(image, 56) == magic == 0x644d5241, 'ARM64 magic')
    require(b'mdss_mdp' not in boot[64:576] and word(boot, 40) == 0xc6000, 'boot header')
    offsets = []
    for pos, field in [(0x2745c, 12), (0x2742c, 20), (0x27444, 32)]:
        dst, src, add = ins(data, pos, 'add').operands
        val, mem = ins(data, pos+4, 'str').operands
        require(dst.reg == src.reg == val.reg == ARM_REG_R0 and add.type == ARM_OP_IMM
                and mem.mem.base == ARM_REG_R5 and mem.mem.disp == field, hex(pos))
        offsets.append(add.imm)
    kernel, ramdisk, tags = offsets
    print(f'ARM64 relative to RAM base: kernel={kernel:#x} ramdisk={ramdisk:#x} tags={tags:#x}')
    require(offsets == [0x80000, 0x2000000, 0x1e00000], 'unexpected layout')
    text, size = struct.unpack_from('<QQ', image, 8)
    print('Image SHA256', hashlib.sha256(image).hexdigest())
    print(f'Stock text_offset={word(old, 8):#x}, built text_offset={text:#x} size={size:#x}')
    require(size and kernel + size <= tags < ramdisk, 'revisit kernel placement')
    # Enumerate both residues of a MiB-aligned RAM base modulo 2 MiB.
    residues = [(base + kernel - text) % (2 << 20) for base in (0, 1 << 20)]
    require(0 not in residues, 'alignment result changed, review K14')
    print('K14 reproduced alignment conflict. STOP before device boot. K10 remains blocked.')


if __name__ == '__main__':
    loader = pinned('emmc_appsboot.mbn', '54a5eea636f6b72b43eda14b1454ce5639b9f9b9394c144fbcd8e12c648862da')
    stock_boot = pinned('boot.img', '85611ea85349e95722bb4af65d9aef3c6a2b90573470a7b2581b1a16bff14591')
    pinned('stock-msm8939.dtb', '9eb69a546bb240846d35e01a6c22014b23dcfcc476f9308f286f6d8aa7e852b0')
    panels(loader)
    placement(loader, stock_boot)

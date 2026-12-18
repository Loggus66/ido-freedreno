#!/usr/bin/env bash
set -euo pipefail

root=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
cd "$root"
sha256sum -c manifests/INPUTS.sha256 --quiet
python3 - "$root" <<'PY'
import csv
import hashlib
import json
from pathlib import Path
import sys
root = Path(sys.argv[1])
with (root / "manifests/GRAPHICS-BLOBS.tsv").open() as stream:
    rows = list(csv.DictReader(stream, delimiter="\t"))
assert len(rows) == 55, len(rows)
assert sum(row["format"].startswith("ELF32 ARM") for row in rows) == 26
assert sum(row["format"].startswith("ELF64 AArch64") for row in rows) == 27
assert sum(row["format"] == "data" for row in rows) == 2
assert sum(row["sha1_matches"] == "true" for row in rows) == 29
assert sum(row["sha1_matches"] == "false" for row in rows) == 25
assert sum(row["sha1_matches"] == "unknown" for row in rows) == 1
with (root / "manifests/DOWNLOADS.json").open() as stream:
    downloads = json.load(stream)
large = sum(downloads[key]["size"] for key in ("linux", "node", "jdk", "ghidra"))
assert large == downloads["large_archive_total_bytes"], large
with (root / "manifests/IMAGES.tsv").open() as stream:
    images = list(csv.DictReader(stream, delimiter="\t"))
assert len(images) == 1
for image in images:
    path = root / image["path"]
    assert path.stat().st_size == int(image["bytes"])
    assert hashlib.sha256(path.read_bytes()).hexdigest() == image["sha256"]
required = [
    "inputs/lineageos/external/mesa3d/src/gallium/drivers/freedreno/a4xx/fd4_screen.c",
    "inputs/lineageos/external/mesa3d/src/freedreno/drm/msm_device.c",
    "inputs/lineageos/hardware/qcom/display/msm8909/Android.mk",
    "inputs/lineageos/kernel/xiaomi/msm8916/arch/arm/boot/dts/qcom/msm8939-qrd-ido.dts",
    "inputs/lineageos/kernel/xiaomi/msm8916/drivers/gpu/msm/kgsl.c",
    "inputs/lineageos/kernel/xiaomi/msm8916/drivers/video/msm/mdss/mdss_mdp.c",
]
for name in required:
    assert (root / name).is_file(), name
broken = [str(path) for path in (root / "inputs").rglob("*") if path.is_symlink() and not path.exists()]
assert not broken, "\n".join(broken)
print(f"verified 55 graphics artifacts, {large} pinned large-download bytes, required display sources, and no broken input symlinks")
PY

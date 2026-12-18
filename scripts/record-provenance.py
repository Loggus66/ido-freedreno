#!/usr/bin/env python3
import hashlib
import os
from pathlib import Path
import re
import subprocess
import sys

if len(sys.argv) != 3:
    raise SystemExit(f"usage: {sys.argv[0]} /absolute/lineageos/18_1 /absolute/bootstrap-repo")
src = Path(sys.argv[1]).resolve()
dest = Path(sys.argv[2]).resolve()
inputs = dest / "inputs"
manifests = dest / "manifests"
manifests.mkdir(parents=True, exist_ok=True)


def digest(path, algorithm):
    value = hashlib.new(algorithm)
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(chunk)
    return value.hexdigest()


def git(repo, *args):
    return subprocess.run(
        ["git", "-C", str(src / repo), *args],
        check=True,
        stdout=subprocess.PIPE,
        text=True,
    ).stdout


lineage_repos = [
    "external/mesa3d",
    "external/libdrm",
    "hardware/qcom/display",
    "hardware/libhardware",
    "hardware/interfaces",
    "frameworks/native",
    "system/core",
    "device/xiaomi/ido",
    "device/cyanogen/msm8916-common",
    "kernel/xiaomi/msm8916",
]
repo_roots = [(repo, inputs / "lineageos" / repo) for repo in lineage_repos]
repo_roots.append(("vendor/xiaomi/ido", inputs / "vendor/xiaomi/ido"))
source_rows = ["repository\tcommit\tcopied_files\tremote"]
patch_parts = []
for repo, root in repo_roots:
    copied = {
        p.relative_to(root).as_posix()
        for p in root.rglob("*")
        if p.is_file() or p.is_symlink()
    }
    commit = git(repo, "rev-parse", "HEAD").strip()
    remotes = git(repo, "remote").splitlines()
    remote = ""
    if remotes:
        selected = "github" if "github" in remotes else remotes[0]
        remote = git(repo, "remote", "get-url", selected).strip()
    changed = set(git(repo, "diff", "--name-only", "HEAD", "--").splitlines())
    relevant = sorted(copied & changed)
    if relevant:
        patch = git(
            repo,
            "diff",
            f"--src-prefix=a/{repo}/",
            f"--dst-prefix=b/{repo}/",
            "HEAD",
            "--",
            *relevant,
        )
        patch_parts.append(patch)
    source_rows.append(f"{repo}\t{commit}\t{len(copied)}\t{remote}")
(manifests / "SOURCES.tsv").write_text("\n".join(source_rows) + "\n")
(manifests / "SNAPSHOT-CHANGES.patch").write_text("".join(patch_parts))

pinned = {}
proprietary_list = inputs / "lineageos/device/xiaomi/ido/proprietary-files.txt"
for line in proprietary_list.read_text().splitlines():
    line = line.strip()
    if not line or line.startswith("#"):
        continue
    paths, separator, expected = line.partition("|")
    if not separator or not re.fullmatch(r"[0-9a-fA-F]{40}", expected):
        continue
    for name in paths.split(":"):
        pinned[name] = expected.lower()

blob_rows = ["path\tbytes\tmd5\tpinned_sha1\tsha1_matches\tsha256\tformat\tdt_needed"]
blob_root = inputs / "vendor/xiaomi/ido/proprietary"
for path in sorted(p for p in blob_root.rglob("*") if p.is_file()):
    relative = path.relative_to(blob_root).as_posix()
    data = path.read_bytes()
    fmt = "data"
    needed = ""
    if data[:4] == b"\x7fELF" and len(data) >= 20:
        elf_class = {1: "ELF32", 2: "ELF64"}.get(data[4], f"ELF-class-{data[4]}")
        endian = {1: "little", 2: "big"}.get(data[5])
        if endian:
            machine = int.from_bytes(data[18:20], endian)
            machine_name = {40: "ARM", 183: "AArch64"}.get(machine, str(machine))
            fmt = f"{elf_class} {machine_name} {endian}-endian"
        dynamic = subprocess.run(
            ["readelf", "-d", str(path)],
            check=False,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
        ).stdout
        needed = ",".join(re.findall(r"\(NEEDED\).*\[([^]]+)\]", dynamic))
    md5 = digest(path, "md5")
    sha1 = digest(path, "sha1")
    expected = pinned.get(relative, "")
    matches = str(expected == sha1).lower() if expected else "unknown"
    blob_rows.append(
        f"{relative}\t{path.stat().st_size}\t{md5}\t{expected}\t{matches}\t{digest(path, 'sha256')}\t{fmt}\t{needed}"
    )
(manifests / "GRAPHICS-BLOBS.tsv").write_text("\n".join(blob_rows) + "\n")

image_rows = ["path\tbytes\tsha256\torigin\tpurpose"]
image = inputs / "images/ido-Image.gz-dtb"
if image.is_file():
    origin = src / "out/target/product/ido/obj/KERNEL_OBJ/arch/arm64/boot/Image.gz-dtb"
    image_rows.append(
        f"{image.relative_to(dest).as_posix()}\t{image.stat().st_size}\t{digest(image, 'sha256')}\t{origin}\t"
        "Built downstream 3.10.108 kernel with appended DTB; inspect boot payload and compare panel/SoC data. "
        "No boot.img was present in the build output, so none is included or claimed."
    )
(manifests / "IMAGES.tsv").write_text("\n".join(image_rows) + "\n")

checksum_rows = []
for path in sorted(p for p in inputs.rglob("*") if p.is_file()):
    checksum_rows.append(f"{digest(path, 'sha256')}  {path.relative_to(dest).as_posix()}")
(manifests / "INPUTS.sha256").write_text("\n".join(checksum_rows) + "\n")

print(f"recorded {len(repo_roots)} source repositories, {len(blob_rows) - 1} graphics files, and {len(checksum_rows)} input checksums")

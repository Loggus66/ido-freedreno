#!/usr/bin/env python3
"""Verify retained binaries and print static dependencies crossing the EGL cut."""
import csv
import hashlib
from pathlib import Path
import re
import subprocess

root = Path(__file__).resolve().parents[1]
with (root / 'manifests/GRAPHICS-BLOBS.tsv').open() as f:
    rows = list(csv.DictReader(f, delimiter='\t'))
egl = {Path(row['path']).name for row in rows if '/egl/' in row['path']}
count = 0
for row in rows:
    path = root / 'inputs/vendor/xiaomi/ido/proprietary' / row['path']
    if hashlib.sha256(path.read_bytes()).hexdigest() != row['sha256']:
        raise SystemExit('hash mismatch ' + str(path))
    if path.suffix != '.so':
        continue
    text = subprocess.check_output(['readelf', '-h', '-d', '-W', path], text=True,
                                   env={'PATH': '/usr/bin:/bin', 'LC_ALL': 'C'})
    machine = 'AArch64' if '/lib64/' in row['path'] else 'ARM'
    assert re.search(r'Machine:\s+' + machine + r'\s', text), path
    needed = re.findall(r'\(NEEDED\).*?\[(.*?)\]', text)
    assert ','.join(needed) == row['dt_needed'], path
    if '/egl/' not in row['path'] and egl.intersection(needed):
        print('Direct dependency on proprietary EGL', path.relative_to(root),
              row['sha256'], sorted(egl.intersection(needed)))
    count += 1
print('Verified', len(rows), 'hashes and', count, 'ELF dependency lists')

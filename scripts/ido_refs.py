"""Read hash-pinned binary or text references, fetching only on request."""
import base64
import csv
import hashlib
import subprocess as sp
import sys


def pinned_files(cache, manifest_path, fetch):
    cache.mkdir(parents=True, exist_ok=True)
    sources = {}
    with manifest_path.open() as manifest:
        for row in csv.DictReader(manifest, delimiter='\t'):
            path = cache / row['file']
            missing = not path.exists()
            if missing and not fetch:
                sys.exit(f'{path} missing. Run with --fetch to cache pinned text files.')
            data = sp.check_output(['curl', '-q', '-fsSL', '--proto', '=https',
                                    '--max-time', '30', '--max-filesize', '300000',
                                    row['url']]) if missing else path.read_bytes()
            # Gitiles serves raw file contents as base64. Pin and cache
            # the decoded source so a local checkout can supply it too.
            if missing and row['url'].endswith('?format=TEXT'):
                data = base64.b64decode(data, validate=True)
            if hashlib.sha256(data).hexdigest() != row['sha256']:
                sys.exit(f'SHA-256 mismatch for {path.name}')
            if missing:
                with path.open('xb') as f:
                    f.write(data)
            sources[path.name] = data
    return sources

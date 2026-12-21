#!/usr/bin/env python3
"""Add the shared reach dataset and engine to a built site.

    python3 pipeline/fetch_reach.py [--dist dist]            # build step: download, verify, install
    python3 pipeline/fetch_reach.py --pin reach-data-v1      # maintainer: print a new data/reach-data.lock.json

The dataset (docs/reach-data.md in Torehan06/transit-reach) is published as a GitHub release. Which release and which
bytes are used is fixed by data/reach-data.lock.json (tag + sha256 of every asset): the build fails if a downloaded asset
does not hash to the pinned value, so a release can never change underneath the site.

Installed into <dist>:
    reach/v<N>/index.json, reach/v<N>/<city>/{manifest,stations,lines}.json, walk.bin, pop.bin   (the tar's reach/ tree)
    ui/reach-engine.js                                                                           (the engine ES module)
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOCK = ROOT / 'data' / 'reach-data.lock.json'


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def download(repo: str, tag: str, name: str, dest: Path, local: Path | None) -> Path:
    out = dest / name
    if local is not None:  # REACH_RELEASE_DIR: a directory that already holds the release assets (tests, offline builds)
        shutil.copyfile(local / name, out)
        return out
    try:
        subprocess.run(['gh', 'release', 'download', tag, '--repo', repo, '--pattern', name, '--dir', str(dest), '--clobber'],
                       check=True, stdout=subprocess.DEVNULL)
    except (OSError, subprocess.CalledProcessError):
        url = f'https://github.com/{repo}/releases/download/{tag}/{name}'
        print(f'  gh unavailable or failed, fetching {url}')
        with urllib.request.urlopen(url, timeout=300) as r, out.open('wb') as f:
            shutil.copyfileobj(r, f)
    return out


def safe_extract(tar_path: Path, dest: Path, prefix: str) -> int:
    n = 0
    with tarfile.open(tar_path) as tf:
        for m in tf.getmembers():
            parts = Path(m.name).parts
            if m.isdir():
                continue
            if not m.isreg() or m.name.startswith('/') or '..' in parts or parts[0] != prefix:
                raise SystemExit(f'refusing tar member {m.name!r}: only regular files under {prefix}/ are allowed')
            target = dest / m.name
            target.parent.mkdir(parents=True, exist_ok=True)
            with tf.extractfile(m) as src, target.open('wb') as dst:
                shutil.copyfileobj(src, dst)
            n += 1
    return n


def verify_dataset(root: Path) -> int:
    """Every city's files must match the sha256 in its manifest, and the manifests must match index.json."""
    index = json.loads((root / 'index.json').read_text(encoding='utf-8'))
    for entry in index['cities']:
        d = root / entry['id']
        manifest = json.loads((d / 'manifest.json').read_text(encoding='utf-8'))
        for name, meta in manifest['files'].items():
            got = sha256(d / name)
            if got != meta['sha256']:
                raise SystemExit(f'{entry["id"]}/{name}: sha256 {got} != manifest {meta["sha256"]}')
    return len(index['cities'])


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument('--dist', type=Path, default=ROOT / 'dist')
    p.add_argument('--pin', metavar='TAG', help='download TAG and print the lock file for it')
    p.add_argument('--repo', default=None)
    a = p.parse_args()
    local = Path(os.environ['REACH_RELEASE_DIR']) if os.environ.get('REACH_RELEASE_DIR') else None

    if a.pin:
        repo = a.repo or 'Torehan06/transit-reach'
        v = a.pin.rsplit('-v', 1)[1]
        with tempfile.TemporaryDirectory() as tmp:
            tmpd = Path(tmp)
            files = {}
            for name in (f'reach-data-v{v}.tar', 'reach-engine.js'):
                files[name] = sha256(download(repo, a.pin, name, tmpd, local))
        print(json.dumps({'repo': repo, 'tag': a.pin, 'version': int(v), 'files': files}, indent=2))
        return

    lock = json.loads(LOCK.read_text(encoding='utf-8'))
    v = lock['version']
    tar_name = f'reach-data-v{v}.tar'
    dist = a.dist
    if not dist.is_dir():
        raise SystemExit(f'{dist} does not exist: run the build first')
    with tempfile.TemporaryDirectory() as tmp:
        tmpd = Path(tmp)
        for name, want in lock['files'].items():
            got = sha256(download(lock['repo'], lock['tag'], name, tmpd, local))
            if got != want:
                raise SystemExit(f'{lock["tag"]}/{name}: sha256 {got} does not match the pin {want} in data/reach-data.lock.json')
            print(f'  {name}: sha256 matches the pin')
        stage = tmpd / 'stage'
        stage.mkdir()
        n = safe_extract(tmpd / tar_name, stage, 'reach')
        cities = verify_dataset(stage / 'reach' / f'v{v}')
        target = dist / 'reach'
        shutil.rmtree(target, ignore_errors=True)
        shutil.copytree(stage / 'reach', target)
        # Keep the immutable v1 URLs. Migrated cities use the separately versioned snapshot.
        shutil.copytree(ROOT / 'data/reach/v2', target / 'v2')
        verify_dataset(target / 'v2')
        (dist / 'ui').mkdir(exist_ok=True)
        shutil.copyfile(tmpd / 'reach-engine.js', dist / 'ui' / 'reach-engine.js')
    # travel time from every neighbourhood to the city centre, from the engine just installed (dist/<slug>/commute.json)
    subprocess.run(['node', str(ROOT / 'pipeline' / 'reach_commute.mjs'), '--dist', str(dist)], check=True, stdout=subprocess.DEVNULL)
    # the capability manifests list `reach` for the cities the dataset covers (data/reach-cities.json maps differing ids)
    subprocess.run([sys.executable, str(ROOT / 'pipeline' / 'world' / 'manifest.py'), '--dir', str(dist)], check=True, stdout=subprocess.DEVNULL)
    size = sum(f.stat().st_size for f in target.rglob('*') if f.is_file())
    total = sum(f.stat().st_size for f in dist.rglob('*') if f.is_file())
    print(f'reach data {lock["tag"]}: {cities} cities, {n} files, {size / 1e6:.1f} MB; engine {(dist / "ui" / "reach-engine.js").stat().st_size / 1e3:.0f} kB; '
          f'site now {total / 1e6:.1f} MB (GitHub Pages limit 1000 MB)')
    if total > 900e6:
        raise SystemExit('site is over 900 MB: too close to the GitHub Pages limit')


if __name__ == '__main__':
    main()

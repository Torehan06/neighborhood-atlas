"""Deterministic build checksum manifest and two-pass directory comparator."""
import argparse
import hashlib
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_MANIFEST = ROOT / "pipeline" / "build-checksums.sha256"


def hash_tree(root: Path) -> dict[str, str]:
    root = root.resolve()
    out = {}
    for p in sorted(root.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(root).as_posix()
        if rel == ".DS_Store" or rel.endswith("/.DS_Store"):
            continue
        h = hashlib.sha256()
        with p.open("rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
        out[rel] = h.hexdigest()
    return out


def format_manifest(hashes: dict[str, str]) -> str:
    return "".join(f"{digest}  {rel}\n" for rel, digest in sorted(hashes.items()))


def parse_manifest(path: Path) -> dict[str, str]:
    out = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        digest, rel = line.split("  ", 1)
        out[rel] = digest
    return out


def diff_hashes(expected: dict[str, str], actual: dict[str, str], label_a="expected", label_b="actual"):
    missing = sorted(expected.keys() - actual.keys())
    extra = sorted(actual.keys() - expected.keys())
    changed = sorted(k for k in expected.keys() & actual.keys() if expected[k] != actual[k])
    if not (missing or extra or changed):
        return True
    print(f"Mismatch between {label_a} and {label_b}: "
          f"{len(missing)} missing, {len(extra)} extra, {len(changed)} modified", file=sys.stderr)
    for k in missing[:20]:
        print(f"  - missing: {k}", file=sys.stderr)
    for k in extra[:20]:
        print(f"  + extra:   {k}", file=sys.stderr)
    for k in changed[:20]:
        # Full digests, so a platform-dependent file can be pinned from the CI log.
        print(f"  ~ changed: {k} ({expected[k]} != {actual[k]})", file=sys.stderr)
    return False


def main():
    ap = argparse.ArgumentParser()
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="Check directory against manifest")
    mode.add_argument("--update", action="store_true", help="Write manifest from directory")
    mode.add_argument("--compare", nargs=2, metavar=("DIR1", "DIR2"), help="Compare two build directories")
    ap.add_argument("--dir", default="dist", help="Build output directory (default: dist)")
    ap.add_argument("--manifest", default=str(DEFAULT_MANIFEST), help="Manifest file path")
    args = ap.parse_args()

    if args.compare:
        d1, d2 = Path(args.compare[0]), Path(args.compare[1])
        h1, h2 = hash_tree(d1), hash_tree(d2)
        if not diff_hashes(h1, h2, str(d1), str(d2)):
            sys.exit(1)
        print(f"Determinism check passed: {len(h1)} files identical between {d1} and {d2}")
        return

    target = Path(args.dir)
    manifest = Path(args.manifest)
    actual = hash_tree(target)
    if args.update:
        manifest.write_text(format_manifest(actual), encoding="utf-8")
        print(f"Updated {manifest} ({len(actual)} files)")
        return

    if not manifest.exists():
        print(f"Missing manifest: {manifest}", file=sys.stderr)
        sys.exit(1)
    expected = parse_manifest(manifest)
    if not diff_hashes(expected, actual, str(manifest), str(target)):
        sys.exit(1)
    print(f"Build checksums verified: {len(actual)} files match {manifest}")


if __name__ == "__main__":
    main()

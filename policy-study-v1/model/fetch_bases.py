"""Download and SHA-256-verify locked public BERT/MacBERT base snapshots on GPU nodes."""
import argparse
import json
from pathlib import Path
import shutil
import tempfile

from contract import BASES, is_sha256, read_json, sha256


HERE = Path(__file__).resolve().parent
KNOWN_FILES = frozenset({
    "config.json", "tokenizer_config.json", "model.safetensors", "pytorch_model.bin",
    "tokenizer.json", "vocab.txt", "special_tokens_map.json", "added_tokens.json",
})


def target_dir(bases_root, entry):
    return Path(bases_root) / entry["repository"].split("/")[-1] / entry["revision"]


def verify_base_dir(directory, entry):
    """Verify that directory contains exactly the manifest files with exact SHA-256 digests."""
    path = Path(directory)
    if not path.is_dir():
        raise FileNotFoundError(f"missing base snapshot directory: {path}")
    expected_files = entry["files"]
    present_known = {p.name for p in path.iterdir() if p.is_file() and p.name in KNOWN_FILES}
    if present_known != set(expected_files):
        missing = sorted(set(expected_files) - present_known)
        extra = sorted(present_known - set(expected_files))
        raise ValueError(f"base file set mismatch in {path}: missing={missing}, extra={extra}")
    verified = {}
    for filename, expected in expected_files.items():
        if not is_sha256(expected):
            raise ValueError(f"invalid SHA-256 in base-lock for {filename}")
        actual = sha256(path / filename)
        if actual != expected:
            raise ValueError(f"SHA-256 mismatch for {path / filename}: got {actual}, expected {expected}")
        verified[filename] = actual
    return verified


def download_base_dir(directory, entry, endpoint=None):
    """Download only the pinned files at the locked revision and verify every SHA-256."""
    from huggingface_hub import hf_hub_download

    dest = Path(directory)
    dest.mkdir(parents=True, exist_ok=True)
    for filename, expected in entry["files"].items():
        target = dest / filename
        if target.is_file() and sha256(target) == expected:
            continue
        with tempfile.TemporaryDirectory(dir=dest) as tmp:
            kwargs = dict(repo_id=entry["repository"], filename=filename,
                          revision=entry["revision"], local_dir=tmp)
            if endpoint:
                kwargs["endpoint"] = endpoint
            downloaded = Path(hf_hub_download(**kwargs))
            actual = sha256(downloaded)
            if actual != expected:
                raise ValueError(
                    f"downloaded {entry['repository']}@{entry['revision']}:{filename} "
                    f"SHA-256 mismatch: got {actual}, expected {expected}")
            shutil.copy2(downloaded, target)
    return verify_base_dir(dest, entry)


def fetch_all(lock_file, bases_root, verify_only=False, endpoint=None):
    lock = read_json(lock_file)
    if set(lock) != {"B", "M"}:
        raise ValueError("base-lock.json must define exactly B and M bases")
    report = {}
    for key in ("B", "M"):
        entry = lock[key]
        if entry.get("repository") != BASES[key]:
            raise ValueError(f"unexpected repository for {key}: {entry.get('repository')}")
        dest = target_dir(bases_root, entry)
        files = verify_base_dir(dest, entry) if verify_only else download_base_dir(dest, entry, endpoint=endpoint)
        report[key] = dict(repository=entry["repository"], revision=entry["revision"],
                           path=str(dest.resolve()), files_verified=len(files))
    return report


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, default=HERE / "base-lock.json")
    parser.add_argument("--bases-dir", type=Path, default=HERE / "bases")
    parser.add_argument("--verify-only", action="store_true",
                        help="Verify existing local snapshots without network access.")
    parser.add_argument("--endpoint", default=None,
                        help="Optional HuggingFace mirror endpoint (SHA-256 still verified strictly).")
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    summary = fetch_all(args.assets, args.bases_dir, verify_only=args.verify_only, endpoint=args.endpoint)
    print(json.dumps(summary, ensure_ascii=False, indent=2))

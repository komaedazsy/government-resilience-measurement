#!/usr/bin/env python3
"""Exp-1 交接输入包自动化脱敏与完整性校验脚本。"""

import argparse
import hashlib
import json
from pathlib import Path

BLIND_WHITELIST_KEYS = frozenset({
    "opaque_eval_id",
    "title",
    "section",
    "previous_same_section",
    "target_text",
    "next_same_section",
})

FORBIDDEN_BLIND_KEYS = frozenset({
    "labels",
    "label",
    "label_mask",
    "group_id",
    "stratum",
    "weight",
    "group_probability",
    "conditional_target_probability",
    "source_doc",
    "source_file",
    "split",
    "target_id",
    "review",
    "third_reviewer",
})

DEV_REQUIRED_KEYS = frozenset({
    "target_id",
    "group_id",
    "split",
    "source_type",
    "package_version",
    "title",
    "section",
    "previous_same_section",
    "target_text",
    "next_same_section",
    "labels",
    "label_mask",
})

EXPECTED_BLIND_SPECS = {
    "policy_representative": {
        "rows": 547,
        "sha256": "4f3a9dbd07b9bb529ea26e947f0644360386aa40f0499868b12ecce0cf3dd14c",
    },
    "policy_challenge": {
        "rows": 64,
        "sha256": "48e808305522f919a032a581d7ba593e7cd10ece95008321a5e66ecfc1994c35",
    },
}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def check_dev_jsonl(path: Path) -> dict:
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    if len(rows) != 150:
        raise ValueError(f"p_dev_150 expected 150 rows, got {len(rows)}")
    groups = {r.get("group_id") for r in rows}
    if len(groups) != 11:
        raise ValueError(f"p_dev_150 expected 11 groups, got {len(groups)}")
    for idx, r in enumerate(rows):
        if r.get("split") != "dev":
            raise ValueError(f"row {idx} split={r.get('split')!r} != 'dev'")
        missing = DEV_REQUIRED_KEYS - set(r.keys())
        if missing:
            raise ValueError(f"row {idx} missing keys: {sorted(missing)}")
    return {
        "file": str(path.name),
        "rows": len(rows),
        "groups": len(groups),
        "sha256": sha256_file(path),
        "status": "PASS",
    }


def check_blind_jsonl(path: Path, queue_name: str) -> dict:
    spec = EXPECTED_BLIND_SPECS[queue_name]
    actual_sha = sha256_file(path)
    if actual_sha != spec["sha256"]:
        raise ValueError(f"{queue_name} sha256 mismatch: {actual_sha} != {spec['sha256']}")
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    if len(rows) != spec["rows"]:
        raise ValueError(f"{queue_name} expected {spec['rows']} rows, got {len(rows)}")
    seen_ids = set()
    for idx, r in enumerate(rows):
        keys = set(r.keys())
        forbidden_hit = keys & FORBIDDEN_BLIND_KEYS
        if forbidden_hit:
            raise ValueError(f"{queue_name} row {idx} contains forbidden keys: {sorted(forbidden_hit)}")
        if keys != BLIND_WHITELIST_KEYS:
            raise ValueError(
                f"{queue_name} row {idx} keys mismatch: {sorted(keys)} != {sorted(BLIND_WHITELIST_KEYS)}"
            )
        oid = r["opaque_eval_id"]
        if not isinstance(oid, str) or not oid or oid in seen_ids:
            raise ValueError(f"{queue_name} row {idx} invalid or duplicate opaque_eval_id")
        seen_ids.add(oid)
    return {
        "queue": queue_name,
        "rows": len(rows),
        "unique_opaque_ids": len(seen_ids),
        "whitelist_keys": sorted(BLIND_WHITELIST_KEYS),
        "forbidden_keys_found": 0,
        "sha256": actual_sha,
        "status": "PASS",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Verify Exp-1 handoff sanitization and hashes.")
    parser.add_argument("--dev", type=Path, required=True, help="Path to p_dev_150.jsonl")
    parser.add_argument("--rep", type=Path, default=None, help="Optional path to representative blind jsonl")
    parser.add_argument("--challenge", type=Path, default=None, help="Optional path to challenge blind jsonl")
    args = parser.parse_args()

    results = {"dev": check_dev_jsonl(args.dev)}
    if args.rep is not None:
        results["policy_representative"] = check_blind_jsonl(args.rep, "policy_representative")
    if args.challenge is not None:
        results["policy_challenge"] = check_blind_jsonl(args.challenge, "policy_challenge")
    print(json.dumps(results, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

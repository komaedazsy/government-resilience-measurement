"""Check arithmetic, exposure constraints and that shared views contain aggregates only."""
from collections import Counter, defaultdict
from pathlib import Path
import argparse
import json
import re

from frame_audit import CUSTODY, HERE, HOLDOUT_METADATA, UNKNOWN, EXPOSURE, filehash, lines, private_directory, read


def main(custody):
    custody = private_directory(custody)
    census = read(HERE / "census.json")
    dev = read(HERE / "development_metrics.json")
    activities = lines(custody / "private_crosswalk.jsonl")
    judged = lines(custody / "development_dimensions.jsonl")
    rows = {r["key"]: r for r in activities}
    assert len(rows) == census["admitted_rows"] == 105
    assert len({r["work"] for r in rows.values()}) == census["known_works"]
    assert len({r["event"] for r in rows.values()}) == census["known_groups"]
    capacity = census["purpose_capacity"]
    assert sum(capacity["conditional_joint_constraints"].values()) + capacity["pending_collision_blocks"] == capacity["purpose_blocks"]
    assert len({r["purpose_block"] for r in rows.values()}) == capacity["purpose_blocks"]
    assert set(capacity["actual_assignments"].values()) == {0}
    assert len({r["event"] for r in rows.values() if r["state"] == UNKNOWN}) == census["states_on_groups"][UNKNOWN]
    for y, totals in census["years"].items():
        assert sum(r["works"] for r in census["strata"] if r["year"] == y) == totals["works"]
    assert all(rows[r["policy"]]["state"] == EXPOSURE for r in judged)
    assert filehash(custody / "development_dimensions.jsonl") == dev["validated_development_judgments_fingerprint"]
    assert len(judged) == dev["development_window_count"] == sum(dev["counts_by_origin"].values())
    for dim, metrics in dev["dimensions"].items():
        values = defaultdict(list)
        group_positives = Counter()
        block_positives = Counter()
        for row in judged:
            value = row["dimensions"][dim]["label"]
            values[row["event"]].append(value)
            if value == 1:
                group_positives[row["event"]] += 1
                block_positives[row["purpose_block"]] += 1
        classes = Counter("positive" if 1 in labels else "negative" if set(labels) == {0} else "pending"
                          for labels in values.values())
        assert metrics["exclusive_group_classes"] == {key: classes[key] for key in ("positive", "negative", "pending")}
        counts = Counter(value for labels in values.values() for value in labels)
        assert metrics["windows"] == {"positive": counts[1], "negative": counts[0], "pending": counts[None]}
        for key, tally in (("largest_positive_group_share", group_positives),
                           ("largest_positive_purpose_block_share", block_positives)):
            assert metrics[key] == (round(max(tally.values()) / counts[1], 8) if counts[1] else None)
    for record in dev["reviewer_provenance"]:
        assert record["traceable_complete_window_pairs"] == dev["counts_by_origin"][record["subset"]]
    assert census["history"]["original_238_manifest_fingerprint_reported"] == HOLDOUT_METADATA
    assert census["history"]["original_238_payload_read"] is False
    assert census["history"]["verified_238_eligibility"] == 0
    identity_path = custody / "blind_candidate_identity_index.jsonl"
    index = lines(identity_path)
    assert len(index) == census["history"]["prestudy_custody_candidate_identity_index_rows"]
    assert len({r["purpose_block"] for r in index}) == capacity["unproven_independent_ceiling"]
    assert filehash(identity_path) == census["history"]["prestudy_custody_candidate_identity_index_sha256"]
    for name in ("census.json", "development_metrics.json", "review.md"):
        package = (HERE / name).read_text()
        assert not re.search(r"WH-\d{6,}|R14MS(?:\d+)?-G-[\da-f]{16}|/t\d{8}_\d+\.", package), name
    print(json.dumps({"archived_policy_rows": len(rows), "purpose_blocks": capacity["purpose_blocks"],
                      "double_review_windows": len(judged), "disposition_and_blindness_checks": "pass"}, ensure_ascii=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--custody", type=Path, default=CUSTODY)
    main(parser.parse_args().custody)

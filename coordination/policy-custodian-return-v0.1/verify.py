"""Check the custody-only evidence and aggregate delivery."""
from collections import Counter
import re
from pathlib import Path

from attachments import DIRECTORY, EXPECTED_INDEX, HERE, PRIMARY, pre
from isolation import PROTOCOL


def main():
    custody = pre.private_directory(DIRECTORY)
    isolation = pre.read(HERE / "isolation_receipt.json")
    status = pre.read(HERE / "isolation_status.json")
    audit = pre.read(HERE / "attachment_summary.json")
    quota = pre.read(HERE / "quota_readiness.json")
    assert isolation["protocol_sha256"] == PROTOCOL
    assert isolation["candidate_identity_index_sha256"] == pre.filehash(PRIMARY) == EXPECTED_INDEX
    assert isolation["original_holdout_payload_opened"] is False
    assert isolation["original_238_coverage"]["full_exact_source_body_rows_represented"] == 238
    assert isolation["original_238_coverage"]["source_documents_total"] == 13
    assert sum(isolation["outcome_counts"].values()) == 52
    assert status["receipt_sha256"] == pre.filehash(HERE / "isolation_receipt.json") == quota["isolation_receipt_sha256"]
    assert quota["blind_historical_isolation_clear_at_verified_source_scope"] == isolation["candidate_pool_after_combined_historical_review"]["cleared_independent"]
    assert audit["original_81"]["documents"] == sum(audit["original_81"]["dispositions"].values()) == 81
    assert audit["whole_frame"]["documents"] == sum(audit["whole_frame"]["dispositions"].values()) == 105
    pair_counts = audit["capture"]
    assert sum(pair_counts["pdf_pointers"].values()) == 81
    assert sum(pair_counts["inline_image_pointers"].values()) == 184
    component_count = audit["capacity"]["grouping_component_total"]
    assert sum(audit["capacity"]["pools"].values()) == component_count
    reconstructed = Counter()
    for cell in audit["capacity"]["allocation_strata"]:
        reconstructed.update(cell["pools"])
    assert dict(reconstructed) == audit["capacity"]["pools"]
    assert not any(audit["capacity"]["actual_allocations"].values())
    assert audit["capacity"]["certified_independent_units_from_attachment_audit_alone"] == 0
    assert pre.filehash(custody / "attachment_work_audit.jsonl") == audit["private_item_audit_sha256"]
    assert pre.filehash(custody / "post_attachment_components.jsonl") == audit["capacity"]["group_fingerprint"]
    crosswalk = pre.lines(custody / "post_attachment_components.jsonl")
    assert len(crosswalk) == component_count
    assert len({member for row in crosswalk for member in row["members"]}) == sum(len(row["members"]) for row in crosswalk) == 105
    for filename in ("pdf_capture_final.jsonl", "image_capture.jsonl"):
        rows = pre.lines(custody / filename)
        for item in rows:
            if item.get("archive_ref"):
                assert pre.filehash(custody / item["archive_ref"]) == item["raw_sha256"]
    for filename in ("attachment_summary.json", "isolation_receipt.json", "isolation_status.json", "package_status.json", "quota_readiness.json", "review.md"):
        content = (HERE / filename).read_text()
        assert not re.search(r"WH-\d{6,}|R14MS(?:\d+)?-G-[\da-f]{16}|/t\d{8}_\d+\.", content)
    package = pre.read(HERE / "package_status.json")
    assert package["locked_package_sha256"] is None and package["independent_test_seal_receipt_sha256"] is None
    assert package["verified_group_isolation"] is False
    assert package["custodian_isolation_receipt_sha256"] == status["receipt_sha256"]
    print(f"Verified {component_count} components, 81 target documents, 105 total works, and sealed-status boundaries.")


if __name__ == "__main__":
    main()

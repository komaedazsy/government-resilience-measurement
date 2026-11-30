"""Record what the available identity-only artifacts establish about the original holdout."""
from pathlib import Path
import json
import tarfile
import re

from attachments import DIRECTORY, EXPECTED_INDEX, HERE, PRIMARY, pre

PROTOCOL = "41b1e8983fb11e881401ca647d69008d2c8fd73db70c8cb7a86bbc80c9628833"
REQUEST = "98d36f5975fc84d673a6093bd38de1e085466208917a63510fa7376ee2aac5db"
PATTERN = re.compile(r"(^|[/_.-])(holdout|custodian|sealed|blind|formal|test_split|test_manifest)([/_.-]|$)|封存", re.I)


def main():
    pre.private_directory(DIRECTORY)
    handoff = pre.ROOT / "coordination/policy-study-v1"
    if pre.filehash(handoff / "protocol.md") != PROTOCOL or pre.filehash(handoff / "custodian_request.md") != REQUEST:
        raise ValueError("Unexpected handoff input")
    if pre.filehash(PRIMARY) != EXPECTED_INDEX:
        raise ValueError("Candidate identity index differs from the request")
    identities = pre.lines(PRIMARY)
    prior_208, signatures, audited, inventory = pre.history_index()
    fit = pre.ROOT / "round11-gpu-20261124.nJqT6f/fit-data/manifest.json"
    fit_manifest = pre.read(fit)
    if fit_manifest["heldout_manifest_sha256"] != pre.HOLDOUT_METADATA:
        raise ValueError("R11 recorded holdout hash mismatch")
    old_backup = Path.home() / "Downloads/government-resilience-backup.tar.gz"
    directory_review = {"available": old_backup.is_file(), "members": None, "potential_receipt_or_holdout_named_members": None,
                        "member_payload_parsed": False}
    if old_backup.is_file():
        with tarfile.open(old_backup, "r|gz") as source:
            names = [record.name for record in source]
        directory_review.update(members=len(names), potential_receipt_or_holdout_named_members=sum(bool(PATTERN.search(n)) for n in names))
    report = {
        "receipt_version": "POLICY-STUDY-CUSTODY-STATUS/0.1",
        "recorded_at": "2026-11-30",
        "status": "blocked_missing_blind_evidence",
        "protocol_sha256": PROTOCOL, "request_sha256": REQUEST,
        "original_238_manifest_sha256": pre.HOLDOUT_METADATA, "candidate_identity_index_sha256": EXPECTED_INDEX,
        "candidate_event_identity_rows": len(identities), "candidate_purpose_units": len({r["purpose_block"] for r in identities}),
        "matching_rule_version": None,
        "original_238_coverage": {"denominator": 238, "identity_rows_available": 0, "document_number_rows_available": 0,
                                  "full_body_signature_rows_available": 0, "paragraph_signature_rows_available": 0,
                                  "coverage_available_for_this_comparison": 0.0},
        "outcome_counts": {"cleared_independent": 0, "confirmed_collision_to_dev": 0,
                           "unresolved_isolated": len({r["purpose_block"] for r in identities})},
        "comparison_executed": False, "original_holdout_payload_opened": False,
        "conflict_disposition": "整批保留待核，当前获证独立、转入开发和正式分配均为零。",
        "recorded_original_manifest_aggregate_sources_verified": 4, "r11_manifest_metadata_sha256": pre.filehash(fit),
        "separate_history_inventory": {"identity_rows": len(prior_208), "body_shingle_rows": len(signatures),
                                       "not_original_238_membership": True},
        "zip_central_directory_checks": pre.receipt_inventory(),
        "earlier_local_backup_directory_only": directory_review,
        "time_alternative": {"certified_cutoff": None, "proved_postcutoff_publication_and_event_count": 0,
                             "latest_candidate_page_publication": max(r["published_at"][:10] for r in identities),
                             "version_and_republication_coverage_verified": False},
        "missing_inputs": ["原保管方可比的原 238 段身份、文号、正文与段落指纹或候选绑定冲突回执",
                           "或可信历史截止点及逐件首发、事件和版本关系证明"],
    }
    path = DIRECTORY / "initial_local_isolation_search.json"
    pre.dump(path, report)
    print(json.dumps({"initial_local_isolation_search_sha256": pre.filehash(path),
                      "candidate_purpose_units": report["candidate_purpose_units"], "proved_independent": 0}, ensure_ascii=False))


if __name__ == "__main__":
    main()

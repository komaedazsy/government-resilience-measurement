"""Bind the prior holdout via its manifests and archived official source-document fingerprints."""
from collections import Counter, defaultdict
import json
import re
from zipfile import ZipFile

from attachments import DIRECTORY, EXPECTED_INDEX, HERE, PRIMARY, input_frame, pre
from isolation import PROTOCOL, REQUEST

BACKUP_ZIP_SHA = "985158b4430a4d7f9c73acec5d34018eba320fac8b3462800cbe6a26821ec03c"
BACKUP_INDEX_SHA = "b275b54b5fb6b096321ada6b5f4a4c4506ff64207b39584bc2064f30b706e462"
RULE = "POLICY-STUDY-HOLDOUT-SOURCE/0.1"


def source_rows(custody):
    bank = custody / "01-research-materials.zip"
    index = custody / "backup_manifest_workshop23.json"
    if pre.filehash(bank) != BACKUP_ZIP_SHA or pre.filehash(index) != BACKUP_INDEX_SHA:
        raise ValueError("Wrong archival backup")
    files = {r["path"]: r["sha256"] for r in pre.read(index)["files"]}
    by_hash = defaultdict(list)
    for path, sha in files.items():
        by_hash[sha].append(path)
    with ZipFile(bank) as archive:
        def locate(suffix):
            matches = [p for p in files if p.endswith(suffix)]
            if len(matches) != 1:
                raise ValueError(f"Non-unique archival sidecar {suffix}")
            return matches[0]

        def read_member(path, expected):
            if path.endswith("/units.jsonl"):
                raise ValueError("Sealed or split units must stay unopened")
            raw = archive.read(path)
            if pre.digest(raw) != expected or files[path] != expected:
                raise ValueError("Archived member fingerprint mismatch")
            return raw

        sealed_path = locate("/sealed-holdout/manifest.json")
        sealed = json.loads(read_member(sealed_path, pre.HOLDOUT_METADATA))
        units_path = sealed_path.rsplit("/", 1)[0] + "/units.jsonl"
        if files[units_path] != sealed["files"]["units.jsonl"]:
            raise ValueError("Sealed member's recorded hash mismatch")
        archive.getinfo(units_path)  # Directory metadata only.

        def document_sidecar(suffix):
            manifest_path = locate(f"/{suffix}/manifest.json")
            documents_path = locate(f"/{suffix}/documents.jsonl")
            metadata = json.loads(read_member(manifest_path, files[manifest_path]))
            docs = [json.loads(row) for row in read_member(documents_path, metadata["files"]["documents.jsonl"]).splitlines()]
            return metadata["splits"]["test"], metadata["cap_per_doc"], docs

        orig_counts, original_cap, orig_documents = document_sidecar("frozen_v1")
        _, _, combined_documents = document_sidecar("combined-source")
        old = [r for r in orig_documents if r["split"] == "test"]
        supplements = set(sealed["supplement_groups"])
        extra = [r for r in combined_documents if r["split_group"] in supplements]
        combined_test = {(r["doc_id"], r["body_sha256"]) for r in combined_documents if r["split"] == "test"}
        if not (orig_counts == {"groups": 4, "documents": 4, "units": 112}
                and sealed["test_original_rows"] == 112 and sealed["supplement_rows"] == 126
                and len(old) == 4 and len(extra) == len(supplements) == 9
                and len({r["doc_id"] for r in (*old, *extra)}) == 13
                and len({r["split_group"] for r in (*old, *extra)}) == 13
                and combined_test == {(r["doc_id"], r["body_sha256"]) for r in old}):
            raise ValueError("Archive lineage does not cover all original holdout sources")

        recipe_path = locate("/prepare_holdout.py")
        recipe = read_member(recipe_path, files[recipe_path]).decode()
        if not re.search(r"sample\(sorted\(group, key=ranked\), 14\)", recipe):
            raise ValueError("Supplement cardinality recipe differs from expected archive")
        scopes = []
        for cohort, rows in (("original_112", old), ("supplement_126", extra)):
            for doc in rows:
                matches = [p for p in by_hash[doc["body_sha256"]] if p.endswith("/正文/"+doc["doc_id"]+".txt")]
                if not matches:
                    raise ValueError("Public source text missing")
                body = read_member(sorted(matches)[0], doc["body_sha256"]).decode("utf-8-sig")
                scope = {"cohort": cohort, "doc_id": doc["doc_id"], "split_group": doc["split_group"],
                         "number": pre.norm(doc.get("number")), "url": pre.url(doc["url"]),
                         "title": pre.norm(doc["title"]), "published": doc["publication_date"],
                         "raw_body_sha256": doc["body_sha256"], "normalized": pre.norm(body),
                         "normalized_paragraph_hashes": {pre.digest(pre.norm(line)) for line in body.splitlines()
                                                         if len(pre.norm(line)) >= 30}}
                scopes.append(scope)
        return scopes, {"release_asset_sha256": BACKUP_ZIP_SHA, "release_file_index_sha256": BACKUP_INDEX_SHA,
                        "sealed_units_metadata_sha256": files[units_path], "recorded_membership_recipe_sha256": files[recipe_path],
                        "archived_original_test_groups": 4, "archived_supplement_groups": 9,
                        "original_frozen_sampling_cap_per_document": original_cap,
                        "test_source_body_versions_verified": len(scopes)}


def candidates_for_audit(custody):
    if pre.filehash(PRIMARY) != EXPECTED_INDEX:
        raise ValueError("Candidate index hash mismatch")
    candidates = pre.lines(PRIMARY)
    frame, _, _ = input_frame()
    frame_by_id = {r.row["doc_id"]: r for r in frame}
    added = {r["key"]: r for r in pre.lines(custody / "attachment_work_audit.jsonl")}
    live_components = {key: comp for comp in pre.lines(custody / "post_attachment_components.jsonl") for key in comp["members"]}
    for item in candidates:
        doc = frame_by_id[item["doc_id"]]
        if not (doc.body_hash == item["normalized_body_sha256"] and doc.canonical == item["canonical_url"]):
            raise ValueError("Prestudy identity/body fingerprints differ")
        append = added[doc.key]
        allowed = append["merged_text"]
        versions = [pre.norm(v) for v in (doc.text, allowed, append["unverified_ocr_for_near_duplicate_screening_only"]) if v]
        yield item, append, live_components[doc.key], versions, doc.row["title"]


def compare(custody, old):
    old_signatures = [(r, pre.grams(r["normalized"])) for r in old]
    by_old_group = defaultdict(set)
    by_live_group = defaultdict(set)
    links = []
    extended = defaultdict(set)
    extension_edges = []
    known, signatures, _, _ = pre.history_index()
    known_index = [(entry, signatures.get(entry["doc_id"], set()),
                    set(entry["paragraph_sha256"]), set(entry["normalized_sha256"]))
                   for entry in known]
    for current, attachment, comp, views, title in candidates_for_audit(custody):
        anchors = [pre.grams(v) for v in views]
        extended[comp["purpose_block"]]
        state = "cleared_independent"
        for prior, grams in old_signatures:
            exact = [key for key, condition in (
                ("doc_id", prior["doc_id"] == current["doc_id"]),
                ("url", bool(prior["url"] and prior["url"] == current["canonical_url"])),
                ("document_number", bool(prior["number"] and prior["number"] == current["document_number"])),
                ("full_normalized_body", prior["normalized"] in views[:2]),
            ) if condition]
            near = []
            for i, g in enumerate(anchors):
                jac, cont = pre.measure(g, grams)
                if min(len(g), len(grams)) >= 100 and (jac >= .55 or cont >= .82):
                    near.append((i, round(jac, 4), round(cont, 4)))
            shared = len(set(current["normalized_paragraph_sha256"]) & prior["normalized_paragraph_hashes"])
            same_title = prior["title"] == pre.norm(title)
            if exact or near or shared or same_title:
                status = "confirmed_collision_to_dev" if exact else "unresolved_isolated"
                if state != "confirmed_collision_to_dev":
                    state = status
                links.append({"candidate_event": current["event"], "prior_source_group": prior["split_group"],
                              "status": status, "exact": exact, "near": near, "shared_source_paragraphs": shared,
                              "same_normalized_title": same_title})
        by_old_group[current["purpose_block"]].add(state)
        by_live_group[comp["purpose_block"]].add(state)
        # Old 208 identities were already used on the base frame. Probe annex-only changes again.
        merged_norm = views[1]
        annex_only_paras = {pre.digest(pre.norm(t)) for t in re.split(r"\n\n|\n(?=\S)", attachment["merged_text"])
                            if len(pre.norm(t)) >= 30} - set(current["normalized_paragraph_sha256"])
        for prior, grams, old_paras, old_body in known_index:
            signals = []
            if merged_norm != views[0] and pre.digest(merged_norm) in old_body:
                signals.append("exact_new_verified_body")
            if annex_only_paras & old_paras:
                signals.append("shared_new_verified_paragraph")
            max_known_overlap = max(pre.measure(anchors[0], grams))
            for view in anchors[1:]:
                jac, cont = pre.measure(view, grams)
                if min(len(view), len(grams)) >= 100 and (jac >= .55 or cont >= .82) and max(jac, cont) > max_known_overlap:
                    signals.append("newly_stronger_fuzzy_attached_text_overlap")
                    break
            if signals:
                status = "confirmed_collision_to_dev" if "exact_new_verified_body" in signals else "unresolved_isolated"
                extended[comp["purpose_block"]].add(status)
                extension_edges.append({"candidate_event": current["event"], "historical_document": prior["doc_id"],
                                        "status": status, "signals": signals})
    def group_state(values):
        if "confirmed_collision_to_dev" in values:
            return "confirmed_collision_to_dev"
        if "unresolved_isolated" in values:
            return "unresolved_isolated"
        return "cleared_independent"

    pre.write_lines(custody / "blind_compare_edges.jsonl", links)
    pre.write_lines(custody / "blind_component_dispositions.jsonl", [
        {"component": key, "state": group_state(values)} for key, values in sorted(by_live_group.items())])
    pre.write_lines(custody / "additional_legacy_attachment_edges.jsonl", extension_edges)
    combined = {key: values | extended[key] for key, values in by_live_group.items()}
    pre.write_lines(custody / "combined_history_component_dispositions.jsonl", [
        {"component": key, "state": group_state(values)} for key, values in sorted(combined.items())])
    fields = ("cleared_independent", "confirmed_collision_to_dev", "unresolved_isolated")
    def counts(grouping):
        observed = Counter(group_state(values) for values in grouping.values())
        return {key: observed[key] for key in fields}
    return counts(by_old_group), counts(by_live_group), counts(combined), len(links), len(extension_edges)


def main():
    custody = pre.private_directory(DIRECTORY)
    if pre.filehash(pre.ROOT / "coordination/policy-study-v1/protocol.md") != PROTOCOL:
        raise ValueError("Protocol hash mismatch")
    old, source_audit = source_rows(custody)
    first, updated, combined, edges, extra_links = compare(custody, old)
    if sum(first.values()) != 52:
        raise ValueError("The run did not cover all old candidate components")
    numbered = [r for r in old if r["number"]]
    n_supp = sum(r["cohort"] == "supplement_126" for r in numbered)
    n_original = len(numbered) - n_supp
    cap = source_audit["original_frozen_sampling_cap_per_document"]
    report = {
        "receipt_version": "POLICY-STUDY-CUSTODY-ISOLATION/0.2", "recorded_at": "2026-11-30", "protocol_sha256": PROTOCOL,
        "request_sha256": REQUEST, "original_238_manifest_sha256": pre.HOLDOUT_METADATA,
        "candidate_identity_index_sha256": EXPECTED_INDEX, "candidate_event_identity_rows": 53,
        "matching_rule_version": RULE, "status": "source_level_blind_comparison_complete",
        "comparison_executed": True, "original_holdout_payload_opened": False,
        "original_238_coverage": {"test_rows": 238, "source_identity_rows_represented_by_verified_roster": 238,
                                  "source_url_rows_represented": 238, "full_exact_source_body_rows_represented": 238,
                                  "source_documents_with_document_numbers": len(numbered), "source_documents_total": 13,
                                  "document_number_available_original_112_source_documents": n_original,
                                  "document_number_available_supplement_126_rows": n_supp * 14,
                                  "document_number_covered_rows_bound_without_opening_targets": [
                                      n_supp * 14 + max(0, 112 - (4 - n_original) * cap),
                                      n_supp * 14 + min(112, n_original * cap)],
                                  "target_paragraph_fingerprints_extracted_from_sealed_units": 0,
                                  "paragraph_fingerprints_basis": "full public source documents, not sealed target paragraphs"},
        "archive_lineage": source_audit,
        "comparison_artifacts": {
            "attachment_scope_audit_sha256": pre.filehash(custody / "attachment_work_audit.jsonl"),
            "post_attachment_components_sha256": pre.filehash(custody / "post_attachment_components.jsonl"),
            "private_link_ledger_sha256": pre.filehash(custody / "blind_compare_edges.jsonl"),
            "private_component_dispositions_sha256": pre.filehash(custody / "blind_component_dispositions.jsonl"),
            "extended_legacy_comparison_sha256": pre.filehash(custody / "additional_legacy_attachment_edges.jsonl"),
            "combined_history_dispositions_sha256": pre.filehash(custody / "combined_history_component_dispositions.jsonl")},
        "outcome_counts": first, "outcome_counts_after_attachment_components": updated, "evidence_link_count": edges,
        "known_208_legacy_annex_followup_links": extra_links, "candidate_pool_after_combined_historical_review": combined,
        "conflict_disposition": "原238段只按确证来源文书整件哈希及身份盲查。身份确证冲突限开发，只有标题、段落或近重复提示的组件隔离。独立用途另据实质附件范围、其余历史暴露、复核和已核定配额。",
    }
    path = HERE / "isolation_receipt.json"
    pre.dump(path, report)
    sha = pre.filehash(path)
    pre.dump(HERE / "isolation_status.json", {"status": "source_level_blind_comparison_complete",
             "receipt_version": report["receipt_version"], "receipt_file": path.name, "receipt_sha256": sha,
             "verified_candidate_purpose_units": combined["cleared_independent"], "sealed_target_payload_opened": False})
    print(json.dumps({"receipt_sha256": sha,
                      "outcomes": updated, "combined_historical_outcomes": combined,
                      "evidence_links": edges, "legacy_followup_links": extra_links, "source_docs": len(old)}, ensure_ascii=False))


if __name__ == "__main__":
    main()

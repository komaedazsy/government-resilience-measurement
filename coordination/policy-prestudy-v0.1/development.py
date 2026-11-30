"""Select, judge and replay development-only policy text windows under the frozen rubric."""
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import argparse
import json
import re
import sys

from frame_audit import (CUSTODY, DATA, HERE, VERSION, EXPOSURE, collect_details, digest, dump, filehash,
                         lines, load_frame, private_directory, write_lines)

PILOT = DATA / "pilot-v0.1"
sys.dont_write_bytecode = True
sys.path.insert(0, str(PILOT))
import audit as rubric
import judge

DIMS = "RCAE"
SETTINGS = ("gpt", "gpt_second")
SEED = "R14-policy-prestudy/0.1|2026-11-29|archive"
STRATIFY_AGENCIES = ("武汉市人民政府", "武汉市人民政府办公厅")


def stable_order(value):
    return digest(f"{SEED}|{value}")


def sectionized(blocks):
    result = []
    section, section_location = "", None
    for item in blocks:
        text = item["text"].strip()
        heading = item.get("is_heading") or (len(text) < 42 and not re.search(r"[。；！？，]", text)
                    and re.match(r"^(?:第[一二三四五六七八九十]+章|[一二三四五六七八九十]+、)", text))
        if heading:
            section, section_location = text, item["source_index"]
        elif text:
            result.append({"text": text, "section": section, "section_id": section_location, "location": item["source_index"]})
    return result


def blind_unit(doc, parts, index):
    target = parts[index]

    def uid(part):
        return "DP-" + stable_order(f"{doc.key}|{part['location']}")[:18]

    def adjacent(other_index):
        if 0 <= other_index < len(parts):
            other = parts[other_index]
            if other["section_id"] == target["section_id"]:
                return {"unit_id": uid(other), "text": other["text"]}
        return None

    return {"unit_id": uid(target), "text": target["text"], "title": doc.row["title"], "section": target["section"],
            "previous": adjacent(index - 1), "next": adjacent(index + 1)}


def select(custody):
    crosswalk = {r["key"]: r for r in lines(custody / "private_crosswalk.jsonl")}
    records, _ = load_frame()
    keep = [r for r in records if r.key in crosswalk and crosswalk[r.key]["state"] == EXPOSURE]
    collect_details(keep)
    prior = [r for r in lines(PILOT / "pilot_labeled.jsonl") if r["source_type"] == "P"]
    prior_ids = {r["doc_id"] for r in prior}
    prior_groups = {r["event"] for r in crosswalk.values() if r["doc_id"] in prior_ids}
    windows = {r.key: sectionized(r.body) for r in keep}
    picks, taken = [], set(prior_groups)
    for year in ("2025", "2026"):
        for agency in STRATIFY_AGENCIES:
            options = [r for r in keep if r.year == year and r.row["origin"] == agency
                       and r.row["doc_id"] not in prior_ids and sum(32 <= len(p["text"]) <= 1050
                       for p in windows[r.key]) >= 3]
            for prefer_risk in (True, False):
                valid = [r for r in options if crosswalk[r.key]["event"] not in taken]
                if not valid:
                    continue
                candidate = min(valid, key=lambda r: (
                    (r.row["topic"] == "应急与公共安全") != prefer_risk, stable_order(r.key)))
                picks.append(candidate)
                taken.add(crosswalk[candidate.key]["event"])
    units, selection = [], []
    for doc in picks:
        document_parts = windows[doc.key]
        eligible = [i for i, part in enumerate(document_parts) if 32 <= len(part["text"]) <= 1050]
        for third in range(3):
            section = eligible[third*len(eligible)//3:(third+1)*len(eligible)//3]
            chosen = min(section, key=lambda i: stable_order(f"{doc.key}|{i}"))
            unit = blind_unit(doc, document_parts, chosen)
            units.append(unit)
            selection.append({"key": doc.key, "source_index": document_parts[chosen]["location"],
                              "page_sha256": doc.row["raw_sha256"], "unit_id": unit["unit_id"],
                              "unit_sha256": digest(json.dumps(unit, ensure_ascii=False, sort_keys=True)),
                              "text_sha256": digest(unit["text"])})
    if not picks:
        raise ValueError("No previously exposed records available for supplemental judgment")
    write_lines(custody / "development_blind_input.jsonl", sorted(units, key=lambda x: stable_order(x["unit_id"])))
    write_lines(custody / "development_selection.jsonl", sorted(selection, key=lambda x: x["unit_id"]))
    batch_dir = custody / "ai"
    batch_dir.mkdir(exist_ok=True)
    dump(custody / "development_design.json", {"seed": SEED, "known_prior_confirmed_groups_reused": len(prior_groups),
          "new_sample_events": len(picks), "new_sample_windows": len(units),
          "scope": "Both years × two historically exposed principal issuers, seeded spread by topic and source position."})
    print(f"Development-only inputs: {len(units)} windows in {len(picks)} previously exposed events", flush=True)


def execute(custody, engines, attempt):
    judge.RUNS = custody / "ai"
    source = PILOT / "ai/prompt.md"
    prompt = source.read_text()
    (judge.RUNS / "prompt.md").write_text(prompt)
    rows = lines(custody / "development_blind_input.jsonl")
    batches = [(f"batch-{n//4+1:02}", rows[n:n+4]) for n in range(0, len(rows), 4)]
    pending = [(engine, batch, block, attempt, prompt, None) for engine in engines for batch, block in batches
               if not (judge.RUNS / engine / batch / f"attempt-{attempt}").exists()]
    with ThreadPoolExecutor(max_workers=5) as pool:
        list(pool.map(lambda args: judge.run(*args), pending))


def resolve(units, runs):
    return {key: {dim: rubric.validate_dimension(unit, runs[key][0], dim) if key in runs else {"status": "missing_run"}
                  for dim in DIMS} for key, unit in units.items()}


def merge_reviews(unit_id, review_one, review_two):
    out = {}
    for dim in DIMS:
        a, b = review_one[unit_id][dim], review_two[unit_id][dim]
        if a["status"] != "valid" or b["status"] != "valid":
            label, reason = None, "missing_or_noncompliant"
        elif a["label"] != b["label"]:
            label, reason = None, "disagreement"
        else:
            label, reason = a["label"], "consensus" if a["label"] is not None else "both_pending"
        out[dim] = {"label": label, "reason": reason, "reviewer_a": a, "reviewer_b": b}
    return out


def permit_only_development(crosswalk, row):
    if crosswalk[row]["state"] != EXPOSURE:
        raise ValueError("Non-exposed policy entered development selection")
    return crosswalk[row]


def audits(custody):
    crosswalk = {r["key"]: r for r in lines(custody / "private_crosswalk.jsonl")}
    archived = {r["unit_id"]: r for r in lines(PILOT / "pilot_labeled.jsonl") if r["source_type"] == "P"}
    # Archived run loader expects the complete old input manifest for batch integrity.
    archived_full_units = {r["unit_id"]: r for r in lines(PILOT / "blind_input.jsonl")}
    old_review_inputs = {key: archived_full_units[key] for key in archived}
    selected = {r["unit_id"]: r for r in lines(custody / "development_selection.jsonl")}
    blind = {r["unit_id"]: r for r in lines(custody / "development_blind_input.jsonl")}
    if blind.keys() != selected.keys():
        raise ValueError("Supplemental inputs differ from frozen selection")
    for key, row in selected.items():
        permit_only_development(crosswalk, row["key"])
        if row["unit_sha256"] != digest(json.dumps(blind[key], ensure_ascii=False, sort_keys=True)):
            raise ValueError("Changed supplemental judgment input")
    rubric.RUNS = PILOT / "ai"
    rubric.ROOT = PILOT
    old = [rubric.load_run(engine, archived_full_units)[0] for engine in SETTINGS]
    rubric.RUNS = custody / "ai"
    rubric.ROOT = custody
    current = [rubric.load_run(engine, blind)[0] for engine in SETTINGS]
    receipt_indexes = []
    all_rows = []
    for category, inputs, pair in (("reused", old_review_inputs, old), ("supplemental", blind, current)):
        sessions = [{entry[1]["session_id"] for key, entry in reviewer.items() if key in inputs}
                    for reviewer in pair]
        if sessions[0] & sessions[1] or None in sessions[0] or None in sessions[1]:
            raise ValueError("Independent reviewer session proof failed")
        decisions = [resolve(inputs, reviewer) for reviewer in pair]
        receipt_indexes.append({"subset": category, "distinct_sessions_per_reviewer": [len(x) for x in sessions],
                                "traceable_complete_window_pairs": sum(all(key in reviewer for reviewer in pair)
                                                                       for key in inputs)})
        for uid, unit in inputs.items():
            if category == "reused":
                original = archived[uid]
                key = f"{original['issued_at'][:4]}/{original['doc_id']}"
                if original["text"] != unit["text"]:
                    raise ValueError("Archived source/input mismatch")
            else:
                key = selected[uid]["key"]
            source = permit_only_development(crosswalk, key)
            labels = merge_reviews(uid, *decisions)
            if category == "reused" and any(labels[d]["label"] != archived[uid]["labels"][d] for d in DIMS):
                raise ValueError("Archived dual-AI revalidation did not reproduce stored decisions")
            all_rows.append({"unit_id": uid, "policy": key, "event": source["event"],
                             "purpose_block": source["purpose_block"], "source": category, "dimensions": labels,
                             "text_sha256": digest(unit["text"])})
    write_lines(custody / "development_dimensions.jsonl", all_rows)
    strata = defaultdict(set)
    for row in all_rows:
        source = crosswalk[row["policy"]]
        strata[source["year"], source["issuer"], source["document_kind"]].add(row["event"])
    result = {"version": VERSION, "development_window_count": len(all_rows),
              "development_event_count": len({r["event"] for r in all_rows}),
              "development_purpose_block_count": len({r["purpose_block"] for r in all_rows}),
              "counts_by_origin": dict(Counter(r["source"] for r in all_rows)),
              "old_published_dual_governance_prompt_sha256": filehash(PILOT / "ai/prompt.md"),
              "baseline_reuse_manifest_sha256": filehash(PILOT / "SHA256SUMS"),
              "reviewer_pair": ["gpt-6.2-sol", "gpt-6.2-astra"], "family_overlap": "Two separate GPT sessions and model versions",
              "reviewer_provenance": receipt_indexes,
              "selection_fingerprint": filehash(custody / "development_selection.jsonl"),
              "validated_development_judgments_fingerprint": filehash(custody / "development_dimensions.jsonl"),
              "development_strata": [{"year": y, "issuer": a, "genre": g, "events": len(v)}
                                     for (y, a, g), v in sorted(strata.items())],
              "dimensions": {}}
    for dim in DIMS:
        by_group = defaultdict(Counter)
        by_block = Counter()
        why = Counter()
        for row in all_rows:
            verdict = row["dimensions"][dim]
            by_group[row["event"]][verdict["label"]] += 1
            if verdict["label"] == 1:
                by_block[row["purpose_block"]] += 1
            why[verdict["reason"]] += 1
        group_class = Counter()
        for counts in by_group.values():
            if counts[1]:
                group_class["positive"] += 1
            elif counts[0] and not counts[None]:
                group_class["negative"] += 1
            else:
                group_class["pending"] += 1
        positive = sum(v[1] for v in by_group.values())
        result["dimensions"][dim] = {
            "exclusive_group_classes": {v: group_class[v] for v in ("positive", "negative", "pending")},
            "groups_with_consensus_zero": sum(bool(v[0]) for v in by_group.values()),
            "groups_with_pending_window": sum(bool(v[None]) for v in by_group.values()),
            "windows": {"positive": positive, "negative": sum(v[0] for v in by_group.values()),
                        "pending": sum(v[None] for v in by_group.values())},
            "pending_window_reasons": {k: v for k, v in sorted(why.items()) if k != "consensus"},
            "largest_positive_group_window_count": max(v[1] for v in by_group.values()) if positive else None,
            "largest_positive_group_share": round(max(v[1] for v in by_group.values()) / positive, 8) if positive else None,
            "largest_positive_purpose_block_share": round(max(by_block.values()) / positive, 8) if positive else None,
        }
    dump(HERE / "development_metrics.json", result)
    print(json.dumps({"counts": result["counts_by_origin"], "events": result["development_event_count"],
                      "dimensions": result["dimensions"]}, ensure_ascii=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("select", "judge", "audit"))
    parser.add_argument("--custody", type=Path, default=CUSTODY)
    parser.add_argument("--attempt", type=int, default=1)
    parser.add_argument("--engines", nargs="+", default=SETTINGS, choices=SETTINGS)
    args = parser.parse_args()
    custody = private_directory(args.custody)
    if args.phase == "select":
        select(custody)
    elif args.phase == "judge":
        execute(custody, args.engines, args.attempt)
    else:
        audits(custody)

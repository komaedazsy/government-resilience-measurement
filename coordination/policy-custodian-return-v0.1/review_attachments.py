"""Replay the original-document and grouping audit using only custody-side material."""
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path
import json
import os
import re
import subprocess

import fitz

from attachments import DIRECTORY, HERE, extension, input_frame, pdf_text, pre

CJK = re.compile(r"[\u3400-\u9fff]")
OPERATIVE = re.compile(r"(?:第[一二三四五六七八九十百零〇\d]+条|主要任务|适用范围|职责分工|重点任务|责任单位|保障措施|"
                       r"工作职责|工作任务|工作要求|工作目标|主要措施|实施步骤|工作原则|应当|不得|负责|执行|施行|"
                       r"职责|经研究决定|批准|通告如下|通知如下|印发|贯彻|设置|实施|"
                       r"标准地名|命名|更名|禁止|暂停|批准|取消|废止|继续有效|纳入)")
TEMPLATE_ONLY = re.compile(r"(?:报名表|申请表|登记表|反馈表|样表|签到表|空白表格|位置图|示意图|座次图|二维码)")
TABLE_CONTENT = re.compile(r"责任单位|牵头单位|配合单位|完成时限|考核指标|任务清单|任务表|附表|职责分工|标准地名|序号")
SHELL = re.compile(r"(?:现将|现予以|予以印发|印发给你们|请认真贯彻|请遵照执行|请遵照实施|请结合实际)")
SUBSTANTIVE_REFERENCE = re.compile(r"(?:附件|附)\s*[:：]?\s*(?:\d[.、])?\s*[^。\n]{0,70}(?:方案|办法|清单|预案|规定|细则|规程|责任)")
FOOTER = re.compile(r"^\s*(?:[—–－-]\s*\d+\s*[—–－-]|[第共]?\s*\d+\s*[页])\s*$")


def text_chars(text):
    return len(CJK.findall(text))


def clean(text):
    lines = (p.strip() for p in text.splitlines())
    return "\n".join(line for line in lines if line and not FOOTER.fullmatch(line))


def safe_archive(custody, item):
    path = custody / item["archive_ref"]
    if pre.filehash(path) != item["raw_sha256"]:
        raise ValueError("Attachment hash failed")
    return path


def prepare_ocr(custody, pdfs, images):
    render = custody / "ocr_inputs"
    render.mkdir(exist_ok=True)
    image_paths = {}
    for image in images:
        if image["status"] != "official_image":
            continue
        path = safe_archive(custody, image)
        target = render / (image["raw_sha256"] + ".png")
        if not target.exists():
            os.link(path, target)
        image_paths[image["url"]] = target
    pdf_paths = {}
    for pdf in pdfs:
        if pdf["status"] != "pdf_pages_extracted" or all(text_chars(p) >= 22 for p in pdf["pages"]):
            continue
        path = safe_archive(custody, pdf)
        with fitz.open(path, filetype="pdf") as doc:
            for index, text in enumerate(pdf["pages"]):
                if text_chars(text) >= 22:
                    continue
                target = render / f"{pdf['raw_sha256']}-p{index+1:04}.png"
                if not target.exists():
                    page = doc[index]
                    page.get_pixmap(matrix=fitz.Matrix(1.8, 1.8), alpha=False).save(target)
                pdf_paths[pdf["url"], index] = target
    return image_paths, pdf_paths


def acquire_ocr(custody, paths):
    cache_path = custody / "ocr_results.jsonl"
    cached = {r["path"]: r for r in pre.lines(cache_path)} if cache_path.is_file() else {}
    pending = [str(p) for p in sorted(set(paths)) if str(p) not in cached]
    if pending:
        worker = custody / "local-ocr"
        completed = subprocess.run([str(worker)], input=json.dumps(pending), text=True, capture_output=True, check=True)
        cached.update({r["path"]: r for r in map(json.loads, completed.stdout.splitlines())})
    pre.write_lines(cache_path, [cached[p] for p in sorted(cached)])
    return {Path(p): result.get("text", "") for p, result in cached.items()}


def evidence_spans(pages, main_norm):
    # Work with page lines and mask routine page headers, footers and typesetting differences.
    main_grams = pre.grams(main_norm)
    excerpts = []
    for i, page in enumerate(pages, 1):
        normalized = pre.norm(page)
        if len(normalized) < 70:
            continue
        signature = pre.grams(normalized)
        _, contained = pre.measure(main_grams, signature)
        overlap = len(signature & main_grams) / len(signature) if signature else 0
        if overlap < .88 and OPERATIVE.search(page):
            excerpts.append({"page": i, "normalized_length": len(normalized), "matched_web_fraction": round(overlap, 4),
                             "sha256": pre.digest(normalized)})
    return excerpts


def web_effective(text):
    if text_chars(text) < 90:
        return False
    seen = sum(1 for _ in OPERATIVE.finditer(text))
    return (text_chars(text) >= 190 and seen >= 2
            or seen >= 1 and not SHELL.search(text) and bool(re.search(r"(?:\d+月|\d+日|[一二三四五]、|第.{1,6}条)", text)))


def review_one(record, available, pdfs, images, ocr, image_paths, pdf_paths, legacy):
    web = clean(record.text)
    main = pre.norm(web)
    main_grams = pre.grams(main)
    web_usable = web_effective(web)
    payloads, roles, sources, unread = [], [], [], []
    unresolved_ocr = []
    original_candidates = []
    for url in sorted(record.attachments):
        target = pdfs.get(url) or images.get(url)
        if not target and url in legacy:
            path, sha = legacy[url]
            if pre.filehash(path) != sha:
                raise ValueError("Legacy attachment changed")
            raw = path.read_bytes()
            if raw.startswith(b"%PDF-"):
                target = {"status": "pdf_pages_extracted", "pages": pdf_text(raw), "raw_sha256": sha,
                          "archive_ref": str(path), "legacy": True}
            elif extension(url) in {".doc", ".docx"} and record.row.get("title", "").endswith("通告"):
                sources.append({"url": url, "raw_sha256": sha, "role": "checked_map_attachment"})
                continue
            else:
                sources.append({"url": url, "raw_sha256": sha, "role": "previously_verified_scan"})
                continue
        if not target:
            unread.append(url)
            continue
        if target["status"] == "pdf_pages_extracted":
            if not target.get("legacy"):
                safe_archive(available, target)
            pages = [clean(ocr.get(pdf_paths.get((url, i)), "") or text) if text_chars(text) < 22 else clean(text)
                     for i, text in enumerate(target["pages"])]
            plain = "\n\n".join(pages)
            marker = pre.norm(plain)
            sig = pre.grams(marker)
            matched_web = len(sig & main_grams) / len(main_grams) if main_grams else 0
            _, smaller = pre.measure(main_grams, sig)
            title = pre.norm(record.row["title"])
            subject = pre.policy_name(record.row["title"])
            strong_identity = (record.number and record.number in marker) or (len(subject) > 8 and subject in marker) or (
                len(main_grams) > 80 and matched_web >= .82) or (len(title) > 8 and title in marker)
            spans = evidence_spans(pages, main)
            additions = sum(p["normalized_length"] for p in spans)
            if text_chars(plain) >= 80 and strong_identity:
                if (additions >= 100 or not web_usable) and OPERATIVE.search(plain):
                    role = "substantive_pdf_content"
                    payloads.append((url, plain, matched_web))
                elif TEMPLATE_ONLY.search(plain[:320]) and not OPERATIVE.search(plain):
                    role = "ancillary_pdf"
                else:
                    role = "same_work_pdf"
                    payloads.append((url, plain, matched_web))
                original_candidates.append((url, plain, matched_web))
            elif text_chars(plain) >= 65 and web_usable and TEMPLATE_ONLY.search(plain[:320]) and not OPERATIVE.search(plain):
                role = "ancillary_pdf"
            else:
                role = "pdf_scope_unresolved"
                unread.append(url)
            roles.append(role)
            sources.append({"url": url, "raw_sha256": target["raw_sha256"], "role": role, "pages": len(pages),
                            "normalized_body_sha256": pre.digest(marker), "shorter_containment": round(smaller, 4),
                            "matched_web_fraction": round(matched_web, 4), "novel_operational_pages": spans})
    pdf_norm = pre.norm("\n".join(plain for _, plain, _ in original_candidates))
    scope_grams = pre.grams(main + pdf_norm)
    for url in sorted(record.attachments):
        target = images.get(url)
        if not target:
            continue
        if target["status"] != "official_image":
            unread.append(url)
            continue
        scanned = clean(ocr.get(image_paths.get(url), ""))
        marker = pre.norm(scanned)
        chunks = pre.grams(marker)
        scan_to_known = len(chunks & scope_grams) / len(chunks) if chunks else 0
        if text_chars(scanned) >= 45 and scan_to_known >= .81:
            role = "image_repeats_verified_text"
        elif TEMPLATE_ONLY.search(scanned[:150]) and not OPERATIVE.search(scanned) and not TABLE_CONTENT.search(scanned):
            role = "image_ancillary_template_or_map"
        elif text_chars(scanned) < 45:
            role = "image_no_verified_operative_text"
            if text_chars(scanned) < 15:
                unread.append(url)
        elif text_chars(scanned) >= 85 and (OPERATIVE.search(scanned) or TABLE_CONTENT.search(scanned)):
            if record.number and record.number in marker or pre.policy_name(record.row["title"]) in marker or scan_to_known >= .46:
                role = "official_image_substantive_pending_transcription"
                unread.append(url)
            else:
                role = "image_scope_unresolved"
                unread.append(url)
        else:
            role = "image_scope_unresolved"
            unread.append(url)
        if role in {"official_image_substantive_pending_transcription", "image_scope_unresolved"} and text_chars(scanned) >= 85:
            unresolved_ocr.append(scanned)
        roles.append(role)
        sources.append({"url": url, "raw_sha256": target["raw_sha256"], "role": role,
                        "ocr_normalized_sha256": pre.digest(marker), "ocr_cjk_chars": text_chars(scanned),
                        "known_scope_overlap": round(scan_to_known, 4)})
    merged = web
    if payloads:
        # Use the official consolidated edition where it contains the web text.
        covering = [p for p in payloads if p[2] >= .93]
        if covering:
            chosen = max(covering, key=lambda p: len(pre.norm(p[1])))
            merged = chosen[1]
            payloads = [p for p in payloads if p is not chosen]
        for _, plain, _ in payloads:
            existing = pre.grams(pre.norm(merged))
            novel = []
            for page in plain.split("\n\n"):
                s = pre.grams(pre.norm(page))
                if s and len(s & existing) / len(s) < .88:
                    novel.append(page)
                    existing.update(s)
            if novel:
                merged += "\n\n" + "\n\n".join(novel)
    previous_original = bool(record.archived_attachments) and bool(record.row.get("scan_pages"))
    available_complete_scope = web_usable or web_effective(merged) or bool(original_candidates) or previous_original
    if not available_complete_scope:
        disposition = "exclude_shell_or_unverifiable"
    elif unread:
        disposition = "verified_text_only_exclude_unverified_attachments"
    elif "substantive_pdf_content" in roles:
        disposition = "substantive_attachment_incorporated"
    elif record.attachments:
        disposition = "verified_body_pdf_or_ancillary"
    elif SUBSTANTIVE_REFERENCE.search(web):
        disposition = "verified_text_only_exclude_unverified_attachments"
    else:
        disposition = "verified_body_no_registered_attachment"
    return {"key": record.key, "year": record.year, "origin": record.row["origin"],
            "document_kind": pre.doc_kind(record.row["title"], record.row.get("document_number")),
            "issued_at": record.row["original_issued_at"] if record.row.get("original_issued_at") else record.row["issued_at"],
            "disposition": disposition, "attachment_roles": sources, "unresolved_urls": sorted(set(unread)),
            "image_pointers": sum(extension(u) == ".png" for u in record.attachments),
            "pdf_assets_verified": sum(p["role"] in {"same_work_pdf", "substantive_pdf_content", "ancillary_pdf"} for p in sources),
            "merged_normalized_sha256": pre.digest(pre.norm(merged)), "merged_text": merged,
            "unverified_ocr_for_near_duplicate_screening_only": "\n".join(unresolved_ocr)}


def regroup(audits, custody):
    old_rows = {r["key"]: r for r in pre.lines(pre.CUSTODY / "private_crosswalk.jsonl")}
    graph = pre.Graph(old_rows)
    anchored = {}
    for key, row in old_rows.items():
        label = row["purpose_block"]
        graph.join(key, anchored.setdefault(label, key))
    comparable = [r for r in audits if r["disposition"] != "exclude_shell_or_unverifiable"]
    signatures = {r["key"]: pre.grams(pre.norm(r["merged_text"])) for r in comparable}
    unresolved_image_signatures = {
        r["key"]: pre.grams(pre.norm(r["unverified_ocr_for_near_duplicate_screening_only"])) for r in audits
    }
    pdf_hashes = {
        r["key"]: {x["raw_sha256"] for x in r["attachment_roles"] if x["role"] in {"same_work_pdf", "substantive_pdf_content"}}
        for r in comparable
    }
    observed = []
    for a, b in combinations(comparable, 2):
        left, right = a["key"], b["key"]
        g1, g2 = signatures[left], signatures[right]
        jac, contained = pre.measure(g1, g2)
        exact_pdf = bool(pdf_hashes[left] & pdf_hashes[right])
        good = exact_pdf or min(len(g1), len(g2)) >= 100 and (jac >= .55 or contained >= .82)
        if good:
            observed.append({"left": left, "right": right, "cross_year": a["year"] != b["year"],
                             "prior_same_purpose": old_rows[left]["purpose_block"] == old_rows[right]["purpose_block"],
                             "exact_pdf": exact_pdf, "text_jaccard": round(jac, 4), "text_containment": round(contained, 4)})
            graph.join(left, right)
    # Use unverified OCR solely to flag further potential cross-unit collisions.
    review_keys = set()
    for a, b in combinations(audits, 2):
        left, right = a["key"], b["key"]
        if graph.root(left) == graph.root(right):
            continue
        extra1, extra2 = unresolved_image_signatures[left], unresolved_image_signatures[right]
        results = []
        for v1, v2 in ((extra1, extra2), (extra1, signatures.get(right, set())),
                       (signatures.get(left, set()), extra2)):
            if min(len(v1), len(v2)) >= 100:
                jac, contained = pre.measure(v1, v2)
                if jac >= .55 or contained >= .82:
                    results.append((jac, contained))
        if results:
            jac, contained = max(results, key=lambda value: max(value))
            observed.append({"left": left, "right": right, "cross_year": a["year"] != b["year"],
                             "prior_same_purpose": False, "exact_pdf": False, "ocr_only_pending": True,
                             "text_jaccard": round(jac, 4), "text_containment": round(contained, 4)})
            graph.join(left, right)
            review_keys.update((left, right))
    pre.write_lines(custody / "attachment_group_edges.jsonl", observed)
    outcomes = defaultdict(list)
    for row in audits:
        outcomes[graph.root(row["key"])].append(row)
    pools = Counter()
    cells = defaultdict(Counter)
    scope_counts = defaultdict(Counter)
    private = []
    for block, members in sorted(outcomes.items()):
        ordered = sorted(members, key=lambda item: (item["issued_at"], old_rows[item["key"]]["doc_id"]))
        first = ordered[0]
        states = {old_rows[r["key"]]["state"] for r in members}
        usable = [r for r in members if r["disposition"] != "exclude_shell_or_unverifiable"]
        if not usable:
            state = "excluded"
        elif pre.UNKNOWN in states or any(r["key"] in review_keys for r in members):
            state = "unresolved_isolated"
        elif pre.EXPOSURE in states:
            state = "development_capacity_ceiling" if any(old_rows[r["key"]]["state"] == pre.EXPOSURE for r in usable)                 else "unresolved_isolated"
        else:
            state = "unproven_independent_capacity_ceiling"
        level = "市政府／办公厅" if first["origin"] in {"武汉市人民政府", "武汉市人民政府办公厅"} else "市级部门"
        key = first["year"], level, first["document_kind"]
        pools[state] += 1
        cells[key][state] += 1
        if usable:
            full = any(r["disposition"] != "verified_text_only_exclude_unverified_attachments" for r in usable)
            scope_counts[state]["at_least_one_full_scope_work" if full else "verified_text_scope_only"] += 1
        private.append({"purpose_block": block, "members": sorted(x["key"] for x in members),
                        "allocation_stratum": list(key), "state": state, "usable_works": len(usable)})
    pre.write_lines(custody / "post_attachment_components.jsonl", private)
    return {"original_event_works": len(audits), "grouping_component_total": len(outcomes),
            "observed_text_or_attachment_overlap_pairs": len(observed),
            "new_cross_precheck_component_overlap_pairs": sum(not row["prior_same_purpose"] for row in observed),
            "unverified_ocr_new_cross_unit_review_pairs": sum(bool(row.get("ocr_only_pending")) for row in observed),
            "cross_year_overlap_pairs": sum(row["cross_year"] for row in observed),
            "pools": dict(pools), "evidence_scope_by_pool": {name: dict(v) for name, v in scope_counts.items()},
            "certified_independent_units_from_attachment_audit_alone": 0,
            "actual_allocations": {field: 0 for field in ("train", "dev", "calibration", "representative_test", "challenge_test")},
            "allocation_strata": [{"year": year, "issuer_level": level, "document_kind": genre, "pools": dict(bar)}
                                  for (year, level, genre), bar in sorted(cells.items())],
            "group_fingerprint": pre.filehash(custody / "post_attachment_components.jsonl")}


def public_scope(audits):
    by_disposition = Counter(row["disposition"] for row in audits)
    roles = Counter(item["role"] for row in audits for item in row["attachment_roles"])
    return {"documents": len(audits), "dispositions": dict(by_disposition),
            "attachment_role_counts": dict(roles),
            "documents_with_substantive_pdf": sum(any(i["role"] == "substantive_pdf_content" for i in row["attachment_roles"])
                                                   for row in audits),
            "documents_with_at_least_one_verified_pdf": sum(row["pdf_assets_verified"] > 0 for row in audits),
            "each_year": {year: dict(Counter(r["disposition"] for r in audits if r["year"] == year))
                          for year in ("2025", "2026")}}


def main():
    custody = pre.private_directory(DIRECTORY)
    records, _, missing = input_frame()
    keys = {r.key for r in missing}
    pdf_source = custody / "pdf_capture_final.jsonl"
    img_source = custody / "image_capture.jsonl"
    pdf_rows, image_rows = pre.lines(pdf_source), pre.lines(img_source)
    if len(pdf_rows) != 81 or len(image_rows) != 184:
        raise ValueError("Fetched scope count differs from baseline")
    image_paths, pdf_paths = prepare_ocr(custody, pdf_rows, image_rows)
    ocr = acquire_ocr(custody, [*image_paths.values(), *pdf_paths.values()])
    pdfs = {r["url"]: r for r in pdf_rows}
    images = {r["url"]: r for r in image_rows}
    legacy = {u: files[0] for u, files in pre.archived_attachments().items()}
    # Baseline work-level scan references include attachments saved directly in annual ledger rows.
    for doc in records:
        for item in [*doc.row.get("attachments", []), *doc.row.get("scan_pages", [])]:
            path = doc.folder / item["archive_ref"] if item.get("archive_ref") else None
            if path and path.is_file() and item.get("raw_sha256"):
                legacy[pre.url(item["url"])] = (path, item["raw_sha256"])
    audits = [review_one(record, custody, pdfs, images, ocr, image_paths, pdf_paths, legacy)
              for record in records]
    pre.write_lines(custody / "attachment_work_audit.jsonl", audits)
    pres = {
        "version": "POLICY-STUDY-ATTACHMENTS/0.1", "audit_date": "2026-11-30",
        "original_81": public_scope([row for row in audits if row["key"] in keys]),
        "whole_frame": public_scope(audits),
        "capture": {
            "pdf_pointers": dict(Counter(r["status"] for r in pdf_rows)),
            "inline_image_pointers": dict(Counter(r["status"] for r in image_rows)),
            "pdf_pages_read": sum(len(r.get("pages", [])) for r in pdf_rows),
            "sparse_pdf_pages_rendered": len(pdf_paths),
            "official_images_ocr_processed": len(image_paths),
            "error_dispositions": {
                "pdf": dict(Counter(str(r.get("last_status")) for r in pdf_rows if r["status"] == "unretrieved")),
                "inline_images": dict(Counter(str(r.get("last_status")) for r in image_rows if r["status"] == "unretrieved")),
            },
        },
        "capacity": regroup(audits, custody),
        "private_item_audit_sha256": pre.filehash(custody / "attachment_work_audit.jsonl"),
        "pdf_capture_manifest_sha256": pre.filehash(pdf_source),
        "image_capture_manifest_sha256": pre.filehash(img_source),
        "original_238_conclusion": "The source-level blind-comparison result is recorded in isolation_receipt.json.",
    }
    pre.dump(HERE / "attachment_summary.json", pres)
    print(json.dumps({k: v for k, v in pres.items() if k not in ("capacity",)}, ensure_ascii=False))
    print(json.dumps({k: v for k, v in pres["capacity"].items() if k != "allocation_strata"}, ensure_ascii=False))


if __name__ == "__main__":
    main()

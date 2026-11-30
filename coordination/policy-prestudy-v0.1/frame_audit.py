"""Replay the fixed-policy feasibility census without reading a held-out payload."""
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from functools import cached_property
from hashlib import blake2b, file_digest, sha256
from itertools import combinations
from pathlib import Path
import argparse
import gzip
import json
import re
import unicodedata
from urllib.parse import urlsplit, urlunsplit
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DATA = ROOT / "round14-multisource/data"
LEGACY = ROOT / "independent-evaluation-20261125/data"
CUSTODY = Path.home() / ".local/share/government-resilience-custody/policy-prestudy-v0.1"
OLD = DATA / "pilot-v0.1/history"
VERSION = "POLICY-PRESTUDY/0.1"
HOLDOUT_METADATA = "1d035a10dfa0aedb5c9b023a7a6f2d970e28f29a5125c562ec26544e17d8f11a"
EXPOSURE = "confirmed_development_side"
UNKNOWN = "pending_collision"
CLEARABLE = "no_known_collision"
INPUTS = set()


def digest(value):
    return sha256(value if isinstance(value, bytes) else value.encode()).hexdigest()


def filehash(path):
    with path.open("rb") as handle:
        return file_digest(handle, "sha256").hexdigest()


def touch_input(path):
    if path.is_relative_to(ROOT):
        INPUTS.add(path)


def read(path):
    touch_input(path)
    return json.loads(path.read_text())


def lines(path):
    touch_input(path)
    with path.open() as handle:
        return [json.loads(line) for line in handle if line.strip()]


def dump(path, value):
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n")
    tmp.replace(path)


def write_lines(path, rows):
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text("".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows))
    tmp.replace(path)


def private_directory(path):
    resolved = path.resolve()
    if resolved.is_relative_to(ROOT) or not resolved.is_dir() or resolved.stat().st_mode & 0o077:
        raise ValueError("Use a private 0700 custody directory outside the shared repository")
    return resolved


def norm(value):
    return "".join(char for char in unicodedata.normalize("NFKC", value or "").casefold() if char.isalnum())


def url(value):
    parsed = urlsplit(value or "")
    if not parsed.hostname:
        return ""
    host = parsed.hostname.replace("3g.wuhan.gov.cn", "www.wuhan.gov.cn")
    query = "" if re.search(r"/t\d{8}_\d+\.", parsed.path) else parsed.query
    return urlunsplit(("https", host, parsed.path, query, ""))


def grams(value):
    return {blake2b(value[i:i + 5].encode(), digest_size=8).hexdigest() for i in range(len(value) - 4)}


def measure(left, right):
    if not left or not right:
        return 0, 0
    overlap = len(left & right)
    return overlap / (len(left) + len(right) - overlap), overlap / min(len(left), len(right))


def doc_kind(title, document_number):
    if "人民政府令" in (document_number or "") or re.match(r"武汉市人民政府令", title):
        return "政府令"
    for kind in ("应急预案", "预案", "实施方案", "行动方案", "工作方案", "实施意见", "管理办法",
                 "管理规定", "措施", "办法", "规定", "条例", "细则", "方案", "计划", "意见", "决定",
                 "通告", "通知", "公告", "规则", "批复", "报告"):
        if re.search(re.escape(kind) + r"(?:（[^）]+）|\([^()]+\)|[（(]?修订[）)]?|[（(]?试行[）)]?|[（(]?暂行[）)]?)*$", title):
            family = {"应急预案": "预案", "实施方案": "方案", "行动方案": "方案", "工作方案": "方案",
                      "实施意见": "意见", "管理办法": "办法", "管理规定": "规定"}
            return family.get(kind, kind)
    return "其他正式文件"


def policy_name(title):
    quoted = re.findall(r"《([^《》]+)》", title or "")
    if quoted:
        return norm(quoted[0])
    return norm(re.sub(r"^(?:武汉)?市[^关]{0,14}关于(?:印发|公布|发布)?", "", title or ""))


class Graph:
    def __init__(self, nodes):
        self.parent = {node: node for node in nodes}

    def root(self, item):
        while item != self.parent[item]:
            item = self.parent[item]
        return item

    def join(self, left, right):
        low, high = sorted((self.root(left), self.root(right)))
        self.parent[high] = low


@dataclass
class Record:
    row: dict
    folder: Path
    year: str
    key: str
    body: list[dict] = field(default_factory=list)
    attachments: set[str] = field(default_factory=set)
    archived_attachments: set[str] = field(default_factory=set)
    links: set[str] = field(default_factory=set)

    @cached_property
    def number(self):
        return norm(self.row.get("document_number"))

    @cached_property
    def canonical(self):
        return url(self.row.get("canonical_url") or self.row.get("url"))

    @cached_property
    def text(self):
        return "\n\n".join(p["text"] for p in self.body)

    @cached_property
    def body_hash(self):
        return digest(norm(self.text)) if self.text else None


def load_frame():
    policy_rows, auxiliary = [], []
    for year in ("2025", "2026"):
        top = DATA / f"frame-{year}-v0.1"
        for row in lines(top / "work_registry.jsonl"):
            if row.get("status", "verified") != "verified":
                continue
            if row["source_type"] != "P":
                auxiliary.append((year, row))
                continue
            folder = (top / row["catalog"]).parent if year == "2025" else top
            policy_rows.append(Record(row, folder, year, f"{year}/{row['doc_id']}"))
    return policy_rows, auxiliary


def archived_attachments():
    index = defaultdict(list)
    logs = ("pilot-v0.1/fetch_log.jsonl", "frame-2025-v0.1/municipal/fetch_log.jsonl",
            "frame-2025-v0.1/department/fetch_log.jsonl", "frame-2026-v0.1/fetch_log.jsonl",
            "frame-2026-v0.1/supplement/fetch_log.jsonl", "frame-2026-v0.2/fetch_log.jsonl")
    for name in logs:
        path = DATA / name
        if not path.is_file():
            continue
        for saved in lines(path):
            href = url(saved.get("url") or saved.get("effective_url"))
            if href and saved.get("archive_ref") and saved.get("raw_sha256") and (
                    saved.get("kind") in {"attachment", "document_scan"}):
                index[href].append((path.parent / saved["archive_ref"], saved["raw_sha256"]))
    return index


def collect_details(records):
    paths = [
        DATA / "frame-2025-v0.1/municipal/candidates.jsonl",
        DATA / "frame-2025-v0.1/municipal/counterpart_candidates.jsonl",
        DATA / "frame-2025-v0.1/department/details.jsonl",
        DATA / "frame-2026-v0.1/details.jsonl",
        DATA / "frame-2026-v0.1/supplement/details.jsonl",
    ]
    details = {}
    for path in paths:
        year = path.relative_to(DATA).parts[0].split("-")[1]
        for r in lines(path):
            details[year, url(r.get("canonical_url") or r["url"])] = r
    archive_index = archived_attachments()
    for rec in records:
        r = rec.row
        location = (rec.folder / r["archive_ref"]).resolve()
        if filehash(location) != r["raw_sha256"]:
            raise ValueError(rec.key)
        touch_input(location)
        detail = details[rec.year, rec.canonical]
        rec.body = detail.get("paragraphs") or [{"text": text, "source_index": i} for i, text in
                                                enumerate(detail.get("text", "").split("\n\n")) if text.strip()]
        entries = [*detail.get("attachments", []), *r.get("attachments", []), *r.get("scan_pages", [])]
        for attachment in entries:
            target = url(attachment.get("url"))
            if target:
                rec.attachments.add(target)
                for stored, checksum in archive_index.get(target, []):
                    if filehash(stored) != checksum:
                        raise ValueError(stored)
                    touch_input(stored.resolve())
                    rec.archived_attachments.add(checksum)
            if attachment.get("archive_ref") and attachment.get("raw_sha256"):
                loc = (rec.folder / attachment["archive_ref"]).resolve()
                if loc.is_file() and filehash(loc) == attachment["raw_sha256"]:
                    touch_input(loc)
                    rec.archived_attachments.add(attachment["raw_sha256"])
        rec.links = {url(link) for link in detail.get("related_urls", []) if isinstance(link, str)}
        if not rec.body:
            raise ValueError(f"Missing retained body for {rec.key}")
    return details


def year_template(title):
    return norm(re.sub(r"20\d{2}", "年度", title))


def own_year_date(record):
    return bool(re.search(fr"{record.year}年\s*\d{{1,2}}月\s*\d{{1,2}}日", record.text))


def archived_pair_reviews():
    reviews = {}
    for year in ("2025", "2026"):
        for edge in lines(DATA / f"frame-{year}-v0.1/group_edges.jsonl"):
            if edge["status"] in {"distinct_number_and_release", "distinct_event", "distinct"}:
                key = frozenset(f"{year}/{edge[side]}" for side in ("left", "right"))
                reviews[key] = {"status": "distinct_event", "evidence": "existing_annual_edge_review"}
    return reviews


def relationships(records, auxiliary, decisions):
    ids = {r.key: r for r in records}
    editions, events = Graph(ids), Graph(ids)
    existing = defaultdict(list)
    for rec in records:
        existing[rec.year, rec.row["group_id"]].append(rec.key)
    for members in existing.values():
        for key in members[1:]:
            events.join(members[0], key)
    within = archived_pair_reviews()
    within.update({frozenset((row["left"], row["right"])): row for row in decisions})
    signatures = {x.key: grams(norm(x.text)) for x in records}
    # Links from an enrolled news item can preserve previously verified P/N event membership.
    anchor_groups = defaultdict(set)
    for year, row in auxiliary:
        same_event = existing.get((year, row["group_id"]))
        if same_event:
            identifier = url(row.get("canonical_url") or row.get("url"))
            if identifier:
                anchor_groups[identifier].update(same_event)
    for members in anchor_groups.values():
        for left, right in combinations(sorted(members), 2):
            events.join(left, right)

    edges = []
    for x, y in combinations(records, 2):
        same_number = bool(x.number and x.number == y.number and x.row["origin"] == y.row["origin"])
        same_url = bool(x.canonical and x.canonical == y.canonical)
        same_body = x.body_hash == y.body_hash
        different_numbers = x.number and y.number and x.number != y.number
        shared_attachment = bool(x.archived_attachments & y.archived_attachments or x.attachments & y.attachments)
        similarity, containment = measure(signatures[x.key], signatures[y.key])
        exact_policy = policy_name(x.row["title"]) == policy_name(y.row["title"])
        cited = bool(x.canonical in y.links or y.canonical in x.links)
        same_source = x.row["origin"] == y.row["origin"]
        strong = (min(len(signatures[x.key]), len(signatures[y.key])) >= 100
                  and (similarity >= .55 or containment >= .82))
        actual = within.get(frozenset((x.key, y.key)))
        reason = None
        if same_url or same_number or same_body and not different_numbers:
            state = "same_work"
            reason = "same_url" if same_url else "same_official_number_and_issuer" if same_number else "same_normalized_body"
        elif actual:
            state, reason = actual["status"], actual["evidence"]
        elif (x.year != y.year and strong and same_source and different_numbers and own_year_date(x) and own_year_date(y)
              and year_template(x.row["title"]) == year_template(y.row["title"])):
            # Separately issued annual actions count as two substantive events, but the recurrent
            # official text has enough overlap that it is reserved to one use.
            state = "distinct_events_shared_text"
            reason = "verified_different_document_numbers_and_body_year_dates; shared_text_blocks_purpose_separation"
        elif strong or (exact_policy and same_source) or (shared_attachment and (exact_policy or similarity >= .25)):
            state = "unresolved"
            reason = "body_or_title_or_attachment_review"
        elif cited and same_source and exact_policy:
            state = "unresolved"
            reason = "explicit_related_publication_review"
        else:
            continue
        if state == "same_work":
            editions.join(x.key, y.key)
        if state in {"same_work", "same_event"}:
            events.join(x.key, y.key)
        edges.append({"left": x.key, "right": y.key, "status": state, "evidence": reason,
                      "cross_year": x.year != y.year, "same_policy_title": exact_policy, "same_attachment": shared_attachment,
                      "body_jaccard": round(similarity, 4), "body_containment": round(containment, 4)})
    return editions, events, edges, signatures


def carrier_matches(records, details):
    indexed = {(r.year, r.canonical) for r in records}
    detections = []
    for (listed_year, href), row in details.items():
        source = row.get("source_type") or ("P" if "P" in row.get("source_hints", []) else None)
        if source != "P" or (listed_year, href) in indexed:
            continue
        number = norm(row.get("document_number") or row.get("list_document_number"))
        release = (row.get("issued_at") or "")[:4]
        body = "\n\n".join(p["text"] for p in row.get("paragraphs", [])) or row.get("text")
        body_hash = digest(norm(body)) if body else None
        for rec in records:
            basis = "body" if body_hash and body_hash == rec.body_hash else "document_number" if number and number == rec.number else None
            if basis:
                detections.append({"carrier_url": href, "work_key": rec.key, "basis": basis,
                                   "carrier_listing_year": listed_year, "carrier_page_year": release or None,
                                   "cross_year_release": release in {"2025", "2026"} and release != rec.year})
    return detections


def history_index():
    existing = lines(OLD / "exposure_register.jsonl")
    inventory = read(LEGACY / "history_inventory.json")
    audited = read(OLD / "exposure_audit.json")
    for name in ("history_body_signatures.jsonl.gz", "history_target_hashes.jsonl.gz",
                 "history_group_edges.jsonl", "historical_exclusion.jsonl"):
        entry = LEGACY / name
        touch_input(entry)
        if filehash(entry) != inventory["output_sha256"][name]:
            raise ValueError(entry)
    with gzip.open(LEGACY / "history_body_signatures.jsonl.gz", "rt") as f:
        historical_grams = {r["doc_id"]: set(r["grams"]) for r in map(json.loads, f)}
    fit_audit = read(ROOT / "下一阶段证据模型实验设计/分组隔离审计.json")
    if not (audited["formal_238"]["manifest_sha256"] == inventory["formal_holdout_access"]["reported_manifest_sha256"]
            == fit_audit["sealed_holdout_manifest_fingerprint"] == HOLDOUT_METADATA):
        raise ValueError("Historical 238 manifest receipt mismatch")
    return existing, historical_grams, audited, inventory


def receipt_inventory():
    names = ("round12-local-20261125.zip", "round12-followup-20261125.zip",
             "round13-20261125-reproducibility.zip", "independent-evaluation-20261125.zip")
    candidates = re.compile(r"(^|[/_.-])238([/_.-]|$)|holdout|custod|封存|盲比对|collision.receipt", re.I)
    checked = []
    for name in names:
        path = ROOT / "backups" / name
        if not path.exists():
            continue
        with ZipFile(path) as archive:
            members = archive.namelist()
        nominated = sum(bool(candidates.search(member)) for member in members)
        checked.append({"archive": name, "directory_entries": len(members),
                        "name_signals_for_blind_artifacts": nominated})
    return {"named_metadata_artifacts_in_archive_directories": checked, "members_extracted": 0,
            "interpretation": "Archive directory-name screening provides no candidate-bound receipt."}


def historical(records, signatures, events, edges, decisions):
    old, historical_grams, audited, prior_inventory = history_index()
    prior = []
    for p in old:
        prior.append((p["doc_id"], set(map(url, p["canonical_urls"])), set(map(norm, p["document_numbers"])),
                      set(p["normalized_sha256"]), set(p["body_sha256"]), set(p["page_sha256"]),
                      set(p["paragraph_sha256"]), set(map(norm, p["titles"])), p["exposures"]))
    known, pending = set(), set()
    hits = []
    review = {(d["current"], d["historical"]): d for d in decisions}
    prior_source_hits = {"source_rows": Counter(), "rechecked_events": set()}
    for rec in records:
        group = events.root(rec.key)
        archived_state = rec.row.get("historical_disposition") or ""
        if archived_state.startswith("prior_exposure"):
            known.add(group)
            prior_source_hits["source_rows"]["archived_development_side"] += 1
        if archived_state.startswith("quarantine"):
            pending.add(group)
            prior_source_hits["source_rows"]["archived_unresolved"] += 1
        paragraphs = {digest(norm(p["text"])) for p in rec.body if len(norm(p["text"])) >= 30}
        current_hashes = {rec.body_hash, rec.row.get("normalized_sha256")} - {None}
        title = norm(rec.row["title"])
        for old_id, urls, numbers, nhash, bhash, pages, old_paras, titles, uses in prior:
            exact = [tag for tag, match in (
                ("document_id", rec.row["doc_id"] == old_id),
                ("canonical_url", rec.canonical in urls),
                ("formal_number", rec.number and rec.number in numbers),
                ("normalized_body", bool(current_hashes & nhash)),
                ("text_body", rec.row.get("body_sha256") in bhash),
                ("page_sha256", rec.row["raw_sha256"] in pages),
            ) if match]
            common = len(paragraphs & old_paras)
            old_signature = historical_grams.get(old_id, set())
            jac, contained = measure(signatures[rec.key], old_signature)
            possible = [kind for kind, present in (
                ("title", title in titles), ("paragraph", common > 0),
                ("shingle", min(len(signatures[rec.key]), len(old_signature)) >= 100 and (jac >= .55 or contained >= .82)),
            ) if present]
            if not exact and not possible:
                continue
            # Archived intake can signal prior review without proving a training or scoring role.
            known_uses = set(uses) - {"early_archive_identity", "early_collected_unresolved_use"}
            archived_review = review.get((rec.key, old_id))
            if exact and known_uses:
                state = "confirmed_use"
                known.add(group)
                prior_source_hits["rechecked_events"].add(group)
            elif archived_review:
                state = archived_review["status"]
                if state == "unresolved":
                    pending.add(group)
            else:
                state = "unresolved"
                pending.add(group)
            hits.append({"current": rec.key, "historical": old_id, "status": state, "signals": exact or possible,
                         "authorized_prior_uses": sorted(known_uses), "shared_paragraphs": common,
                         "jaccard": round(jac, 4), "containment": round(contained, 4),
                         "evidence": archived_review["evidence"] if archived_review else None})
    for e in edges:
        if e["status"] == "unresolved" and events.root(e["left"]) != events.root(e["right"]):
            pending.update({events.root(e["left"]), events.root(e["right"])})
    status = {events.root(r.key): EXPOSURE if events.root(r.key) in known else UNKNOWN if events.root(r.key) in pending else CLEARABLE
              for r in records}
    special = {"known_archived_rows": dict(prior_source_hits["source_rows"]),
               "events_reconfirmed_with_historical_exact_identity_and_recorded_use": len(prior_source_hits["rechecked_events"]),
               "comparison_identity_records": len(old), "same_normalization_full_body_digests": audited["identity_counts"]["normalized_sha256"],
               "comparable_legacy_shingle_documents": len(historical_grams),
               "historical_identities_with_paragraph_digests": audited["identity_counts"]["paragraph_sha256"],
               "r04_r11_missing_comparable_bodies": prior_inventory["counts"]["r04_r11_without_comparable_local_full_body"],
               "original_238_manifest_fingerprint_reported": HOLDOUT_METADATA,
               "manifest_reporting_sources_agree": 3, "original_238_payload_read": False,
               "original_238_candidate_bound_receipt": False, "original_238_identity_artifact_available": False,
               "verified_238_eligibility": 0, "holdout_cutoff_and_last_event_certified": False}
    special["local_receipt_search"] = receipt_inventory()
    return status, hits, special


def capacity(status, events, edges):
    blocks = Graph(status)
    for edge in edges:
        if edge["status"] in {"distinct_events_shared_text", "unresolved"}:
            blocks.join(events.root(edge["left"]), events.root(edge["right"]))
    by_block = defaultdict(set)
    for event, state in status.items():
        by_block[blocks.root(event)].add(state)
    development = sum(EXPOSURE in states for states in by_block.values())
    possible_independent = sum(states == {CLEARABLE} for states in by_block.values())
    pending = len(by_block) - development - possible_independent
    return {
        "purpose_blocks": len(by_block), "development_side_ceiling": development,
        "pending_collision_blocks": pending, "unproven_independent_ceiling": possible_independent,
        "known_certified_independent_now": 0, "actual_assignments": {use: 0 for use in
            ("training", "fixed_development", "calibration", "representative_test", "challenge_test", "news_secondary")},
        "conditional_single_purpose_ceiling": {"training": development, "fixed_development": development,
            "calibration": possible_independent, "representative_test": possible_independent,
            "challenge_test": possible_independent, "news_secondary": None},
        "conditional_joint_constraints": {"training_plus_fixed_development": development,
            "calibration_plus_representative_plus_challenge": possible_independent},
        "still_possible_if_assuming_minimum_one_for_each_other_use": {
            "training": max(0, development - 1), "fixed_development": max(0, development - 1),
            "calibration": max(0, possible_independent - 2),
            "representative_test": max(0, possible_independent - 2),
            "challenge_test": max(0, possible_independent - 2)},
        "news_secondary": {"previous_annual_no_known_conflict_events": {"2025": 193, "2026": 47},
            "cross_year_work_performed_here": False, "certified_independent_now": 0},
        "definition": "Each confirmed same event and highly overlapping or unresolved text relationship has at most one purpose. The ceilings assume downstream eligibility proof, annotation and release; there is no allocation.",
    }, {event: blocks.root(event) for event in status}


def main(custody):
    custody = private_directory(custody)
    records, auxiliary = load_frame()
    details = collect_details(records)
    override = custody / "decisions.json"
    decisions = read(override) if override.exists() else {"pairs": [], "history": []}
    editions, events, edges, signatures = relationships(records, auxiliary, decisions["pairs"])
    status, hits, history = historical(records, signatures, events, edges, decisions["history"])
    purposes, blocks = capacity(status, events, edges)
    carriers = carrier_matches(records, details)
    write_lines(custody / "pair_edges.jsonl", edges)
    write_lines(custody / "historical_matches.jsonl", hits)
    write_lines(custody / "carrier_matches.jsonl", carriers)
    groups = [{"key": r.key, "doc_id": r.row["doc_id"], "year": r.year,
               "work": editions.root(r.key), "event": events.root(r.key), "purpose_block": blocks[events.root(r.key)],
               "state": status[events.root(r.key)], "annual_disposition": r.row["historical_disposition"],
               "title": r.row["title"], "issuer": r.row["origin"],
               "document_kind": doc_kind(r.row["title"], r.row.get("document_number")),
               "topic": r.row["topic"], "issued_at": r.row["issued_at"], "record_sha256": r.row["raw_sha256"]}
              for r in records]
    write_lines(custody / "private_crosswalk.jsonl", groups)
    block_states = defaultdict(set)
    for event, state in status.items():
        block_states[blocks[event]].add(state)
    blind_identity_rows = []
    for record in records:
        event = events.root(record.key)
        block = blocks[event]
        if block_states[block] == {CLEARABLE}:
            blind_identity_rows.append({"event": event, "purpose_block": block, "doc_id": record.row["doc_id"],
                                        "canonical_url": record.canonical, "document_number": record.number or None,
                                        "published_at": record.row["issued_at"], "issuer": record.row["origin"],
                                        "normalized_body_sha256": record.body_hash,
                                        "normalized_paragraph_sha256": sorted({digest(norm(p["text"]))
                                            for p in record.body if len(norm(p["text"])) >= 30}),
                                        "archived_attachment_sha256": sorted(record.archived_attachments)})
    identity_path = custody / "blind_candidate_identity_index.jsonl"
    write_lines(identity_path, sorted(blind_identity_rows, key=lambda item: (item["event"], item["doc_id"])))
    history["prestudy_custody_candidate_identity_index_rows"] = len(blind_identity_rows)
    history["prestudy_custody_candidate_identity_index_sha256"] = filehash(identity_path)
    counts = Counter(row["state"] for row in groups)
    summary = {"version": VERSION, "admitted_rows": len(groups), "known_works": len({row["work"] for row in groups}),
               "known_groups": len(status), "states_on_groups": dict(Counter(status.values())),
               "state_rows": dict(counts), "history": history,
               "document_body_coverage": len(signatures),
               "attachment_pointer_coverage": sum(bool(r.attachments) for r in records),
               "verified_archived_attachment_coverage": sum(bool(r.archived_attachments) for r in records),
               "pair_outcomes": dict(Counter(r["status"] for r in edges)),
               "cross_year_pair_outcomes": dict(Counter(r["status"] for r in edges if r["cross_year"])),
               "history_pair_outcomes": dict(Counter(r["status"] for r in hits)),
               "other_carriers_match_count": len(carriers),
               "other_carrier_cross_year_count": sum(r["cross_year_release"] for r in carriers),
               "purpose_capacity": purposes}
    output_cells = []
    cells = defaultdict(list)
    for row in groups:
        cells[(row["year"], row["issuer"], row["document_kind"])].append(row)
    for (year, issuer, genre), members in sorted(cells.items()):
        block = {m["event"]: m["state"] for m in members}
        output_cells.append({"year": year, "issuer": issuer, "document_kind": genre,
                             "works": len({m["work"] for m in members}), "events": len(block),
                             "purpose_blocks_within_cell": len({m["purpose_block"] for m in members}),
                             "state_counts": dict(Counter(block.values()))})
    summary["strata"] = output_cells
    summary["document_kind_rule"] = "以发文题名的外层文种及政府令文号分类，印发通知及附载实质文件按一个作品计。"
    summary["years"] = {}
    for year in ("2025", "2026"):
        members = [r for r in groups if r["year"] == year]
        summary["years"][year] = {"works": len({m["work"] for m in members}),
                                 "events": len({m["event"] for m in members}),
                                 "states": dict(Counter({r["event"]: r["state"] for r in members}.values()))}
    summary["snapshot_inputs_fingerprint"] = digest("\n".join(f"{filehash(p)}  {p.relative_to(ROOT)}" for p in sorted(INPUTS)))
    summary["snapshot_inputs_count"] = len(INPUTS)
    summary["private_relationship_decisions_fingerprint"] = filehash(override) if override.exists() else None
    dump(HERE / "census.json", summary)
    print(json.dumps({k: v for k, v in summary.items() if k != "strata"}, ensure_ascii=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--custody", type=Path, default=CUSTODY)
    args = parser.parse_args()
    main(args.custody)

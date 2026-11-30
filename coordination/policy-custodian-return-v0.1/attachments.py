"""Audit only the registered Wuhan policy attachment URLs; keep all item data in custody."""
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import urlsplit
import argparse
import json
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
import time

import fitz

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "policy-prestudy-v0.1"))
import frame_audit as pre

sys.path.insert(0, str(pre.DATA / "pilot-v0.1"))
import collect

DIRECTORY = pre.CUSTODY.with_name("policy-custodian-return-v0.1")
PRIMARY = pre.CUSTODY / "blind_candidate_identity_index.jsonl"
EXPECTED_INDEX = "b1916f9f045f96614d6159eee74e7fedaf9a1bdf8c3f654512cecd1cc674e1a6"


def extension(url):
    return Path(urlsplit(url).path).suffix.lower()


def input_frame():
    records, _ = pre.load_frame()
    details = pre.collect_details(records)
    missing = [record for record in records if record.attachments and not record.archived_attachments]
    if len(records) != 105 or len(missing) != 81 or pre.filehash(PRIMARY) != EXPECTED_INDEX:
        raise ValueError("Inconsistent signed prestudy inputs")
    return records, details, missing


def pdf_text(raw):
    with fitz.open(stream=raw, filetype="pdf") as document:
        if document.needs_pass:
            raise ValueError("protected_pdf")
        return [p.get_text(sort=True) for p in document]


def recover_pdf(archive, url):
    host = urlsplit(url).hostname
    rules, delay = archive.rules.get(host, ([], 0))
    if not archive.online or host in archive.blocked or not collect.harvest.robots_allows(rules, url):
        return
    max_size = 96 * 1024 * 1024
    with TemporaryDirectory(prefix="policy-attachment-") as folder:
        target = Path(folder) / "asset"
        headers = Path(folder) / "headers"
        wait = max(1.1, delay)
        time.sleep(max(0, wait - (time.monotonic() - archive.previous.get(host, 0))))
        archive.previous[host] = time.monotonic()
        reply = subprocess.run(["curl", "--silent", "--show-error", "--max-time", "24", "--max-filesize", str(max_size),
                                "--user-agent", collect.AGENT, "--dump-header", str(headers),
                                "--output", str(target), "--write-out", "%{http_code}", url],
                               capture_output=True, text=True)
        status = int(reply.stdout) if reply.stdout.isdecimal() else None
        if status in collect.GUARD or status is not None and status >= 500:
            archive.blocked.add(host)
        if reply.returncode != 0 or status != 200 or not target.is_file():
            archive.log(url, "attachment_retry", status=status or "connection_error", exit_code=reply.returncode)
            return
        raw = target.read_bytes()
        if not raw.startswith(b"%PDF-") or not pdf_text(raw):
            archive.log(url, "attachment_retry", status="unsupported_payload")
            return
        fingerprint = pre.digest(raw)
        location = f"snapshots/{fingerprint}.bin"
        collect.harvest.put(collect.ROOT / location, raw)
        saved = archive.log(url, "attachment_retry", status=200, raw_sha256=fingerprint, archive_ref=location,
                            media="application/pdf", encoding="utf-8")
        archive.success[url] = saved


def capture(archive, keys):
    output = []
    for n, url in enumerate(sorted(keys), 1):
        try:
            raw, saved = archive.fetch(url, "attachment")
            if raw.startswith(b"%PDF-"):
                pages = pdf_text(raw)
                status = "pdf_pages_extracted"
            elif raw.startswith(b"\x89PNG\r\n\x1a\n") or raw.startswith(b"\xff\xd8\xff"):
                pages, status = [], "official_image"
            else:
                pages, status = [], "unsupported_payload"
            row = {"url": url, "status": status, "pages": pages,
                   "raw_sha256": saved["raw_sha256"], "archive_ref": saved["archive_ref"], "fetched_at": saved["fetched_at"]}
        except collect.harvest.Missing:
            attempts = [r for r in pre.lines(archive.logs) if r["url"] == url]
            row = {"url": url, "status": "unretrieved", "last_status": attempts[-1]["status"] if attempts else None}
        except (ValueError, RuntimeError) as error:
            row = {"url": url, "status": "unreadable_pdf", "detail": type(error).__name__}
        output.append(row)
        if n % 15 == 0:
            print(n, dict(Counter(row["status"] for row in output)), flush=True)
    return output


def capture_stage(custody, online):
    _, _, missing = input_frame()
    collect.ROOT = custody
    archive = collect.Archive(online)
    pdf_pointers = {url for record in missing for url in record.attachments if extension(url) == ".pdf"}
    primary = capture(archive, pdf_pointers)
    pre.write_lines(custody / "pdf_capture.jsonl", primary)
    print("Registered PDFs", len(primary), dict(Counter(r["status"] for r in primary)), flush=True)


def complete_capture(custody, online):
    _, _, missing = input_frame()
    collect.ROOT = custody
    archive = collect.Archive(online)
    first = pre.lines(custody / "pdf_capture.jsonl")
    if online and any(r["status"] == "unretrieved" and r["last_status"] in {"connection_error", "size_limit"} for r in first):
        # Archive has the same public host rules as the original fetch. Its first online request seeds the robots state.
        try:
            archive.fetch("https://www.wuhan.gov.cn/robots.txt", "robots")
        except collect.harvest.Missing:
            recent = pre.lines(archive.logs)[-1]
            if recent.get("location") != "https://www.wuhan.gov.cn/" and recent.get("status") not in {404, 410}:
                archive.blocked.add("www.wuhan.gov.cn")
            else:
                archive.rules["www.wuhan.gov.cn"] = ([], 0)
        else:
            raw, _ = archive.fetch("https://www.wuhan.gov.cn/robots.txt", "robots")
            archive.rules["www.wuhan.gov.cn"] = collect.harvest.robots_rules(raw.decode("utf-8-sig"))
        tried = {r["url"] for r in pre.lines(archive.logs) if r["kind"] == "attachment_retry"}
        for row in first:
            if row["status"] == "unretrieved" and row["last_status"] in {"connection_error", "size_limit"} and row["url"] not in tried:
                recover_pdf(archive, row["url"])
    primary = capture(archive, {r["url"] for r in first})
    pre.write_lines(custody / "pdf_capture_final.jsonl", primary)
    print("Registered PDFs after retry", len(primary), dict(Counter(r["status"] for r in primary)), flush=True)
    images = capture(archive, {u for r in missing for u in r.attachments if extension(u) == ".png"})
    pre.write_lines(custody / "image_capture.jsonl", images)
    print("Registered images", len(images), dict(Counter(r["status"] for r in images)), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--online", action="store_true")
    parser.add_argument("--remaining", action="store_true")
    args = parser.parse_args()
    action = complete_capture if args.remaining else capture_stage
    action(pre.private_directory(DIRECTORY), args.online)

"""POLICY-STUDY/1.1 single-source policy identifiers, blinded fields and reproducible supervision."""
from collections import Counter, deque
from dataclasses import dataclass
from hashlib import file_digest, sha256 as digest_bytes
import json
from pathlib import Path
import random
import re


STUDY_VERSION = "POLICY-STUDY/1.1"
DIMENSIONS = ("R", "C", "A", "E")
SOURCES = ("P",)
ARMS = ("B", "M", "S-rank", "S-bce")
SEEDS = (13, 29, 47)
EXPECTED_FITS = len(SOURCES) * len(ARMS) * len(SEEDS)
BASES = {"B": "google-bert/bert-base-chinese", "M": "hfl/chinese-macbert-base"}
TEXT = ("title", "section", "previous_same_section", "target_text", "next_same_section")
DEV = frozenset((*TEXT, "package_version", "target_id", "group_id",
                 "source_type", "split", "labels", "label_mask"))
BLIND = frozenset((*TEXT, "opaque_eval_id"))

# Closed R14 three-source protocol hash: explicitly rejected by single-source policy entry points.
LEGACY_R14_PROTOCOL_HASH = "f0505d32152618c0ea2e2f3611c696513c4d0c09377a12bab69f5eb1b5534263"

# POLICY-STUDY-04 binds the 1.1 study design. A separate package decision authorizes fit.
LOCKED_PROTOCOL_HASH = "7cd75523a89352f8af1ffe57728fd07ec131c38061770d78fb6831b7e5376412"

EPOCHS = 3
BATCH_SIZE = 16
MAX_LENGTH = 512
OVERLAP = 128
LEARNING_RATE = 2e-5
WEIGHT_DECAY = 0.01
WARMUP_RATIO = 0.1
SCALE = 20


def is_sha256(value):
    return isinstance(value, str) and bool(re.fullmatch(r"[a-f0-9]{64}", value))


def sha256(path):
    with Path(path).open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def unique_fields(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError(f"duplicate JSON key: {key}")
        obj[key] = value
    return obj


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf8"), object_pairs_hook=unique_fields)


def read_rows(path, expected_hash=None):
    if expected_hash is None:
        with Path(path).open(encoding="utf8") as stream:
            return [json.loads(line, object_pairs_hook=unique_fields) for line in stream if line.strip()]
    data = Path(path).read_bytes()
    if digest_bytes(data).hexdigest() != expected_hash:
        raise ValueError(f"SHA-256 mismatch: {path}")
    return [json.loads(line, object_pairs_hook=unique_fields)
            for line in data.decode("utf8").split("\n") if line.strip()]


def write_json(path, obj):
    Path(path).write_text(json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
                          encoding="utf8")


def write_rows(path, rows):
    with Path(path).open("w", encoding="utf8") as stream:
        for row in rows:
            stream.write(json.dumps(row, ensure_ascii=False, allow_nan=False) + "\n")


def require_locked_protocol_hash(expected_hash=None):
    target = LOCKED_PROTOCOL_HASH if expected_hash is None else expected_hash
    if target is None:
        raise ValueError("POLICY-STUDY/1.0 protocol is not yet locked by Astra; formal execution refused")
    if target == LEGACY_R14_PROTOCOL_HASH:
        raise ValueError("cannot reuse closed R14-MS/1.0 three-source protocol hash")
    if not is_sha256(target):
        raise ValueError("invalid expected protocol SHA-256")
    return target


def verify_protocol_file(protocol, expected_hash=None, allow_draft=False):
    actual = sha256(protocol)
    if actual == LEGACY_R14_PROTOCOL_HASH:
        raise ValueError("cannot reuse closed R14-MS/1.0 three-source protocol")
    if not allow_draft:
        target = require_locked_protocol_hash(expected_hash)
        if actual != target:
            raise ValueError("POLICY-STUDY/1.0 protocol fingerprint mismatch")
        header = "\n".join(Path(protocol).read_text(encoding="utf8").splitlines()[:10])
        if re.search(r"DRAFT|草案|待审定", header):
            raise ValueError("draft protocol cannot be used for formal execution")
    elif expected_hash is not None:
        if expected_hash == LEGACY_R14_PROTOCOL_HASH:
            raise ValueError("cannot reuse closed R14-MS/1.0 three-source protocol hash")
        if actual != expected_hash:
            raise ValueError("protocol fingerprint mismatch")
    return actual


def load_anchors(protocol, expected_hash=None, allow_draft=False):
    verify_protocol_file(protocol, expected_hash=expected_hash, allow_draft=allow_draft)
    anchors = {}
    for line in Path(protocol).read_text(encoding="utf8").splitlines():
        if re.match(r"^\| [RCAE] ", line):
            _, heading, text, _, _ = line.split("|")
            anchors[heading.strip()[0]] = text.strip()
    if tuple(anchors) != DIMENSIONS:
        raise ValueError("expected the four V1.3.2 definition cells in R/C/A/E order")
    return anchors


def identifier(value):
    return isinstance(value, str) and bool(value.strip())


def validate_text(row):
    if not identifier(row["target_text"]):
        raise ValueError("missing target text")
    for key in TEXT:
        if row[key] is not None and not isinstance(row[key], str):
            raise ValueError(f"invalid text field: {key}")


def development_rows(rows):
    groups, ids, versions = {}, set(), set()
    if not rows:
        raise ValueError("empty development export")
    for row in rows:
        if set(row) != DEV:
            raise ValueError("development export fields differ from the allowlist")
        validate_text(row)
        version, target, group = (row[k] for k in ("package_version", "target_id", "group_id"))
        if not all(map(identifier, (version, target, group))) or target in ids:
            raise ValueError("missing identifiers or duplicate target")
        versions.add(version)
        ids.add(target)
        split = row["split"]
        if row["source_type"] != "P":
            raise ValueError("single-source policy study accepts only source_type='P'; do not pad S/N rows")
        if split not in ("train", "dev", "calibration"):
            raise ValueError("invalid development split")
        if groups.setdefault(group, split) != split:
            raise ValueError(f"group {group} crosses splits")
        labels, mask = row["labels"], row["label_mask"]
        if not all(isinstance(x, list) and len(x) == 4 for x in (labels, mask)):
            raise ValueError("expected R/C/A/E labels and mask")
        for label, flag in zip(labels, mask, strict=True):
            if (label is not None and (type(label) is not int or label not in (0, 1))
                    or type(flag) is not int or flag != int(label is not None)):
                raise ValueError("invalid 0/1/null label or inconsistent mask")
    if len(versions) != 1:
        raise ValueError("multiple development export versions")
    return sorted(rows, key=lambda row: row["target_id"])


def blind_rows(rows):
    ids = set()
    if not rows:
        raise ValueError("empty blind batch")
    for row in rows:
        if set(row) != BLIND:
            raise ValueError("blind inference fields differ from the allowlist")
        validate_text(row)
        target = row["opaque_eval_id"]
        if not identifier(target) or target in ids:
            raise ValueError("missing or duplicate blind ID")
        ids.add(target)
    return rows


@dataclass(frozen=True)
class Batch:
    epoch: int
    ids: tuple[str, ...]


def batches(rows, seed):
    """Round-robin among groups, with each target seen once in each epoch."""
    if seed not in SEEDS:
        raise ValueError("seed is outside the locked comparison")
    if not rows or len(rows) % BATCH_SIZE:
        raise ValueError("need complete 16-target batches; reconcile quotas before training")
    if {r["source_type"] for r in rows} != {"P"} or any(r["split"] != "train" for r in rows):
        raise ValueError("batches require single-source policy ('P') training rows")
    groups = {}
    for row in sorted(rows, key=lambda r: r["target_id"]):
        groups.setdefault(row["group_id"], []).append(row["target_id"])

    plan = []
    rng = random.Random(seed)
    for epoch in range(1, EPOCHS + 1):
        order = sorted(groups)
        rng.shuffle(order)
        queues = deque()
        for group in order:
            targets = groups[group].copy()
            rng.shuffle(targets)
            queues.append(deque(targets))
        epoch_ids = []
        while queues:
            targets = queues.popleft()
            epoch_ids.append(targets.popleft())
            if targets:
                queues.append(targets)
        for start in range(0, len(epoch_ids), BATCH_SIZE):
            plan.append(Batch(epoch, tuple(epoch_ids[start:start + BATCH_SIZE])))
    return plan


def lock_for_batch(batch, rows_by_id):
    labels = [rows_by_id[target]["labels"] for target in batch.ids]
    return tuple((tuple(i for i, label in enumerate(labels) if label[dim] == 1),
                  tuple(i for i, label in enumerate(labels) if label[dim] == 0))
                 for dim in range(len(DIMENSIONS)))


def batch_summary(plan, rows_by_id):
    pair_counts = [0] * 4
    valid_pairs = [0] * 4
    effective_exposures = [0] * 4
    active = [0] * 4
    skipped = [0] * 4
    empty = 0
    max_same_group = 0
    for batch, indices in plan:
        empty += int(not any(pos and neg for pos, neg in indices))
        max_same_group = max(max_same_group, max(Counter(
            rows_by_id[i]["group_id"] for i in batch.ids).values()))
        for d, (pos, neg) in enumerate(indices):
            pair_counts[d] += len(pos) + len(neg)
            valid_pairs[d] += len(pos) * len(neg)
            if pos and neg:
                effective_exposures[d] += len(pos) + len(neg)
                active[d] += 1
            else:
                skipped[d] += 1
    return dict(anchor_pair_exposures=pair_counts, effective_anchor_pair_exposures=effective_exposures,
                rank_comparisons=valid_pairs,
                dimension_active_batches=active,
                dimension_skipped_batches=skipped, empty_batches=empty,
                max_targets_from_same_group_in_batch=max_same_group)


def verify_decision(log, decision_id, artifact_hash, stage, package_version=None, protocol_hash=None):
    if re.match(r"^R14-MS-", decision_id or "", re.IGNORECASE):
        raise ValueError("cannot reuse legacy R14-MS decision ID for policy-study-v1")
    data = Path(log).read_bytes()
    headings = re.split(r"(?m)^## ", data.decode("utf8"))
    candidates = [block for block in headings[1:]
                  if re.search(rf"(?<![\w-]){re.escape(decision_id)}(?![\w-])",
                               block.splitlines()[0])]
    phrases = {"training release": r"正式训练放行|训练放行|放行训练",
               "model freeze": r"模型冻结|冻结模型"}
    pattern = rf"^(?:\*\*)?(?:Astra\s*)?(?:{phrases[stage]})(?:\*\*)?\s*[：:]"
    hash_pattern = rf"(?<![\w-]){re.escape(artifact_hash)}(?![\w-])"
    if len(candidates) == 1:
        lines = candidates[0].splitlines()[1:]
        bindings = [line for line in lines if re.search(hash_pattern, line)]
        if package_version is not None:
            version_pattern = rf"(?<![\w.-]){re.escape(package_version)}(?![\w.-])"
            bindings = [line for line in bindings if re.search(version_pattern, line)]
        protocol_ok = True
        if protocol_hash is not None:
            proto_pattern = rf"(?<![\w-]){re.escape(protocol_hash)}(?![\w-])"
            protocol_ok = any(re.search(proto_pattern, line) for line in lines)
        for line in lines if (bindings and protocol_ok) else ():
            normalized = line.strip().lstrip("- ")
            if (re.match(pattern, normalized) and
                    not re.search(r"未放行|暂缓|不放行|不得|待审|未通过|仅离线|待数据|待确认|待审批|未就绪|提交后|通过后|未冻结",
                                  normalized)):
                return digest_bytes(data).hexdigest()
    raise ValueError(f"no explicit Astra {stage} for the supplied fingerprint in the decision log")


def verify_release(log, decision_id, package_hash, package_version, protocol_hash):
    return verify_decision(log, decision_id, package_hash, "training release",
                           package_version=package_version, protocol_hash=protocol_hash)

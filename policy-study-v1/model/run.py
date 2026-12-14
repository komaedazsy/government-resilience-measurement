"""Offline POLICY-STUDY/1.0 single-source policy model engineering entry points."""
import argparse
from collections import Counter
from contextlib import contextmanager
from dataclasses import asdict
import json
import math
import os
from pathlib import Path
from importlib.metadata import version
from hashlib import sha256 as digest_bytes
import platform
import random
import re
import shlex
import shutil
import sys
import tempfile

os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
os.environ.setdefault("CUBLAS_WORKSPACE_CONFIG", ":4096:8")

import numpy as np
import torch
import transformers
from transformers import AutoConfig, AutoModel, AutoTokenizer, get_linear_schedule_with_warmup

from contract import (ARMS, BASES, BATCH_SIZE, DIMENSIONS, EPOCHS, EXPECTED_FITS, LEARNING_RATE,
                      MAX_LENGTH, OVERLAP, SCALE, SEEDS, SOURCES, STUDY_VERSION, WARMUP_RATIO,
                      WEIGHT_DECAY, batch_summary, batches, blind_rows, development_rows,
                      identifier, is_sha256, load_anchors, lock_for_batch, read_json, read_rows,
                      require_locked_protocol_hash, sha256, unique_fields, verify_decision,
                      verify_release, write_json, write_rows)
from evaluation import calibration, metrics
from modeling import WorkingModel, objective, pad, score_segments, working_scores
from windows import CONTEXT, WindowBuilder


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CODE = ("contract.py", "windows.py", "modeling.py", "evaluation.py", "run.py", "base-lock.json")
PRECISION = "fp32"


@contextmanager
def new_directory(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        raise FileExistsError(path)
    temporary = Path(tempfile.mkdtemp(prefix=f".{path.name}-", dir=path.parent))
    try:
        yield temporary
        temporary.rename(path)
    finally:
        if temporary.exists():
            shutil.rmtree(temporary)


def environment(device):
    return dict(python=sys.version.split()[0], torch=torch.__version__,
                transformers=transformers.__version__, numpy=np.__version__,
                sklearn=version("scikit-learn"), tokenizers=version("tokenizers"),
                platform=platform.platform(), cuda=torch.version.cuda,
                device=str(device), accelerator=torch.cuda.get_device_name(device) if
                device.type == "cuda" else platform.machine(), precision=PRECISION,
                deterministic_algorithms=True, attention="eager")


def configure(seed, device):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    torch.use_deterministic_algorithms(True)
    torch.set_float32_matmul_precision("highest")
    if device.type == "cuda":
        torch.backends.cudnn.allow_tf32 = False
    else:
        torch.set_num_threads(min(4, torch.get_num_threads()))


def checked_hash(path, expected):
    if not is_sha256(expected):
        raise ValueError(f"missing SHA-256 for {path}")
    if sha256(path) != expected:
        raise ValueError(f"SHA-256 mismatch: {path}")
    return expected


def asset_record(base, authority):
    path = Path(base).resolve()
    if set(authority) != {"repository", "revision", "files"} or not re.fullmatch(
            "[a-f0-9]{40}", authority["revision"]):
        raise ValueError("asset authority needs a source repository, full revision and file fingerprints")
    files = authority["files"]
    required = {"config.json", "tokenizer_config.json"}
    weight_files = {"model.safetensors", "pytorch_model.bin"}
    vocabulary = {"tokenizer.json", "vocab.txt"}
    known = required | weight_files | vocabulary | {"special_tokens_map.json", "added_tokens.json"}
    if (not required <= files.keys() or not weight_files & files.keys()
            or not vocabulary & files.keys() or not files.keys() <= known):
        raise ValueError("require the complete local base config, tokenizer and weight manifest")
    if {p.name for p in path.iterdir() if p.name in known} != set(files):
        raise ValueError("unlisted model/tokenizer file or missing manifest entry")
    for name, digest in files.items():
        checked_hash(path / name, digest)
    config = AutoConfig.from_pretrained(path, local_files_only=True, trust_remote_code=False)
    if (config.model_type, config.hidden_size, config.num_hidden_layers,
            config.num_attention_heads) != ("bert", 768, 12, 12):
        raise ValueError("expected a Chinese BERT base-size encoder")
    if config.max_position_embeddings < MAX_LENGTH:
        raise ValueError("base cannot accept the locked 512 token window")
    return dict(authority)


def tokenizers(paths):
    return [AutoTokenizer.from_pretrained(path, local_files_only=True, trust_remote_code=False,
                                          use_fast=True) for path in paths]


def make_model(path, arm, device, pretrained=True):
    options = dict(add_pooling_layer=False, trust_remote_code=False, attn_implementation="eager")
    if pretrained:
        encoder, info = AutoModel.from_pretrained(path, local_files_only=True,
                                                  use_safetensors=(Path(path) / "model.safetensors").is_file(),
                                                  weights_only=True,
                                                  output_loading_info=True, **options)
        if info["missing_keys"] or info["mismatched_keys"] or info["error_msgs"]:
            raise ValueError(f"incomplete encoder load: {info}")
    else:
        config = AutoConfig.from_pretrained(path, local_files_only=True, trust_remote_code=False)
        encoder = AutoModel.from_config(config, **options)
    return WorkingModel(encoder, arm).to(device)


def anchor_batch(tok, anchors, device):
    ids = [tok.encode(anchors[dim], add_special_tokens=True, verbose=False) for dim in DIMENSIONS]
    if max(map(len, ids)) > MAX_LENGTH:
        raise ValueError("a definition anchor exceeds the tokenizer limit")
    return pad(tok, ids, list(map(len, ids)), device)


def get_plan(train, seed):
    by_id = {row["target_id"]: row for row in train}
    return [(batch, lock_for_batch(batch, by_id)) for batch in batches(train, seed)]


def split_counts(rows):
    summaries = {}
    for split in ("train", "dev", "calibration"):
        for source in SOURCES:
            part = [r for r in rows if r["split"] == split and r["source_type"] == source]
            by_group = Counter(r["group_id"] for r in part)
            classes = (("positive", 1), ("negative", 0), ("unknown", None))
            targets, label_groups = {}, {}
            for index, dim in enumerate(DIMENSIONS):
                targets[dim], label_groups[dim] = {}, {}
                for name, value in classes:
                    matching_groups = [r["group_id"] for r in part if r["labels"][index] == value]
                    targets[dim][name] = len(matching_groups)
                    label_groups[dim][name] = len(set(matching_groups))
            summaries[f"{source}/{split}"] = dict(
                targets=len(part), groups=len(by_group), max_targets_per_group=max(by_group.values(), default=0),
                labels=targets, label_groups=label_groups)
    return summaries


def window_summary(rows, encoded):
    counts = Counter(len(encoded[r["target_id"]]) for r in rows)
    result = dict(windows_per_target=dict(sorted(counts.items())),
                  targets=len(rows), total_windows=sum(length * count for length, count in counts.items()),
                  target_characters=sum(len(r["target_text"]) for r in rows))
    for i, field in enumerate(CONTEXT):
        available = [len(r[field] or "") for r in rows]
        kept = [max(w.context_lengths[i] for w in encoded[r["target_id"]]) for r in rows]
        result[field] = dict(total_characters=sum(available), kept_characters=sum(kept),
                             share=sum(kept) / sum(available) if sum(available) else None)
    return result


def prepare(rows, toks):
    builder = WindowBuilder(toks)
    return {row["target_id"]: builder.encode(row) for row in rows}


def train_model(model, tok, index, anchors, plan, encoded, device):
    model.train()
    optimizer = torch.optim.AdamW(model.parameters(), lr=LEARNING_RATE, weight_decay=WEIGHT_DECAY)
    n_steps = sum(any(p and n for p, n in indices) for _, indices in plan)
    if not n_steps:
        raise ValueError("no optimization step with dual-class supervision")
    scheduler = get_linear_schedule_with_warmup(optimizer, math.ceil(n_steps * WARMUP_RATIO), n_steps)
    history = []
    for batch, pairs in plan:
        record = dict(epoch=batch.epoch, targets=len(batch.ids), lr=optimizer.param_groups[0]["lr"])
        if any(pos and neg for pos, neg in pairs):
            optimizer.zero_grad(set_to_none=True)
            segment_scores = score_segments(model, tok, [encoded[i] for i in batch.ids],
                                            index, anchors, device)
            loss = objective(model.arm, segment_scores, pairs)
            if not torch.isfinite(loss):
                raise FloatingPointError("non-finite training loss")
            loss.backward()
            optimizer.step()
            scheduler.step()
            record.update(loss=loss.item(), updated=True)
        else:
            record.update(loss=None, updated=False)
        history.append(record)
    return history


@torch.inference_mode()
def predict(model, tok, index, anchors, ids, encoded, device):
    model.eval()
    predictions = []
    for start in range(0, len(ids), BATCH_SIZE):
        targets = ids[start:start + BATCH_SIZE]
        scores = score_segments(model, tok, [encoded[i] for i in targets], index, anchors, device)
        work = working_scores(model.arm, scores)
        for target, raw, value in zip(targets, scores.tolist(), work.tolist(), strict=True):
            safe_raw = [x if math.isfinite(x) else None for x in raw]
            safe_work = [x if r is not None else None for r, x in zip(safe_raw, value, strict=True)]
            predictions.append(dict(id=target, raw=safe_raw, scores=safe_work))
    return predictions


def ensemble(seed_predictions, ids):
    if not seed_predictions or any([p["id"] for p in rows] != ids for rows in seed_predictions):
        raise ValueError("seed prediction ID/order mismatch")
    joined = []
    for target, rows in zip(ids, zip(*seed_predictions, strict=True), strict=True):
        values = [list(col) for col in zip(*(r["scores"] for r in rows), strict=True)]
        scores = [sum(col) / len(col) if all(x is not None for x in col) else None
                  for col in values]
        joined.append(dict(id=target, scores=scores))
    return joined


def code_hashes():
    return {name: sha256(HERE / name) for name in CODE}


def audited_receipt(path, expected_protocol_hash=None):
    """Capture the custodian's policy-study receipt and its fingerprint in one read."""
    protocol_hash = require_locked_protocol_hash(expected_protocol_hash)
    data = Path(path).read_bytes()
    receipt = json.loads(data, object_pairs_hook=unique_fields)
    required_booleans = ("verified_group_isolation", "verified_ai_consensus",
                         "verified_attachment_audit", "verified_single_source_policy")
    required_hashes = ("package_sha256", "custodian_isolation_receipt_sha256",
                       "independent_test_seal_receipt_sha256")
    expected = {"protocol_sha256", "package_version", "train_group_cap",
                *required_booleans, *required_hashes}
    if (not isinstance(receipt, dict) or not expected <= receipt.keys()
            or receipt["protocol_sha256"] != protocol_hash
            or not identifier(receipt["package_version"])
            or not all(is_sha256(receipt[k]) for k in required_hashes)):
        raise ValueError("invalid or incompatible policy-study data audit receipt")
    if not all(receipt[k] is True for k in required_booleans):
        raise ValueError("data engineering audit is incomplete")
    return receipt, digest_bytes(data).hexdigest(), protocol_hash


def development_input(args, receipt):
    rows = development_rows(read_rows(args.data, receipt["package_sha256"]))
    if rows[0]["package_version"] != receipt["package_version"]:
        raise ValueError("development package revision mismatch")
    counts = split_counts(rows)
    train = counts["P/train"]
    cap = receipt["train_group_cap"]
    if (type(cap) is not int or cap < 1 or train["targets"] == 0
            or train["targets"] % BATCH_SIZE != 0
            or train["max_targets_per_group"] > cap):
        raise ValueError("single-source train batch completeness or per-group cap failed")
    return rows


def configured_assets(args):
    authority = read_json(args.assets)
    if authority != read_json(HERE / "base-lock.json"):
        raise ValueError("base manifest differs from the locked public revisions and file fingerprints")
    paths = [args.bert, args.macbert]
    assets = {}
    for base, path in zip(("B", "M"), paths, strict=True):
        if authority[base]["repository"] != BASES[base]:
            raise ValueError("base repository differs from the lock")
        assets[base] = asset_record(path, authority[base])
    return paths, assets


def _expected_protocol(args):
    return getattr(args, "expected_protocol_hash", None)


def audit(args):
    receipt, receipt_hash, protocol_hash = audited_receipt(args.audit, _expected_protocol(args))
    rows = development_input(args, receipt)
    paths, assets = configured_assets(args)
    anchors = load_anchors(args.protocol, expected_hash=protocol_hash)
    encoded = prepare(rows, tokenizers(paths))
    train = [r for r in rows if r["split"] == "train"]
    by_id = {r["target_id"]: r for r in train}
    result = dict(
        study=STUDY_VERSION,
        expected_fits=EXPECTED_FITS,
        assets=assets,
        anchors=anchors,
        protocol_sha256=protocol_hash,
        package_version=receipt["package_version"],
        package_sha256=receipt["package_sha256"],
        data_audit_sha256=receipt_hash,
        custodian_isolation_receipt_sha256=receipt["custodian_isolation_receipt_sha256"],
        independent_test_seal_receipt_sha256=receipt["independent_test_seal_receipt_sha256"],
        code=code_hashes(),
        coverage=split_counts(rows),
        sources=dict(P=dict(
            batches={str(seed): batch_summary(get_plan(train, seed), by_id) for seed in SEEDS},
            windows={split: window_summary([r for r in rows if r["split"] == split], encoded)
                     for split in ("train", "dev", "calibration")})),
    )
    with Path(args.out).open("x", encoding="utf8") as stream:
        json.dump(result, stream, indent=2, ensure_ascii=False, allow_nan=False)


def settings():
    return dict(study=STUDY_VERSION, sources=SOURCES, arms=ARMS, dimensions=DIMENSIONS,
                seeds=SEEDS, expected_fits=EXPECTED_FITS, epochs=EPOCHS, batch_size=BATCH_SIZE,
                max_length=MAX_LENGTH, overlap=OVERLAP, optimizer="AdamW",
                learning_rate=LEARNING_RATE, weight_decay=WEIGHT_DECAY, schedule="linear",
                warmup_ratio=WARMUP_RATIO, warmup_rounding="ceil", pair_scale=SCALE,
                pooling="masked non-special token mean + L2", window_aggregation="max raw per dimension")


def fit(args):
    if args.source != "P":
        raise ValueError("single-source policy study only supports --source P")
    receipt, receipt_hash, protocol_hash = audited_receipt(args.audit, _expected_protocol(args))
    decision_hash = verify_release(args.decision_log, args.decision_id, receipt["package_sha256"],
                                   receipt["package_version"], protocol_hash)
    rows = development_input(args, receipt)
    train = [r for r in rows if r["split"] == "train"]
    other = [r for r in rows if r["split"] != "train"]
    by_id = {r["target_id"]: r for r in rows}
    plan = get_plan(train, args.seed)
    plan_summary = batch_summary(plan, by_id)
    if not all(plan_summary["rank_comparisons"]):
        raise ValueError("one or more dimensions lack dual-class comparisons in this seed's schedule")
    if {r["split"] for r in other} != {"dev", "calibration"}:
        raise ValueError("missing policy dev or calibration groups")
    paths, assets = configured_assets(args)
    anchors = load_anchors(args.protocol, expected_hash=protocol_hash)
    device = torch.device(args.device)
    configure(args.seed, device)
    toks = tokenizers(paths)
    encoded = prepare(rows, toks)
    index = int(args.arm != "B")
    tok = toks[index]
    model = make_model(paths[index], args.arm, device)
    if device.type == "cuda":
        model.encoder.gradient_checkpointing_enable(gradient_checkpointing_kwargs={"use_reentrant": False})
    anchor_inputs = anchor_batch(tok, anchors, device) if args.arm.startswith("S-") else None
    destination = Path(args.out) / "P" / args.arm / f"seed-{args.seed}"
    with new_directory(destination) as out:
        (out / "code").mkdir()
        for filename in CODE:
            shutil.copyfile(HERE / filename, out / "code" / filename)
        write_json(out / "batches.json", [dict(**asdict(batch), supervised_indices=indices)
                                         for batch, indices in plan])
        history = train_model(model, tok, index, anchor_inputs, plan, encoded, device)
        torch.save(model.state_dict(), out / "final.pt")
        write_rows(out / "training.jsonl", history)
        for split in ("dev", "calibration"):
            ids = [r["target_id"] for r in other if r["split"] == split]
            write_rows(out / f"{split}.jsonl", predict(model, tok, index, anchor_inputs, ids, encoded, device))
        write_json(out / "run.json", dict(
            study=STUDY_VERSION, source="P", arm=args.arm, seed=args.seed,
            mode="released", recipe=settings(), environment=environment(device),
            protocol_sha256=protocol_hash, command=shlex.join(sys.argv),
            decision_id=args.decision_id, decision_log_sha256=decision_hash,
            package_version=receipt["package_version"],
            package_sha256=receipt["package_sha256"],
            data_audit_sha256=receipt_hash, code=code_hashes(), bases=assets, anchors=anchors,
            gradient_checkpointing=device.type == "cuda",
            parameter_count=sum(p.numel() for p in model.parameters()),
            trainable_parameter_count=sum(p.numel() for p in model.parameters() if p.requires_grad),
            plan=plan_summary, windows=window_summary(train, encoded),
            artifacts={name: sha256(out / name) for name in ("final.pt", "batches.json",
                       "dev.jsonl", "calibration.jsonl", "training.jsonl")}))


def combine(args):
    receipt, receipt_hash, protocol_hash = audited_receipt(args.audit, _expected_protocol(args))
    rows = development_input(args, receipt)
    by_id = {r["target_id"]: r for r in rows}
    conditions, shared_plans, shared_bases = {}, {}, None
    with new_directory(Path(args.out)) as out:
        for arm in ARMS:
            condition = f"P/{arm}"
            target = out / "P" / arm
            target.mkdir(parents=True)
            condition_info, thresholds = {}, {}
            for split in ("calibration", "dev"):
                ids = [r["target_id"] for r in rows if r["split"] == split]
                seeds = []
                for seed in SEEDS:
                    folder = Path(args.runs) / "P" / arm / f"seed-{seed}"
                    run = read_json(folder / "run.json")
                    if ((run.get("study"), run["source"], run["arm"], run["seed"], run["mode"]) !=
                            (STUDY_VERSION, "P", arm, seed, "released")
                            or run["protocol_sha256"] != protocol_hash
                            or run["package_sha256"] != receipt["package_sha256"]
                            or run["package_version"] != receipt["package_version"]
                            or run["data_audit_sha256"] != receipt_hash
                            or run["code"] != code_hashes()):
                        raise ValueError("run is not from the locked policy package and implementation")
                    if shared_bases is None:
                        shared_bases = run["bases"]
                    plan_hash = run["artifacts"]["batches.json"]
                    if (run["bases"] != shared_bases or
                            shared_plans.setdefault(seed, plan_hash) != plan_hash):
                        raise ValueError("comparison arms used different bases or logical batches")
                    for name, digest in run["artifacts"].items():
                        checked_hash(folder / name, digest)
                    seeds.append(read_rows(folder / f"{split}.jsonl"))
                    condition_info[str(seed)] = dict(run_sha256=sha256(folder / "run.json"),
                                                     checkpoint_sha256=run["artifacts"]["final.pt"])
                scores = ensemble(seeds, ids)
                write_rows(target / f"ensemble-{split}.jsonl", scores)
                groups = [by_id[i]["group_id"] for i in ids]
                report = {}
                for i, dim in enumerate(DIMENSIONS):
                    labels = [by_id[id_]["labels"][i] for id_ in ids]
                    values = [r["scores"][i] for r in scores]
                    if split == "calibration":
                        thresholds[dim] = calibration(labels, values, groups)
                    else:
                        cut = thresholds[dim]["threshold"]
                        report[dim] = dict(ensemble=metrics(labels, values, groups, cut),
                                           seeds={str(seed): metrics(labels, [r["scores"][i] for r in pred],
                                                                     groups, cut)
                                                  for seed, pred in zip(SEEDS, seeds, strict=True)})
                write_json(target / ("thresholds.json" if split == "calibration" else "dev-metrics.json"),
                           thresholds if split == "calibration" else report)
            conditions[condition] = dict(seeds=condition_info,
                                         thresholds_sha256=sha256(target / "thresholds.json"))
        write_json(out / "candidate-manifest.json", dict(
            study=STUDY_VERSION,
            expected_fits=EXPECTED_FITS,
            protocol_sha256=protocol_hash,
            package_version=receipt["package_version"],
            package_sha256=receipt["package_sha256"],
            data_audit_sha256=receipt_hash,
            code=code_hashes(),
            conditions=conditions,
            status="candidate_manifest_for_astra_review"))


def blind_predict(args):
    protocol_hash = require_locked_protocol_hash(_expected_protocol(args))
    manifest_hash = checked_hash(args.freeze, args.freeze_sha256)
    decision_hash = verify_decision(args.decision_log, args.decision_id, manifest_hash,
                                    "model freeze", protocol_hash=protocol_hash)
    manifest = read_json(args.freeze)
    conditions = {f"P/{arm}" for arm in ARMS}
    if (manifest.get("study") != STUDY_VERSION
            or manifest["protocol_sha256"] != protocol_hash
            or manifest["code"] != code_hashes()
            or set(manifest["conditions"]) != conditions):
        raise ValueError("incomplete or incompatible frozen policy model matrix")
    paths, assets = configured_assets(args)
    toks = tokenizers(paths)
    anchors = load_anchors(args.protocol, expected_hash=protocol_hash)
    device = torch.device(args.device)
    configure(SEEDS[0], device)
    input_hash = sha256(args.input)
    rows = blind_rows(read_rows(args.input))
    checked_hash(args.input, input_hash)
    encoded = {r["opaque_eval_id"]: w for r, w in zip(rows, map(WindowBuilder(toks).encode, rows), strict=True)}
    ids = list(encoded)
    with new_directory(Path(args.out)) as out:
        output, details = [], []
        for condition, info in manifest["conditions"].items():
            source, arm = condition.split("/")
            index = int(arm != "B")
            tok = toks[index]
            anchor_inputs = anchor_batch(tok, anchors, device) if arm.startswith("S-") else None
            thresholds_file = Path(args.freeze).parent / source / arm / "thresholds.json"
            checked_hash(thresholds_file, info["thresholds_sha256"])
            thresholds = read_json(thresholds_file)
            seeds = []
            for seed in SEEDS:
                folder = Path(args.runs) / source / arm / f"seed-{seed}"
                spec = info["seeds"][str(seed)]
                checked_hash(folder / "run.json", spec["run_sha256"])
                run = read_json(folder / "run.json")
                if (run.get("study") != STUDY_VERSION or run["protocol_sha256"] != protocol_hash
                        or run["bases"] != assets or run["anchors"] != anchors
                        or run["code"] != code_hashes()):
                    raise ValueError("frozen model provenance differs from supplied assets")
                checked_hash(folder / "final.pt", spec["checkpoint_sha256"])
                model = make_model(paths[index], arm, device, pretrained=False)
                model.load_state_dict(torch.load(folder / "final.pt", map_location="cpu", weights_only=True))
                seeds.append(predict(model, tok, index, anchor_inputs, ids, encoded, device))
                del model
            for seed, values in zip((*SEEDS, "ensemble"), (*seeds, ensemble(seeds, ids)), strict=True):
                for row in values:
                    scores = row["scores"]
                    status = ["scored" if value is not None else "missing_score" for value in scores]
                    record = dict(opaque_eval_id=row["id"], model_condition=condition, seed=seed,
                                  scores_R_C_A_E=scores, scoring_status=status)
                    detail = dict(opaque_eval_id=row["id"], model_condition=condition, seed=seed)
                    if "raw" in row:
                        detail["raw_R_C_A_E"] = row["raw"]
                    else:
                        detail["decisions_R_C_A_E"] = [
                            None if cut is None or score is None else int(score >= cut)
                            for cut, score in zip((thresholds[d]["threshold"] for d in DIMENSIONS),
                                                  scores, strict=True)]
                    output.append(record)
                    details.append(detail)
        write_rows(out / "predictions.jsonl", output)
        write_rows(out / "custody-details.jsonl", details)
        write_json(out / "receipt.json", dict(
            study=STUDY_VERSION,
            queue=getattr(args, "queue_name", "unspecified"),
            protocol_sha256=protocol_hash,
            freeze_sha256=manifest_hash,
            input_sha256=input_hash,
            predictions_sha256=sha256(out / "predictions.jsonl"),
            custody_details_sha256=sha256(out / "custody-details.jsonl"),
            code=code_hashes(),
            freeze_decision_id=args.decision_id,
            freeze_decision_log_sha256=decision_hash,
            rows=len(ids),
            prediction_rows=len(output),
            environment=environment(device)))


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    for name, action in (("audit", audit), ("fit", fit), ("combine", combine), ("predict", blind_predict)):
        cmd = sub.add_parser(name)
        cmd.set_defaults(action=action)
        cmd.add_argument("--out", type=Path, required=True)
        if name != "combine":
            cmd.add_argument("--protocol", type=Path,
                             default=ROOT / "coordination/policy-study-v1/protocol_v1.1.md")
            for key in ("bert", "macbert", "assets"):
                cmd.add_argument(f"--{key}", type=Path, required=True)
        if name != "predict":
            for key in ("data", "audit"):
                cmd.add_argument(f"--{key}", type=Path, required=True)
        if name in ("combine", "predict"):
            cmd.add_argument("--runs", type=Path, required=True)
        if name in ("fit", "predict"):
            cmd.add_argument("--device", choices=("cpu", "cuda"), default="cuda")
            cmd.add_argument("--decision-log", type=Path, default=ROOT / "coordination/decision_log.md")
            cmd.add_argument("--decision-id", required=True)
        if name == "fit":
            cmd.add_argument("--source", choices=SOURCES, default="P")
            cmd.add_argument("--arm", choices=ARMS, required=True)
            cmd.add_argument("--seed", type=int, choices=SEEDS, required=True)
        if name == "predict":
            cmd.add_argument("--input", type=Path, required=True)
            cmd.add_argument("--freeze", type=Path, required=True)
            cmd.add_argument("--freeze-sha256", required=True)
            cmd.add_argument("--queue-name",
                             choices=("policy_representative", "policy_challenge", "news_secondary"),
                             default="policy_representative")
    return parser.parse_args()


if __name__ == "__main__":
    arguments = parse_args()
    arguments.action(arguments)

"""P/dev (150-row development split) evaluation, Gate 1 calibration, and exp1_freeze_manifest generator."""

import argparse
from pathlib import Path
from statistics import median
from typing import Any, Dict, List, Optional, Sequence, Tuple

from .config import (
    DIMENSIONS,
    LOCKED_STAGE2_PROTOCOL_HASH,
    STUDY_VERSION,
    verify_stage2_protocol,
)
from .io_utils import compute_sha256, read_json, read_jsonl, write_json


def compute_average_precision(labels: Sequence[int], scores: Sequence[float]) -> Optional[float]:
    """Compute standard step-wise Average Precision; return None if positive or negative count is 0."""
    n_pos = sum(1 for y in labels if y == 1)
    n_neg = sum(1 for y in labels if y == 0)
    if n_pos == 0 or n_neg == 0:
        return None
    paired = sorted(zip(scores, labels), key=lambda x: x[0], reverse=True)
    tp = 0
    ap_sum = 0.0
    for idx, (_score, y) in enumerate(paired, start=1):
        if y == 1:
            tp += 1
            ap_sum += tp / idx
    return ap_sum / n_pos


def compute_10bin_ece_and_brier(
    labels: Sequence[int], scores: Sequence[float]
) -> Tuple[Optional[float], Optional[float]]:
    """Compute unweighted 10-bin ECE and Brier score over explicit samples."""
    n = len(labels)
    if n == 0:
        return None, None
    brier = sum((p - y) ** 2 for y, p in zip(labels, scores)) / n
    ece = 0.0
    for b in range(10):
        lo = b / 10.0
        hi = (b + 1) / 10.0
        if b == 0:
            idxs = [i for i, p in enumerate(scores) if lo <= p <= hi]
        else:
            idxs = [i for i, p in enumerate(scores) if lo < p <= hi]
        if not idxs:
            continue
        acc = sum(labels[i] for i in idxs) / len(idxs)
        conf = sum(scores[i] for i in idxs) / len(idxs)
        ece += (len(idxs) / n) * abs(acc - conf)
    return ece, brier


def evaluate_predictions_on_pdev(
    dev_rows: List[Dict[str, Any]],
    pred_rows: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """Evaluate one arm's predictions on P/dev with strict mask handling (never zero-fill nulls)."""
    for row in dev_rows:
        if row.get("split") != "dev" or "labels" not in row or "label_mask" not in row:
            raise ValueError("pdev_eval only accepts P/dev rows with split=='dev', labels, and label_mask.")

    pred_by_id: Dict[str, Dict[str, Any]] = {}
    for p in pred_rows:
        uid = p.get("target_id") or p.get("unit_id")
        if uid:
            pred_by_id[str(uid)] = p

    dim_metrics: Dict[str, Dict[str, Any]] = {}
    valid_mass_medians: Dict[str, Optional[float]] = {}

    for dim in DIMENSIONS:
        y_true: List[int] = []
        y_score: List[float] = []
        v_masses: List[float] = []

        for row in dev_rows:
            uid = str(row["target_id"])
            if uid not in pred_by_id:
                raise ValueError(f"Missing prediction for P/dev target_id: {uid}")
            pred = pred_by_id[uid]
            vm = pred.get("valid_mass")
            if isinstance(vm, dict) and vm.get(dim) is not None:
                v_masses.append(float(vm[dim]))

            mask_val = row["label_mask"].get(dim, 0)
            label_val = row["labels"].get(dim)
            # 严格跳过 label = null 或 label_mask = 0 的屏蔽项，严禁补零
            if mask_val != 1 or label_val is None:
                continue
            y_true.append(int(label_val))
            y_score.append(float(pred["probs"][dim]))

        pos_count = sum(1 for y in y_true if y == 1)
        neg_count = sum(1 for y in y_true if y == 0)
        ap = compute_average_precision(y_true, y_score)
        ece, brier = compute_10bin_ece_and_brier(y_true, y_score)
        fp_050 = sum(1 for y, p in zip(y_true, y_score) if y == 0 and p >= 0.5)

        dim_metrics[dim] = {
            "explicit_count": len(y_true),
            "pos_count": pos_count,
            "neg_count": neg_count,
            "ap": round(ap, 6) if ap is not None else None,
            "ece_10bin": round(ece, 6) if ece is not None else None,
            "brier_score": round(brier, 6) if brier is not None else None,
            "fp_050": int(fp_050),
        }
        valid_mass_medians[dim] = round(float(median(v_masses)), 6) if v_masses else None

    return {
        "dimensions": dim_metrics,
        "valid_mass_medians": valid_mass_medians,
    }


def calibrate_gate1_threshold(
    dev_rows: List[Dict[str, Any]],
    arm1_pred_rows: List[Dict[str, Any]],
    min_r_recall: float = 0.98,
) -> Dict[str, Any]:
    """Find highest tau_G1 on Arm-1 achieving R positive recall >= min_r_recall, reporting filter rate & C/A/E recall."""
    pred_by_id = {str(p.get("target_id") or p.get("unit_id")): p for p in arm1_pred_rows}
    candidates = sorted(
        {
            0.0,
            *[
                float((pred_by_id[str(r["target_id"])]["gate1"] or {}).get("reranker_score") or 0.0)
                for r in dev_rows
            ],
        }
    )

    def _stats_at(tau: float) -> Dict[str, Any]:
        total = len(dev_rows)
        kept = 0
        pos_totals = {d: 0 for d in DIMENSIONS}
        pos_kept = {d: 0 for d in DIMENSIONS}
        for row in dev_rows:
            uid = str(row["target_id"])
            g1 = pred_by_id[uid]["gate1"]
            passed = bool(g1.get("rule_pass", True)) and float(g1.get("reranker_score") or 0.0) >= tau
            if passed:
                kept += 1
            for d in DIMENSIONS:
                if row["label_mask"].get(d, 0) == 1 and row["labels"].get(d) == 1:
                    pos_totals[d] += 1
                    if passed:
                        pos_kept[d] += 1
        recalls = {
            d: (round(pos_kept[d] / pos_totals[d], 6) if pos_totals[d] > 0 else None)
            for d in DIMENSIONS
        }
        return {
            "tau_G1": round(tau, 6),
            "overall_filtered_rate": round(1.0 - (kept / total), 6) if total > 0 else 0.0,
            "kept_count": kept,
            "total_count": total,
            "r_recall": recalls["R"],
            "cae_recall": {d: recalls[d] for d in ("C", "A", "E")},
        }

    best = None
    for tau in candidates:
        st = _stats_at(tau)
        if st["r_recall"] is not None and st["r_recall"] >= min_r_recall:
            best = st
    if best is None:
        best = _stats_at(0.0)
        best["warning"] = f"Max reachable R recall is {best['r_recall']} (< {min_r_recall})."
    return best


def nominate_primary_arm(
    arm2_eval: Dict[str, Any],
    arm2_receipt: Dict[str, Any],
    arm3_eval: Dict[str, Any],
    arm3_receipt: Dict[str, Any],
) -> Tuple[str, str]:
    """Select nominated_primary_arm ('Arm-2' or 'Arm-3') following protocol_exp1_v2.0.md section 5.3."""
    r_ap_2 = arm2_eval["dimensions"]["R"]["ap"] or 0.0
    r_ap_3 = arm3_eval["dimensions"]["R"]["ap"] or 0.0
    ece_2 = arm2_eval["dimensions"]["R"]["ece_10bin"] or 1.0
    ece_3 = arm3_eval["dimensions"]["R"]["ece_10bin"] or 1.0
    fp_ae_2 = arm2_eval["dimensions"]["A"]["fp_050"] + arm2_eval["dimensions"]["E"]["fp_050"]
    fp_ae_3 = arm3_eval["dimensions"]["A"]["fp_050"] + arm3_eval["dimensions"]["E"]["fp_050"]
    lat_2 = float(arm2_receipt.get("avg_latency_ms") or 0.0)
    lat_3 = float(arm3_receipt.get("avg_latency_ms") or 0.0)

    speedup_ok = lat_3 > 0 and lat_2 <= 0.75 * lat_3
    if (
        abs(r_ap_2 - r_ap_3) <= 0.0200
        and (fp_ae_2 - fp_ae_3) <= 1
        and (ece_2 - ece_3) <= 0.0200
        and speedup_ok
    ):
        return "Arm-2", "Arm-2 matches Arm-3 within protocol 5.3 tolerance with >=25% speedup."

    if r_ap_3 > r_ap_2 or (abs(r_ap_3 - r_ap_2) <= 0.005 and fp_ae_3 < fp_ae_2):
        return "Arm-3", "Arm-3 leads on P/dev R AP or A/E false-positive suppression."
    return "Arm-2", "Arm-2 leads on P/dev R AP and/or A/E false-positive suppression."


def build_freeze_manifest(
    dev_path: Path,
    prompt_path: Path,
    arm_outputs: Dict[str, Tuple[Path, Path]],
    manifest_path: Path,
    protocol_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """Generate stage2-decision/exp1_freeze_manifest.json from P/dev runs of Arm-1, Arm-2, Arm-3."""
    protocol_sha = verify_stage2_protocol(protocol_path=protocol_path)
    dev_rows = read_jsonl(dev_path)
    prompt_cfg = read_json(prompt_path)

    arms_block: Dict[str, Any] = {}
    evals: Dict[str, Dict[str, Any]] = {}
    receipts: Dict[str, Dict[str, Any]] = {}

    for arm_id in ("Arm-1", "Arm-2", "Arm-3"):
        pred_path, rec_path = arm_outputs[arm_id]
        pred_rows = read_jsonl(pred_path)
        receipt = read_json(rec_path)
        ev = evaluate_predictions_on_pdev(dev_rows, pred_rows)
        evals[arm_id] = ev
        receipts[arm_id] = receipt
        arms_block[arm_id] = {
            "model_id": receipt["model_id"],
            "model_revision": receipt["model_revision"],
            "device_name": receipt["device_name"],
            "peak_vram_gb": receipt["peak_vram_gb"],
            "avg_latency_ms": receipt["avg_latency_ms"],
            "single_token_ids": receipt.get("single_token_ids"),
            "valid_mass_medians": ev["valid_mass_medians"],
            "pdev_metrics": ev["dimensions"],
        }

    gate1_cal = calibrate_gate1_threshold(dev_rows, read_jsonl(arm_outputs["Arm-1"][0]))
    nominated, nom_reason = nominate_primary_arm(
        evals["Arm-2"], receipts["Arm-2"], evals["Arm-3"], receipts["Arm-3"]
    )

    manifest = {
        "study_version": STUDY_VERSION,
        "protocol_sha256": protocol_sha,
        "expected_protocol_sha256": LOCKED_STAGE2_PROTOCOL_HASH,
        "p_dev_sha256": compute_sha256(dev_path),
        "prompt_version": prompt_cfg["prompt_version"],
        "prompt_sha256": compute_sha256(prompt_path),
        "nominated_primary_arm": nominated,
        "nomination_reason": nom_reason,
        "gate1_calibration": gate1_cal,
        "arms": arms_block,
    }
    write_json(manifest_path, manifest)
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate P/dev runs and generate exp1_freeze_manifest.json")
    parser.add_argument("--dev", required=True, type=Path, help="Path to p_dev_150.jsonl")
    parser.add_argument("--prompt-config", required=True, type=Path, help="Path to v2_decision_prompts.json")
    parser.add_argument("--protocol", type=Path, default=None, help="Explicit path to protocol_exp1_v2.0.md")
    parser.add_argument("--arm1-pred", required=True, type=Path)
    parser.add_argument("--arm1-receipt", required=True, type=Path)
    parser.add_argument("--arm2-pred", required=True, type=Path)
    parser.add_argument("--arm2-receipt", required=True, type=Path)
    parser.add_argument("--arm3-pred", required=True, type=Path)
    parser.add_argument("--arm3-receipt", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path, help="Output exp1_freeze_manifest.json path")
    args = parser.parse_args()

    manifest = build_freeze_manifest(
        dev_path=args.dev,
        prompt_path=args.prompt_config,
        arm_outputs={
            "Arm-1": (args.arm1_pred, args.arm1_receipt),
            "Arm-2": (args.arm2_pred, args.arm2_receipt),
            "Arm-3": (args.arm3_pred, args.arm3_receipt),
        },
        manifest_path=args.output,
        protocol_path=args.protocol,
    )
    import json
    print(json.dumps(manifest, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

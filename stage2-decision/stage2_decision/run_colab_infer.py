"""Unified Colab inference CLI for STAGE2-EXP1/1.0 (Arm-1 / Arm-2 / Arm-3)."""

import argparse
from pathlib import Path
from statistics import median
import time
from typing import Any, Dict, List, Optional

from .config import (
    ARM_SPECS,
    DEFAULT_DRIVE_DIR,
    DEFAULT_FLUSH_INTERVAL,
    DIMENSIONS,
    resolve_arm_id,
    verify_stage2_protocol,
)
from .gate1 import BgeRerankerRunner
from .io_utils import (
    ResumableJsonlWriter,
    build_output_record,
    extract_unit_id,
    read_json,
    read_jsonl,
    validate_input_rows,
    write_prediction_receipt,
)
from .logits_engine import CausalLogitsDecisionEngine, detect_device_and_dtype


def _default_prompt_path() -> Path:
    return Path(__file__).resolve().parent.parent / "prompts" / "v2_decision_prompts.json"


def _load_gate1_score_map(path: Optional[Path]) -> Dict[str, Optional[float]]:
    if path is None or not Path(path).exists():
        return {}
    scores: Dict[str, Optional[float]] = {}
    for row in read_jsonl(Path(path)):
        uid = row.get("unit_id") or row.get("opaque_eval_id") or row.get("target_id")
        gate1 = row.get("gate1") or {}
        if uid and "reranker_score" in gate1:
            scores[str(uid)] = gate1["reranker_score"]
    return scores


def run_inference(
    arm: str,
    input_path: Path,
    output_path: Optional[Path] = None,
    receipt_path: Optional[Path] = None,
    prompt_path: Optional[Path] = None,
    drive_dir: Path = Path(DEFAULT_DRIVE_DIR),
    revision: Optional[str] = None,
    flush_interval: int = DEFAULT_FLUSH_INTERVAL,
    max_samples: Optional[int] = None,
    gate1_scores_file: Optional[Path] = None,
    protocol_path: Optional[Path] = None,
) -> Dict[str, Any]:
    import torch

    verify_stage2_protocol(protocol_path=protocol_path)
    arm_id = resolve_arm_id(arm)
    spec = ARM_SPECS[arm_id]
    in_path = Path(input_path)
    p_path = Path(prompt_path) if prompt_path else _default_prompt_path()
    prompt_cfg = read_json(p_path)

    rows = read_jsonl(in_path)
    input_mode = validate_input_rows(rows)
    if max_samples is not None:
        if input_mode == "blind":
            raise ValueError("--max-samples is forbidden on blind test inputs.")
        rows = rows[:max_samples]

    out_path = Path(output_path) if output_path else Path(drive_dir) / f"{arm_id}_{in_path.stem}.jsonl"
    rec_path = Path(receipt_path) if receipt_path else out_path.with_suffix(".receipt.json")
    gate1_map = _load_gate1_score_map(gate1_scores_file)

    if torch.cuda.is_available():
        torch.cuda.reset_peak_memory_stats()

    t_load0 = time.perf_counter()
    if spec.engine_type == "reranker":
        device, dtype, dev_name = detect_device_and_dtype()
        runner, resolved_rev = BgeRerankerRunner.from_pretrained(
            model_id=spec.model_id,
            revision=revision or spec.default_revision,
            device=device,
            dtype=dtype,
        )
    else:
        runner, resolved_rev, dev_name = CausalLogitsDecisionEngine.from_pretrained(
            arm_spec=spec,
            prompt_cfg=prompt_cfg,
            revision=revision,
        )
    load_time_s = time.perf_counter() - t_load0

    resumed_skipped = 0
    newly_processed = 0
    latencies_ms: List[float] = []
    valid_masses: Dict[str, List[float]] = {d: [] for d in DIMENSIONS}

    with ResumableJsonlWriter(out_path, flush_interval=flush_interval) as writer:
        for row in rows:
            uid = extract_unit_id(row)
            if writer.is_completed(uid, arm_id):
                resumed_skipped += 1
                continue

            t0 = time.perf_counter()
            if spec.engine_type == "reranker":
                pred = runner.score_arm1(row, prompt_cfg)
            else:
                pred = runner.predict_row(row, gate1_reranker_score=gate1_map.get(uid))
            latency_ms = (time.perf_counter() - t0) * 1000.0
            latencies_ms.append(latency_ms)

            vm = pred.get("valid_mass")
            if isinstance(vm, dict):
                for d in DIMENSIONS:
                    if vm.get(d) is not None:
                        valid_masses[d].append(float(vm[d]))

            record = build_output_record(row, arm_id=arm_id, prediction=pred, latency_ms=latency_ms)
            writer.write(record)
            newly_processed += 1

    peak_vram_gb = (
        torch.cuda.max_memory_allocated() / (1024 ** 3) if torch.cuda.is_available() else 0.0
    )
    avg_latency_ms = sum(latencies_ms) / len(latencies_ms) if latencies_ms else 0.0
    single_token_ids = (
        {"binary": runner.binary_token_ids, "action_specificity": runner.spec_token_ids}
        if spec.engine_type == "causal_logits"
        else None
    )
    vm_medians = (
        {d: round(float(median(valid_masses[d])), 6) for d in DIMENSIONS if valid_masses[d]}
        if spec.engine_type == "causal_logits"
        else None
    )

    receipt = write_prediction_receipt(
        receipt_path=rec_path,
        input_path=in_path,
        output_path=out_path,
        prompt_path=p_path,
        arm_id=arm_id,
        model_id=spec.model_id,
        model_revision=resolved_rev,
        device_name=dev_name,
        peak_vram_gb=peak_vram_gb,
        load_time_s=load_time_s,
        avg_latency_ms=avg_latency_ms,
        total_rows=len(rows),
        resumed_skipped=resumed_skipped,
        newly_processed=newly_processed,
        input_mode=input_mode,
        single_token_ids=single_token_ids,
        valid_mass_medians=vm_medians,
    )
    return receipt


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="STAGE2-EXP1/1.0 Colab Open-Source JEV Inference CLI")
    parser.add_argument("--arm", required=True, help="Arm-1 (BGE-M3), Arm-2 (Qwen3-8B), or Arm-3 (Qwen2.5-14B-NF4)")
    parser.add_argument("--input", required=True, type=Path, help="Path to input JSONL (dev or 6-field blind)")
    parser.add_argument("--output", type=Path, default=None, help="Output JSONL path (defaults to --drive-dir)")
    parser.add_argument("--receipt", type=Path, default=None, help="Receipt JSON path")
    parser.add_argument("--prompt-config", type=Path, default=None, help="Frozen prompt JSON path")
    parser.add_argument("--drive-dir", type=Path, default=Path(DEFAULT_DRIVE_DIR), help="Google Drive persistent dir")
    parser.add_argument("--revision", type=str, default=None, help="Override Hugging Face model commit revision")
    parser.add_argument("--flush-interval", type=int, default=DEFAULT_FLUSH_INTERVAL, help="Flush every N rows")
    parser.add_argument("--max-samples", type=int, default=None, help="Optional cap for dev benchmarking")
    parser.add_argument("--gate1-scores-file", type=Path, default=None, help="Optional Arm-1 JSONL to attach gate1 score")
    parser.add_argument("--protocol", type=Path, default=None, help="Explicit path to stage2/protocol_exp1_v2.0.md")
    return parser


def main() -> None:
    args = build_parser().parse_args()
    receipt = run_inference(
        arm=args.arm,
        input_path=args.input,
        output_path=args.output,
        receipt_path=args.receipt,
        prompt_path=args.prompt_config,
        drive_dir=args.drive_dir,
        revision=args.revision,
        flush_interval=args.flush_interval,
        max_samples=args.max_samples,
        gate1_scores_file=args.gate1_scores_file,
        protocol_path=args.protocol,
    )
    import json
    print(json.dumps(receipt, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

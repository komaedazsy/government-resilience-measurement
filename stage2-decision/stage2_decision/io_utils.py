"""Resumable JSONL I/O, input contract validation, and SHA-256 receipt generation."""

from hashlib import file_digest
import json
import os
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

from .config import (
    BLIND_INPUT_WHITELIST,
    DEFAULT_FLUSH_INTERVAL,
    DEV_INPUT_WHITELIST,
    FORBIDDEN_BLIND_KEYS,
    STUDY_VERSION,
)


def compute_sha256(path: Path) -> str:
    with Path(path).open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def read_json(path: Path) -> Dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf8"))


def write_json(path: Path, payload: Dict[str, Any]) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
        encoding="utf8",
    )


def read_jsonl(path: Path) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    with Path(path).open("r", encoding="utf8") as stream:
        for line in stream:
            stripped = line.strip()
            if stripped:
                rows.append(json.loads(stripped))
    return rows


def extract_unit_id(row: Dict[str, Any]) -> str:
    """Extract canonical unit_id from either blind (opaque_eval_id) or dev (target_id) rows."""
    if "opaque_eval_id" in row and isinstance(row["opaque_eval_id"], str) and row["opaque_eval_id"].strip():
        return row["opaque_eval_id"].strip()
    if "target_id" in row and isinstance(row["target_id"], str) and row["target_id"].strip():
        return row["target_id"].strip()
    raise ValueError("Row must contain non-empty 'opaque_eval_id' or 'target_id'.")


def validate_input_rows(rows: List[Dict[str, Any]]) -> str:
    """Validate input rows against dev or blind schema. Returns 'blind' or 'dev'."""
    if not rows:
        raise ValueError("Input JSONL is empty.")

    first_keys = set(rows[0].keys())
    if first_keys == BLIND_INPUT_WHITELIST:
        mode = "blind"
    elif first_keys == DEV_INPUT_WHITELIST:
        mode = "dev"
    else:
        raise ValueError(f"Unexpected input schema keys: {sorted(first_keys)}")

    seen_ids: Set[str] = set()
    for idx, row in enumerate(rows):
        keys = set(row.keys())
        if mode == "blind":
            if keys & FORBIDDEN_BLIND_KEYS:
                raise ValueError(f"Row {idx} contains forbidden blind keys: {sorted(keys & FORBIDDEN_BLIND_KEYS)}")
            if keys != BLIND_INPUT_WHITELIST:
                raise ValueError(f"Row {idx} does not match 6-field blind whitelist.")
        else:
            if keys != DEV_INPUT_WHITELIST:
                raise ValueError(f"Row {idx} does not match dev schema.")
        uid = extract_unit_id(row)
        if uid in seen_ids:
            raise ValueError(f"Duplicate unit_id detected: {uid}")
        seen_ids.add(uid)
    return mode


def build_output_record(
    input_row: Dict[str, Any],
    arm_id: str,
    prediction: Dict[str, Any],
    latency_ms: float,
) -> Dict[str, Any]:
    """Build output JSONL record preserving original target_id / opaque_eval_id alongside unit_id."""
    record: Dict[str, Any] = {
        "unit_id": extract_unit_id(input_row),
        "arm_id": arm_id,
    }
    if "opaque_eval_id" in input_row:
        record["opaque_eval_id"] = input_row["opaque_eval_id"]
    if "target_id" in input_row:
        record["target_id"] = input_row["target_id"]

    record.update(prediction)
    record["latency_ms"] = round(float(latency_ms), 3)
    return record


class ResumableJsonlWriter:
    """Append-only JSONL writer with automatic resume by (unit_id, arm_id) and periodic fsync."""

    def __init__(self, output_path: Path, flush_interval: int = DEFAULT_FLUSH_INTERVAL):
        self.output_path = Path(output_path)
        self.flush_interval = max(1, int(flush_interval))
        self.completed_keys: Set[Tuple[str, str]] = self._scan_completed()
        self._pending_since_flush = 0
        self._stream = None

    def _scan_completed(self) -> Set[Tuple[str, str]]:
        completed: Set[Tuple[str, str]] = set()
        if not self.output_path.exists():
            return completed
        with self.output_path.open("r", encoding="utf8") as stream:
            for line in stream:
                stripped = line.strip()
                if not stripped:
                    continue
                obj = json.loads(stripped)
                uid = obj.get("unit_id") or obj.get("opaque_eval_id") or obj.get("target_id")
                arm_id = obj.get("arm_id")
                if uid and arm_id:
                    completed.add((str(uid), str(arm_id)))
        return completed

    def is_completed(self, unit_id: str, arm_id: str) -> bool:
        return (unit_id, arm_id) in self.completed_keys

    def __enter__(self) -> "ResumableJsonlWriter":
        self.output_path.parent.mkdir(parents=True, exist_ok=True)
        self._stream = self.output_path.open("a", encoding="utf8")
        return self

    def write(self, record: Dict[str, Any]) -> None:
        if self._stream is None:
            raise RuntimeError("ResumableJsonlWriter must be used as a context manager.")
        uid = str(record["unit_id"])
        arm_id = str(record["arm_id"])
        line = json.dumps(record, ensure_ascii=False, allow_nan=False) + "\n"
        self._stream.write(line)
        self.completed_keys.add((uid, arm_id))
        self._pending_since_flush += 1
        if self._pending_since_flush >= self.flush_interval:
            self.flush()

    def flush(self) -> None:
        if self._stream is not None:
            self._stream.flush()
            os.fsync(self._stream.fileno())
            self._pending_since_flush = 0

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        if self._stream is not None:
            self.flush()
            self._stream.close()
            self._stream = None


def write_prediction_receipt(
    receipt_path: Path,
    input_path: Path,
    output_path: Path,
    prompt_path: Path,
    arm_id: str,
    model_id: str,
    model_revision: str,
    device_name: str,
    peak_vram_gb: float,
    load_time_s: float,
    avg_latency_ms: float,
    total_rows: int,
    resumed_skipped: int,
    newly_processed: int,
    input_mode: str,
    single_token_ids: Optional[Dict[str, Any]] = None,
    valid_mass_medians: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    receipt = {
        "study_version": STUDY_VERSION,
        "arm_id": arm_id,
        "model_id": model_id,
        "model_revision": model_revision,
        "input_mode": input_mode,
        "input_path": str(input_path),
        "input_sha256": compute_sha256(input_path),
        "output_path": str(output_path),
        "output_sha256": compute_sha256(output_path),
        "prompt_path": str(prompt_path),
        "prompt_sha256": compute_sha256(prompt_path),
        "device_name": device_name,
        "peak_vram_gb": round(float(peak_vram_gb), 4),
        "load_time_s": round(float(load_time_s), 3),
        "avg_latency_ms": round(float(avg_latency_ms), 3),
        "total_rows": int(total_rows),
        "resumed_skipped": int(resumed_skipped),
        "newly_processed": int(newly_processed),
        "single_token_ids": single_token_ids,
        "valid_mass_medians": valid_mass_medians,
    }
    write_json(receipt_path, receipt)
    return receipt

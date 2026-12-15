"""Protocol anchors, input/output contracts, and model arm specifications for STAGE2-EXP1/1.0."""

from dataclasses import dataclass
from hashlib import file_digest
from pathlib import Path
from typing import Dict, Optional, Tuple

STUDY_VERSION = "STAGE2-EXP1/1.0"
THEORY_VERSION = "V2.0-Decision"
LOCKED_EXP1_PROTOCOL_SHA256 = "b48d00b74c613e72bb2650fa5a468997b5406f7440c6e1838469ebf16c91066e"
LOCKED_STAGE2_PROTOCOL_HASH = LOCKED_EXP1_PROTOCOL_SHA256
P_DEV_SHA256 = "dd295ee4dbae80ee61a6d9d71f70e8f5ea8cadf5ed73d2822adda476010a4be7"

DIMENSIONS: Tuple[str, ...] = ("R", "C", "A", "E")
BINARY_TOKENS: Tuple[str, ...] = ("Y", "N")
SPECIFICITY_TOKENS: Tuple[str, ...] = ("0", "1", "2")

TEXT_FIELDS: Tuple[str, ...] = (
    "title",
    "section",
    "previous_same_section",
    "target_text",
    "next_same_section",
)

# 盲测输入包严格 6 字段白名单
BLIND_INPUT_WHITELIST = frozenset((*TEXT_FIELDS, "opaque_eval_id"))

# 开发集 12 字段白名单
DEV_INPUT_WHITELIST = frozenset(
    (*TEXT_FIELDS, "package_version", "target_id", "group_id", "source_type", "split", "labels", "label_mask")
)

# 严禁在盲测输入中出现的字段
FORBIDDEN_BLIND_KEYS = frozenset(("labels", "label_mask", "group_id", "stratum", "weight", "source_file"))

DEFAULT_DRIVE_DIR = "/content/drive/MyDrive/政府韧度/stage2"
DEFAULT_FLUSH_INTERVAL = 20

# 长文本安全截断默认 Token 预算（留足指令模板与末尾约束余量，绝不右侧截断整个 Prompt）
DEFAULT_MAX_CONTEXT_TOKENS = {
    "title": 96,
    "section": 64,
    "previous_same_section": 384,
    "target_text": 1024,
    "next_same_section": 384,
}


@dataclass(frozen=True)
class ArmSpec:
    arm_id: str
    model_id: str
    engine_type: str  # "reranker" | "causal_logits"
    enable_thinking: bool
    use_4bit_nf4: bool
    default_revision: str
    description: str


ARM_SPECS: Dict[str, ArmSpec] = {
    "Arm-1": ArmSpec(
        arm_id="Arm-1",
        model_id="BAAI/bge-reranker-v2-m3",
        engine_type="reranker",
        enable_thinking=False,
        use_4bit_nf4=False,
        default_revision="main",
        description="Lightweight multilingual cross-encoder for Gate 1 & baseline 4-dim ranking",
    ),
    "Arm-2": ArmSpec(
        arm_id="Arm-2",
        model_id="Qwen/Qwen3-8B",
        engine_type="causal_logits",
        enable_thinking=False,
        use_4bit_nf4=False,
        default_revision="main",
        description="Qwen3-8B with enable_thinking=False for single-forward Gate 2 logits",
    ),
    "Arm-3": ArmSpec(
        arm_id="Arm-3",
        model_id="Qwen/Qwen2.5-14B-Instruct",
        engine_type="causal_logits",
        enable_thinking=False,
        use_4bit_nf4=True,
        default_revision="main",
        description="Qwen2.5-14B-Instruct 4-bit NF4 quantized for single-forward Gate 2 logits",
    ),
}

ARM_ALIASES: Dict[str, str] = {
    "arm-1": "Arm-1",
    "arm1": "Arm-1",
    "bge": "Arm-1",
    "bge-reranker": "Arm-1",
    "bge-reranker-v2-m3": "Arm-1",
    "arm-2": "Arm-2",
    "arm2": "Arm-2",
    "qwen3": "Arm-2",
    "qwen3-8b": "Arm-2",
    "arm-3": "Arm-3",
    "arm3": "Arm-3",
    "qwen2.5-14b": "Arm-3",
    "qwen2.5-14b-instruct": "Arm-3",
}


def resolve_arm_id(name: str) -> str:
    """Resolve canonical arm_id ('Arm-1', 'Arm-2', 'Arm-3') from user CLI input."""
    if name in ARM_SPECS:
        return name
    key = name.strip().lower()
    if key in ARM_ALIASES:
        return ARM_ALIASES[key]
    raise ValueError(f"Unsupported arm identifier: {name!r}. Expected one of {list(ARM_SPECS)}.")


def verify_stage2_protocol(protocol_path: Optional[Path] = None, expected_hash: str = LOCKED_STAGE2_PROTOCOL_HASH) -> str:
    """Verify stage2 protocol file exists and matches LOCKED_STAGE2_PROTOCOL_HASH."""
    if protocol_path is None:
        protocol_path = Path(__file__).resolve().parents[2] / "stage2" / "protocol_exp1_v2.0.md"
    p = Path(protocol_path)
    if not p.exists():
        raise FileNotFoundError(f"Stage2 protocol file not found: {p}")
    with p.open("rb") as stream:
        actual = file_digest(stream, "sha256").hexdigest()
    if actual != expected_hash:
        raise ValueError(
            f"Stage2 protocol SHA-256 mismatch for {p}: expected {expected_hash}, got {actual}"
        )
    return actual

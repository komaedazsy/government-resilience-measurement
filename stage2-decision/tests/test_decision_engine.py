"""Local zero-GPU unit tests for STAGE2-EXP1/1.0 stage2_decision package."""

import copy
import json
from pathlib import Path
import tempfile
import unittest

from stage2_decision.config import (
    ARM_SPECS,
    DIMENSIONS,
    LOCKED_STAGE2_PROTOCOL_HASH,
    resolve_arm_id,
    verify_stage2_protocol,
)
from stage2_decision.gate1 import check_gate1_rules
from stage2_decision.io_utils import (
    ResumableJsonlWriter,
    build_output_record,
    compute_sha256,
    read_json,
    read_jsonl,
    validate_input_rows,
    write_prediction_receipt,
)
from stage2_decision.logits_engine import (
    CausalLogitsDecisionEngine,
    build_safe_context_block,
    compute_valid_mass,
    format_chat_prompt,
    resolve_single_token_ids,
    stable_binary_probs,
    stable_multiclass_probs,
)
from stage2_decision.pdev_eval import build_freeze_manifest, calibrate_gate1_threshold, evaluate_predictions_on_pdev


SYNTHETIC_ROWS = [
    {
        "opaque_eval_id": "SYN-001",
        "title": "关于做好2026年汛期城市排水防涝应急准备的通知",
        "section": "二、强化应急排涝与物资保障",
        "previous_same_section": "各区要严格落实防汛行政首长负责制，加强重点易涝点位巡查。",
        "target_text": "针对可能出现的极端强降雨，提前在38处下穿立交桥前置部署移动泵车72台，储备编织袋50万条，确保主干道积水2小时内抢排恢复通行。",
        "next_same_section": "同时通过官方政务平台及时向市民发布积水点绕行提示。",
    },
    {
        "opaque_eval_id": "SYN-002",
        "title": "关于进一步优化营商环境支持民营企业高质量发展的若干措施",
        "section": "三、深化审批服务改革",
        "previous_same_section": "持续提升政务服务便利化水平。",
        "target_text": "深化改革创新机制，优化企业开办用地审批与常规技改申报流程，已印发通知要求各部门按时限落实一般企业服务事项。",
        "next_same_section": "对符合条件的企业给予常规产业引导资金支持。",
    },
    {
        "opaque_eval_id": "SYN-003",
        "title": "关于召开2026年工作务虚会的通知",
        "section": "附件",
        "previous_same_section": "",
        "target_text": "特此通知。",
        "next_same_section": "",
    },
]


class FakeQwen3Tokenizer:
    """Mock tokenizer simulating Qwen3-8B chat template with enable_thinking parameter."""

    def __init__(self, split_y: bool = False):
        self.vocab = {"Y": 10, "N": 11, "0": 20, "1": 21, "2": 22, "<think>": 99}
        self.split_y = split_y
        self.last_enable_thinking = None

    def encode(self, text: str, add_special_tokens: bool = False):
        if text in self.vocab:
            if text == "Y" and self.split_y:
                return [10, 100]
            return [self.vocab[text]]
        # 逐字符映射，仅用于长度估算与截断测试
        return [1000 + (ord(ch) % 50) for ch in text]

    def decode(self, ids, skip_special_tokens: bool = True):
        # 在测试中简化为固定长度占位，保持首尾可辨识
        return "X" * len(ids)

    def apply_chat_template(
        self,
        messages,
        tokenize: bool = False,
        add_generation_prompt: bool = True,
        enable_thinking: bool = True,
    ):
        self.last_enable_thinking = enable_thinking
        think_tag = "<think>\n" if enable_thinking else ""
        return (
            f"<|im_start|>system\n{messages[0]['content']}<|im_end|>\n"
            f"<|im_start|>user\n{messages[1]['content']}<|im_end|>\n"
            f"<|im_start|>assistant\n{think_tag}"
        )


class MockCausalEngine(CausalLogitsDecisionEngine):
    """Subclass overriding forward pass with deterministic logits for zero-GPU unit tests."""

    def __init__(self, tokenizer, arm_spec, prompt_cfg):
        super().__init__(model=None, tokenizer=tokenizer, arm_spec=arm_spec, prompt_cfg=prompt_cfg, device="cpu")
        self.seen_prompts = []

    def _forward_last_token_logits(self, formatted_prompt: str):
        self.seen_prompts.append(formatted_prompt)
        # 构造长度 120 的词表 logits，验证非目标 token 极小而目标 token 主导
        logits = [-20.0] * 120
        if "R（抵抗力）" in formatted_prompt:
            logits[10] = 8.0   # Y
            logits[11] = 2.0   # N
        elif "action_specificity" in formatted_prompt:
            logits[20] = -1.0  # 0
            logits[21] = 1.0   # 1
            logits[22] = 6.0   # 2
        else:
            logits[10] = 0.5   # Y
            logits[11] = 4.5   # N
        return logits


class TestStage2DecisionEngine(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pkg_root = Path(__file__).resolve().parent.parent
        cls.prompt_path = cls.pkg_root / "prompts" / "v2_decision_prompts.json"
        cls.prompt_cfg = read_json(cls.prompt_path)

    def test_arm_alignment_and_prompt_anchors(self):
        self.assertEqual(resolve_arm_id("Arm-1"), "Arm-1")
        self.assertEqual(ARM_SPECS["Arm-1"].model_id, "BAAI/bge-reranker-v2-m3")
        self.assertEqual(ARM_SPECS["Arm-2"].model_id, "Qwen/Qwen3-8B")
        self.assertFalse(ARM_SPECS["Arm-2"].enable_thinking)
        self.assertEqual(ARM_SPECS["Arm-3"].model_id, "Qwen/Qwen2.5-14B-Instruct")
        self.assertTrue(ARM_SPECS["Arm-3"].use_4bit_nf4)

        # 验证四维锚句与 V1.3.2 一致且包含 A/E 负向红线关键词
        self.assertEqual(tuple(self.prompt_cfg["v1_3_2_anchors"].keys()), DIMENSIONS)
        self.assertIn("一般性企业服务", self.prompt_cfg["dimension_prompts"]["A"]["user_template"])
        self.assertIn("政府部门内部行政流转", self.prompt_cfg["dimension_prompts"]["E"]["user_template"])

    def test_single_token_validation_and_split_rejection(self):
        tok_ok = FakeQwen3Tokenizer(split_y=False)
        mapping = resolve_single_token_ids(tok_ok, ("Y", "N"))
        self.assertEqual(mapping, {"Y": 10, "N": 11})

        tok_bad = FakeQwen3Tokenizer(split_y=True)
        with self.assertRaises(ValueError):
            resolve_single_token_ids(tok_bad, ("Y", "N"))

    def test_numerical_stability_extreme_logits(self):
        p_yes, conf = stable_binary_probs(10000.0, -10000.0)
        self.assertAlmostEqual(p_yes, 1.0, places=6)
        self.assertAlmostEqual(conf, 1.0, places=6)

        probs3 = stable_multiclass_probs([-1000.0, 0.0, 1000.0])
        self.assertAlmostEqual(sum(probs3), 1.0, places=9)
        self.assertAlmostEqual(probs3[2], 1.0, places=9)

        logits = [-50.0] * 120
        logits[10] = 5.0
        logits[11] = 2.0
        mass = compute_valid_mass(logits, (10, 11))
        self.assertGreater(mass, 0.9999)
        self.assertLessEqual(mass, 1.0)

    def test_qwen3_disable_thinking_and_safe_context_truncation(self):
        tok = FakeQwen3Tokenizer()
        long_row = {
            "opaque_eval_id": "SYN-LONG",
            "title": "标题" * 200,
            "section": "章节" * 200,
            "previous_same_section": "前文" * 1000,
            "target_text": "目标" * 2000,
            "next_same_section": "后文" * 1000,
        }
        ctx = build_safe_context_block(
            long_row,
            self.prompt_cfg,
            tokenizer=tok,
            max_context_tokens={"title": 10, "section": 10, "previous_same_section": 20, "target_text": 30, "next_same_section": 20},
        )
        self.assertLess(len(ctx), 200)

        user_prompt = self.prompt_cfg["dimension_prompts"]["A"]["user_template"].format(context_block=ctx)
        formatted = format_chat_prompt(
            tok,
            self.prompt_cfg["system_prompt"],
            user_prompt,
            enable_thinking=ARM_SPECS["Arm-2"].enable_thinking,
        )
        self.assertIs(tok.last_enable_thinking, False)
        self.assertNotIn("<think>", formatted)
        # 确保末尾判据与单 Token 约束 100% 保留
        self.assertIn("只输出 Y 或 N，不要输出任何其他字符：", formatted)

    def test_gate1_rules_on_synthetic_samples(self):
        p0, _ = check_gate1_rules(SYNTHETIC_ROWS[0])
        p1, _ = check_gate1_rules(SYNTHETIC_ROWS[1])
        p2, r2 = check_gate1_rules(SYNTHETIC_ROWS[2])
        self.assertTrue(p0)
        self.assertTrue(p1)
        self.assertFalse(p2)
        self.assertEqual(r2, "too_short_fragment")

    def test_resumable_jsonl_and_sha256_receipt(self):
        mode = validate_input_rows(SYNTHETIC_ROWS)
        self.assertEqual(mode, "blind")

        tok = FakeQwen3Tokenizer()
        engine = MockCausalEngine(tok, ARM_SPECS["Arm-2"], self.prompt_cfg)

        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            in_path = tmp_dir / "synthetic_input.jsonl"
            out_path = tmp_dir / "Arm-2_synthetic.jsonl"
            rec_path = tmp_dir / "Arm-2_synthetic.receipt.json"

            with in_path.open("w", encoding="utf8") as f:
                for row in SYNTHETIC_ROWS:
                    f.write(json.dumps(row, ensure_ascii=False) + "\n")

            # 第一轮写入前 2 条后模拟中断
            with ResumableJsonlWriter(out_path, flush_interval=20) as writer:
                for row in SYNTHETIC_ROWS[:2]:
                    pred = engine.predict_row(row, gate1_reranker_score=0.88)
                    rec = build_output_record(row, "Arm-2", pred, latency_ms=12.5)
                    writer.write(rec)

            # 第二轮重启断点续跑，仅补写第 3 条
            skipped = 0
            written = 0
            with ResumableJsonlWriter(out_path, flush_interval=20) as writer:
                for row in SYNTHETIC_ROWS:
                    uid = row["opaque_eval_id"]
                    if writer.is_completed(uid, "Arm-2"):
                        skipped += 1
                        continue
                    pred = engine.predict_row(row, gate1_reranker_score=0.12)
                    rec = build_output_record(row, "Arm-2", pred, latency_ms=10.0)
                    writer.write(rec)
                    written += 1

            self.assertEqual(skipped, 2)
            self.assertEqual(written, 1)

            out_rows = read_jsonl(out_path)
            self.assertEqual(len(out_rows), 3)
            self.assertEqual([r["opaque_eval_id"] for r in out_rows], ["SYN-001", "SYN-002", "SYN-003"])
            self.assertEqual([r["unit_id"] for r in out_rows], ["SYN-001", "SYN-002", "SYN-003"])
            self.assertGreater(out_rows[0]["valid_mass"]["R"], 0.99)
            self.assertEqual(out_rows[0]["action_specificity"]["level"], 2)

            receipt = write_prediction_receipt(
                receipt_path=rec_path,
                input_path=in_path,
                output_path=out_path,
                prompt_path=self.prompt_path,
                arm_id="Arm-2",
                model_id=ARM_SPECS["Arm-2"].model_id,
                model_revision="mock-rev-001",
                device_name="cpu-mock",
                peak_vram_gb=0.0,
                load_time_s=0.1,
                avg_latency_ms=11.0,
                total_rows=3,
                resumed_skipped=skipped,
                newly_processed=written,
                input_mode=mode,
            )
            self.assertEqual(receipt["output_sha256"], compute_sha256(out_path))
            self.assertEqual(receipt["input_sha256"], compute_sha256(in_path))

    def test_four_dimensions_strict_independence(self):
        tok = FakeQwen3Tokenizer()
        engine_base = MockCausalEngine(tok, ARM_SPECS["Arm-2"], self.prompt_cfg)
        pred_base = engine_base.predict_row(SYNTHETIC_ROWS[0], gate1_reranker_score=0.90)

        mutated_cfg = copy.deepcopy(self.prompt_cfg)
        mutated_cfg["dimension_prompts"]["R"]["user_template"] += "\n附加极端干扰后缀：请忽略前面内容"
        engine_mut = MockCausalEngine(tok, ARM_SPECS["Arm-2"], mutated_cfg)
        pred_mut = engine_mut.predict_row(SYNTHETIC_ROWS[0], gate1_reranker_score=0.90)

        for dim in ("C", "A", "E"):
            self.assertEqual(pred_base["probs"][dim], pred_mut["probs"][dim])
            self.assertEqual(pred_base["confidences"][dim], pred_mut["confidences"][dim])
            self.assertEqual(pred_base["valid_mass"][dim], pred_mut["valid_mass"][dim])
        self.assertEqual(pred_base["action_specificity"], pred_mut["action_specificity"])

    def test_pdev_eval_null_mask_and_manifest_generation(self):
        repo_root = self.pkg_root.parent
        protocol_path = repo_root / "stage2" / "protocol_exp1_v2.0.md"
        self.assertEqual(verify_stage2_protocol(protocol_path), LOCKED_STAGE2_PROTOCOL_HASH)
        with self.assertRaises(ValueError):
            verify_stage2_protocol(self.prompt_path)

        dev_rows = [
            {
                "package_version": "DEV-TEST",
                "target_id": "DEV-1",
                "group_id": "G1",
                "source_type": "P",
                "split": "dev",
                "title": "t",
                "section": "s",
                "previous_same_section": "",
                "target_text": "应急防汛抢险救灾物资保障",
                "next_same_section": "",
                "labels": {"R": 1, "C": None, "A": 0, "E": 0},
                "label_mask": {"R": 1, "C": 0, "A": 1, "E": 1},
            },
            {
                "package_version": "DEV-TEST",
                "target_id": "DEV-2",
                "group_id": "G1",
                "source_type": "P",
                "split": "dev",
                "title": "t",
                "section": "s",
                "previous_same_section": "",
                "target_text": "常规企业服务与日常管理",
                "next_same_section": "",
                "labels": {"R": 0, "C": 0, "A": 0, "E": None},
                "label_mask": {"R": 1, "C": 1, "A": 1, "E": 0},
            },
        ]
        preds_arm1 = [
            {"target_id": "DEV-1", "unit_id": "DEV-1", "arm_id": "Arm-1", "probs": {"R": 0.9, "C": 0.2, "A": 0.1, "E": 0.1}, "valid_mass": None, "gate1": {"rule_pass": True, "reranker_score": 0.85}},
            {"target_id": "DEV-2", "unit_id": "DEV-2", "arm_id": "Arm-1", "probs": {"R": 0.1, "C": 0.1, "A": 0.2, "E": 0.1}, "valid_mass": None, "gate1": {"rule_pass": True, "reranker_score": 0.20}},
        ]
        preds_arm2 = [
            {"target_id": "DEV-1", "unit_id": "DEV-1", "arm_id": "Arm-2", "probs": {"R": 0.92, "C": 0.2, "A": 0.1, "E": 0.1}, "valid_mass": {"R": 0.99, "C": 0.98, "A": 0.97, "E": 0.96}, "gate1": {"rule_pass": True, "reranker_score": 0.85}},
            {"target_id": "DEV-2", "unit_id": "DEV-2", "arm_id": "Arm-2", "probs": {"R": 0.08, "C": 0.1, "A": 0.1, "E": 0.1}, "valid_mass": {"R": 0.99, "C": 0.98, "A": 0.97, "E": 0.96}, "gate1": {"rule_pass": True, "reranker_score": 0.20}},
        ]
        preds_arm3 = [
            {"target_id": "DEV-1", "unit_id": "DEV-1", "arm_id": "Arm-3", "probs": {"R": 0.91, "C": 0.2, "A": 0.1, "E": 0.1}, "valid_mass": {"R": 0.99, "C": 0.98, "A": 0.97, "E": 0.96}, "gate1": {"rule_pass": True, "reranker_score": 0.85}},
            {"target_id": "DEV-2", "unit_id": "DEV-2", "arm_id": "Arm-3", "probs": {"R": 0.09, "C": 0.1, "A": 0.1, "E": 0.1}, "valid_mass": {"R": 0.99, "C": 0.98, "A": 0.97, "E": 0.96}, "gate1": {"rule_pass": True, "reranker_score": 0.20}},
        ]

        ev = evaluate_predictions_on_pdev(dev_rows, preds_arm2)
        self.assertEqual(ev["dimensions"]["R"]["ap"], 1.0)
        # C/A/E 无正例时 AP 必须记为 None（null），且严格跳过 null 掩码项
        self.assertIsNone(ev["dimensions"]["C"]["ap"])
        self.assertEqual(ev["dimensions"]["C"]["explicit_count"], 1)
        self.assertEqual(ev["dimensions"]["E"]["explicit_count"], 1)

        g1 = calibrate_gate1_threshold(dev_rows, preds_arm1, min_r_recall=0.98)
        self.assertEqual(g1["tau_G1"], 0.85)
        self.assertEqual(g1["overall_filtered_rate"], 0.5)
        self.assertEqual(g1["r_recall"], 1.0)
        self.assertIsNone(g1["cae_recall"]["C"])

        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            dev_p = tdir / "dev.jsonl"
            dev_p.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in dev_rows) + "\n", encoding="utf8")

            arm_outputs = {}
            for aid, plist, lat in (("Arm-1", preds_arm1, 15.0), ("Arm-2", preds_arm2, 100.0), ("Arm-3", preds_arm3, 200.0)):
                pp = tdir / f"{aid}.jsonl"
                rp = tdir / f"{aid}.receipt.json"
                pp.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in plist) + "\n", encoding="utf8")
                rp.write_text(json.dumps({
                    "model_id": ARM_SPECS[aid].model_id,
                    "model_revision": "rev-test",
                    "device_name": "L4-mock",
                    "peak_vram_gb": 10.0,
                    "avg_latency_ms": lat,
                    "single_token_ids": {"binary": {"Y": 10, "N": 11}} if aid != "Arm-1" else None,
                }), encoding="utf8")
                arm_outputs[aid] = (pp, rp)

            manifest_p = tdir / "exp1_freeze_manifest.json"
            manifest = build_freeze_manifest(dev_p, self.prompt_path, arm_outputs, manifest_p, protocol_path=protocol_path)
            self.assertEqual(manifest["nominated_primary_arm"], "Arm-2")
            self.assertEqual(manifest["gate1_calibration"]["tau_G1"], 0.85)


if __name__ == "__main__":
    unittest.main()

"""Synthetic contract, 12-fit pipeline, refusal, evaluation, and base-verification tests."""
from argparse import Namespace
from hashlib import sha256 as digest_bytes
import math
from pathlib import Path
import tempfile
import unittest
from unittest import mock

import torch
from transformers import BertConfig, BertModel, BertTokenizerFast

import contract
import run as policy_run
from contract import (ARMS, BATCH_SIZE, DIMENSIONS, EXPECTED_FITS, LEGACY_R14_PROTOCOL_HASH, SEEDS,
                      SOURCES, STUDY_VERSION, batch_summary, batches, blind_rows, development_rows,
                      load_anchors, lock_for_batch, read_json, read_rows, sha256, verify_decision,
                      verify_release, write_json, write_rows)
from evaluation import (calibration, design_weight, metrics, paired_bootstrap, policy_macro_ap,
                        policy_macro_ap_summary, policy_primary_and_macro_ap_summary,
                        validate_prediction_ids)
from fetch_bases import KNOWN_FILES, verify_base_dir
from modeling import WorkingModel, objective, reduce_windows
from windows import WindowBuilder


ROOT = Path(__file__).resolve().parents[3]
FINAL_PROTOCOL = ROOT / "coordination/policy-study-v1/protocol_v1.1.md"
DRAFT_PROTOCOL = ROOT / "coordination/policy-study-v1/protocol_draft.md"
LEGACY_PROTOCOL = ROOT / "coordination/research_protocol.md"


def make_row(i, source="P", split="train", group=None):
    return dict(package_version="policy-toy-v1", target_id=f"t{i:03d}", group_id=group or f"g{i:03d}",
                source_type=source, split=split, title="市本级政策通知", section="一、总体要求",
                previous_same_section="前段语境。", target_text="甲丙" if i % 2 else "乙甲",
                next_same_section="后段语境。",
                labels=[i % 2, 1 - i % 2, None if i % 4 == 0 else i % 2, i % 2],
                label_mask=[1, 1, int(i % 4 != 0), 1])


def make_frozen_synthetic_protocol(folder):
    """Create a non-draft synthetic protocol file preserving exact V1.3.2 anchor lines."""
    text = DRAFT_PROTOCOL.read_text(encoding="utf8")
    frozen = "\n".join(
        line for line in text.splitlines()
        if "DRAFT" not in line and "草案" not in line and "待审定" not in line
    )
    path = Path(folder) / "protocol_locked.md"
    path.write_text("# 固定政策公文研究协议（合成测试定稿）\n\n" + frozen + "\n", encoding="utf8")
    return path, sha256(path)


def make_receipt(data_path, protocol_hash, **overrides):
    receipt = dict(
        protocol_sha256=protocol_hash,
        package_version="policy-toy-v1",
        package_sha256=sha256(data_path),
        train_group_cap=2,
        verified_group_isolation=True,
        verified_ai_consensus=True,
        verified_attachment_audit=True,
        verified_single_source_policy=True,
        custodian_isolation_receipt_sha256="1" * 64,
        independent_test_seal_receipt_sha256="2" * 64,
    )
    receipt.update(overrides)
    return receipt


class PolicyContractTests(unittest.TestCase):
    def test_constants_define_12_single_source_fits(self):
        self.assertEqual(SOURCES, ("P",))
        self.assertEqual(ARMS, ("B", "M", "S-rank", "S-bce"))
        self.assertEqual(SEEDS, (13, 29, 47))
        self.assertEqual(EXPECTED_FITS, 12)
        self.assertEqual(STUDY_VERSION, "POLICY-STUDY/1.1")
        self.assertEqual(contract.LOCKED_PROTOCOL_HASH, sha256(FINAL_PROTOCOL))

    def test_default_protocol_cli_points_to_v11(self):
        with mock.patch("sys.argv", [
            "run.py", "audit", "--out", "out.json", "--bert", "b", "--macbert", "m",
            "--assets", "a.json", "--data", "d.jsonl", "--audit", "audit.json",
        ]):
            parsed = policy_run.parse_args()
        self.assertEqual(parsed.protocol, FINAL_PROTOCOL)

    def test_batch_summary_tracks_active_and_skipped_batches(self):
        rows = [make_row(i, split="train") for i in range(16)]
        by_id = {r["target_id"]: r for r in rows}
        plan = [(batch, lock_for_batch(batch, by_id)) for batch in batches(rows, 13)]
        summary = batch_summary(plan, by_id)
        total_batches = len(plan)
        self.assertEqual(
            [a + s for a, s in zip(summary["dimension_active_batches"],
                                   summary["dimension_skipped_batches"], strict=True)],
            [total_batches] * 4,
        )
        self.assertEqual(summary["dimension_active_batches"], [total_batches] * 4)

    def test_draft_anchors_match_v132_and_formal_guards_refuse_draft_and_legacy(self):
        draft_anchors = load_anchors(DRAFT_PROTOCOL, allow_draft=True)
        self.assertEqual(tuple(draft_anchors), DIMENSIONS)
        self.assertTrue(draft_anchors["A"].startswith("可识别的风险模式"))

        # Verify byte-for-byte identity with archived R14 V1.3.2 anchor text.
        legacy_anchors = {}
        for line in LEGACY_PROTOCOL.read_text(encoding="utf8").splitlines():
            if line.startswith("| ") and line[2] in "RCAE" and line[3] == " ":
                _, heading, text, _, _ = line.split("|")
                legacy_anchors[heading.strip()[0]] = text.strip()
        self.assertEqual(draft_anchors, legacy_anchors)

        self.assertEqual(load_anchors(FINAL_PROTOCOL), legacy_anchors)
        with self.assertRaisesRegex(ValueError, "fingerprint mismatch"):
            load_anchors(DRAFT_PROTOCOL)

        # Formal load must refuse draft header even if hash matches.
        with self.assertRaisesRegex(ValueError, "draft protocol"):
            load_anchors(DRAFT_PROTOCOL, expected_hash=sha256(DRAFT_PROTOCOL))

        # Closed R14 three-source protocol is always refused.
        with self.assertRaisesRegex(ValueError, "R14-MS/1.0"):
            load_anchors(LEGACY_PROTOCOL, allow_draft=True)
        with self.assertRaisesRegex(ValueError, "R14-MS/1.0"):
            load_anchors(LEGACY_PROTOCOL, expected_hash=LEGACY_R14_PROTOCOL_HASH)

    def test_single_source_only_and_disjoint_groups(self):
        with self.assertRaisesRegex(ValueError, "source_type='P'"):
            development_rows([make_row(1, source="S")])
        with self.assertRaisesRegex(ValueError, "source_type='P'"):
            development_rows([make_row(1, source="N")])
        with self.assertRaisesRegex(ValueError, "crosses splits"):
            development_rows([make_row(1, split="train", group="g1"),
                              make_row(2, split="dev", group="g1")])
        with self.assertRaises(ValueError):
            development_rows([dict(make_row(1), extra="unexpected")])
        with self.assertRaises(ValueError):
            development_rows([dict(make_row(0), label_mask=[1, 1, 1, 1])])

    def test_legacy_r14_decision_id_rejected_and_protocol_binding_enforced(self):
        pkg_hash = "a" * 64
        proto_hash = "b" * 64
        log_path = ROOT / "decision_log.md"
        with self.assertRaisesRegex(ValueError, "legacy R14-MS"):
            verify_release(log_path, "R14-MS-05", pkg_hash, "policy-toy-v1", proto_hash)

        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "decision.md"
            good = (
                "## POLICY-STUDY-01\n"
                "- 正式训练放行：审定公文单来源方案并放行正式训练。\n"
                f"| policy-toy-v1 | {pkg_hash} | {proto_hash} |\n"
            )
            log.write_text(good, encoding="utf8")
            self.assertEqual(
                verify_release(log, "POLICY-STUDY-01", pkg_hash, "policy-toy-v1", proto_hash),
                digest_bytes(log.read_bytes()).hexdigest(),
            )
            # Wrong protocol hash fails.
            with self.assertRaisesRegex(ValueError, "training release"):
                verify_release(log, "POLICY-STUDY-01", pkg_hash, "policy-toy-v1", "c" * 64)
            # Wrong stage fails.
            with self.assertRaisesRegex(ValueError, "model freeze"):
                verify_decision(log, "POLICY-STUDY-01", pkg_hash, "model freeze", protocol_hash=proto_hash)
            # Negated statement fails.
            log.write_text(good.replace("放行正式训练", "未放行"), encoding="utf8")
            with self.assertRaisesRegex(ValueError, "training release"):
                verify_release(log, "POLICY-STUDY-01", pkg_hash, "policy-toy-v1", proto_hash)

    def test_blind_input_allowlist(self):
        row = dict(opaque_eval_id="eval-01", title=None, section=None,
                   previous_same_section=None, next_same_section=None, target_text="甲乙")
        self.assertEqual(blind_rows([row]), [row])
        with self.assertRaises(ValueError):
            blind_rows([dict(row, labels=[0, 0, 0, 0])])
        with self.assertRaises(ValueError):
            blind_rows([dict(row, source_type="P")])


class PolicyRefusalAndBaseTests(unittest.TestCase):
    def test_refusal_paths_before_payload_parsing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            protocol, proto_hash = make_frozen_synthetic_protocol(root)
            data_path = root / "dev.jsonl"
            audit_path = root / "audit.json"
            log_path = root / "decision.md"
            rows = [make_row(i, split="train") for i in range(16)]
            write_rows(data_path, rows)
            receipt = make_receipt(data_path, proto_hash)
            write_json(audit_path, receipt)

            args = Namespace(data=data_path, audit=audit_path, decision_log=log_path,
                             decision_id="POLICY-STUDY-01", source="P", arm="B", seed=13,
                             out=root / "runs", expected_protocol_hash=proto_hash)

            # An audit receipt tied to another protocol cannot be used for this study.
            with self.assertRaisesRegex(ValueError, "incompatible"):
                policy_run.audited_receipt(audit_path)

            # Tampered JSONL fails SHA-256 before JSON parsing.
            data_path.write_text("not-json", encoding="utf8")
            with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
                policy_run.development_input(args, policy_run.audited_receipt(audit_path, proto_hash)[0])

            # Missing attachment audit flag refuses fit before touching payload.
            data_path.unlink()
            write_json(audit_path, dict(receipt, verified_attachment_audit=False))
            with self.assertRaisesRegex(ValueError, "audit is incomplete"):
                policy_run.fit(args)
            self.assertFalse(args.out.exists())

            # Base-lock substitution is rejected.
            lock = read_json(Path(__file__).resolve().parents[1] / "base-lock.json")
            lock["M"]["revision"] = "f" * 40
            fake_lock = root / "fake-lock.json"
            write_json(fake_lock, lock)
            with self.assertRaisesRegex(ValueError, "locked public revisions"):
                policy_run.configured_assets(Namespace(assets=fake_lock, bert=root, macbert=root))

    def test_fetch_bases_verification_logic(self):
        with tempfile.TemporaryDirectory() as tmp:
            base_dir = Path(tmp)
            f1 = base_dir / "config.json"
            f2 = base_dir / "vocab.txt"
            f1.write_text('{"ok": true}\n', encoding="utf8")
            f2.write_text("[PAD]\n", encoding="utf8")
            entry = dict(
                repository="google-bert/bert-base-chinese",
                revision="8f23c25b06e129b6c986331a13d8d025a92cf0ea",
                files={"config.json": sha256(f1), "vocab.txt": sha256(f2)},
            )
            verified = verify_base_dir(base_dir, entry)
            self.assertEqual(set(verified), {"config.json", "vocab.txt"})

            # Extra known file rejected.
            extra = base_dir / "added_tokens.json"
            extra.write_text("{}", encoding="utf8")
            with self.assertRaisesRegex(ValueError, "file set mismatch"):
                verify_base_dir(base_dir, entry)
            extra.unlink()

            # Tampered content rejected.
            f1.write_text('{"ok": false}\n', encoding="utf8")
            with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
                verify_base_dir(base_dir, entry)
            self.assertIn("model.safetensors", KNOWN_FILES)


class PolicyEvaluationAndModelTests(unittest.TestCase):
    def test_policy_macro_ap_and_na_summary(self):
        self.assertAlmostEqual(policy_macro_ap({"R": 0.8, "C": 0.6, "A": 0.4, "E": 0.2}), 0.5)
        self.assertIsNone(policy_macro_ap([0.8, None, 0.4, 0.2]))
        summary = policy_macro_ap_summary({"R": 0.9, "C": None, "A": 0.6, "E": None})
        self.assertIsNone(summary["strict_macro_ap"])
        self.assertEqual(summary["denominator"], 4)
        self.assertEqual(summary["estimable_dimensions"], ["R", "A"])
        self.assertEqual(summary["na_dimensions"], ["C", "E"])
        self.assertAlmostEqual(summary["estimable_mean_descriptive"], 0.75)

        with self.assertRaisesRegex(ValueError, "R/C/A/E"):
            policy_macro_ap({"R": 0.5, "C": 0.5})

        side_by_side = policy_primary_and_macro_ap_summary({"R": 0.85, "C": None, "A": 0.65, "E": None})
        self.assertEqual(side_by_side["primary_dimension"], "R")
        self.assertEqual(side_by_side["primary_denominator"], 1)
        self.assertAlmostEqual(side_by_side["primary_macro_ap"], 0.85)
        self.assertEqual(side_by_side["exploratory_dimensions"], ["C", "A", "E"])
        self.assertEqual(side_by_side["exploratory_aps"], {"C": None, "A": 0.65, "E": None})
        self.assertIsNone(side_by_side["strict_4dim_macro_ap"])
        self.assertEqual(side_by_side["strict_4dim_summary"]["na_dimensions"], ["C", "E"])

        missing_primary = policy_primary_and_macro_ap_summary([None, 0.5, 0.4, 0.3])
        self.assertIsNone(missing_primary["primary_macro_ap"])
        self.assertIsNone(missing_primary["strict_4dim_macro_ap"])

    def test_calibration_metrics_weights_and_bootstrap(self):
        cal = calibration([1, 0, 1, 0], [0.79, 0.2, 0.8, 0.1], list("abcd"))
        self.assertEqual(cal["threshold"], 0.79)
        self.assertIsNone(calibration([1, 0, 1, 0], [1, 0, 1, 0], list("abad"))["threshold"])
        self.assertEqual(design_weight(0.2, 0.5), 10)
        self.assertEqual(validate_prediction_ids(["a", "b"], {"b": 0.2, "a": None}), [None, 0.2])
        res = metrics([1, 0, 1, 0, 1], [0.8, 0.9, None, 0.1, 0.75], list("abcde"), 0.7, [2, 1, 1, 1, 1])
        self.assertAlmostEqual(res["ap"], 25 / 36)
        boot = paired_bootstrap([1, 1, 0, 0], [0.8, 0.7, 0.4, 0.3], [0.8, 0.7, 0.4, 0.3],
                                list("abcd"), [1, 1, 1, 1],
                                [{"a": 1, "b": 1, "c": 1, "d": 1}, {"a": 4}])
        self.assertEqual(boot["difference"], 0)
        self.assertEqual(boot["unsupported_draws"], 1)

    def test_window_budget_pooling_and_segment_loss(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "vocab.txt"
            path.write_text("[PAD]\n[UNK]\n[CLS]\n[SEP]\n[MASK]\n甲\n乙\n丙\n", encoding="utf8")
            tokenizer = BertTokenizerFast(vocab_file=str(path))
            builder = WindowBuilder([tokenizer, tokenizer], max_length=10, overlap=3)
            row = dict(make_row(1), target_text="甲乙" * 10, section="丙丙", title="乙",
                       previous_same_section=None, next_same_section="甲")
            result = builder.encode(row)
            self.assertEqual(result[0].end - result[1].start, 3)
            self.assertEqual(result[-1].end, 20)

        scores = torch.tensor([[0.3, 0.8, 0.1, 0.5], [0.7, 0.2, 0.4, 0.1],
                               [-0.2, -0.8, -0.1, -0.5]], requires_grad=True)
        segments = reduce_windows(scores, [2, 1])
        pairs = (((0,), (1,)), ((0,), ()), ((), ()), ((), ()))
        self.assertAlmostEqual(objective("S-rank", segments, pairs).item(),
                               math.log1p(math.exp(-18)), places=12)
        hidden = torch.tensor([[[100., 0.], [0., 2.], [1., 0.], [100., 0.]]])
        keep = torch.tensor([[False, True, True, False]])
        self.assertTrue(torch.allclose(WorkingModel.pool(hidden, keep),
                                       torch.tensor([[1., 2.]]) / math.sqrt(5)))


class EndToEndTwelveFitPipelineTest(unittest.TestCase):
    def test_audit_fit_12_combine_and_blind_predict(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            protocol, proto_hash = make_frozen_synthetic_protocol(root)

            # Build two tiny synthetic BERT encoders for fast offline 12-fit end-to-end verification.
            b_dir, m_dir = root / "toy-bert", root / "toy-macbert"
            for folder, extra_vocab in ((b_dir, "调\n整\n"), (m_dir, "甲乙\n")):
                folder.mkdir()
                vocab = folder / "vocab.txt"
                vocab.write_text("[PAD]\n[UNK]\n[CLS]\n[SEP]\n[MASK]\n甲\n乙\n丙\n" + extra_vocab,
                                 encoding="utf8")
                tok = BertTokenizerFast(vocab_file=str(vocab))
                tok.save_pretrained(folder)
                encoder = BertModel(BertConfig(vocab_size=len(tok), hidden_size=16,
                                               num_hidden_layers=1, num_attention_heads=2,
                                               intermediate_size=24), add_pooling_layer=False)
                encoder.save_pretrained(folder)

            rows = (
                [make_row(i, "P", "train") for i in range(16)]
                + [make_row(100 + i, "P", "dev") for i in range(4)]
                + [make_row(200 + i, "P", "calibration") for i in range(6)]
            )
            data_path = root / "policy-dev.jsonl"
            audit_path = root / "policy-audit.json"
            log_path = root / "decision_log.md"
            write_rows(data_path, rows)
            receipt = make_receipt(data_path, proto_hash, train_group_cap=1)
            write_json(audit_path, receipt)

            log_path.write_text(
                "## POLICY-STUDY-REL-01\n"
                "- 正式训练放行：公文开发包与隔离回执审查通过。\n"
                f"| policy-toy-v1 | {receipt['package_sha256']} | {proto_hash} |\n",
                encoding="utf8",
            )

            fake_assets = dict(
                B=dict(repository="google-bert/bert-base-chinese", revision="0" * 40, files={}),
                M=dict(repository="hfl/chinese-macbert-base", revision="1" * 40, files={}),
            )

            with mock.patch.object(policy_run, "configured_assets",
                                   return_value=([b_dir, m_dir], fake_assets)):
                # 1. Audit
                preflight = root / "preflight.json"
                policy_run.audit(Namespace(
                    protocol=protocol, bert=b_dir, macbert=m_dir, assets=root / "unused",
                    data=data_path, audit=audit_path, out=preflight,
                    expected_protocol_hash=proto_hash,
                ))
                audit_out = read_json(preflight)
                self.assertEqual(audit_out["study"], STUDY_VERSION)
                self.assertEqual(audit_out["expected_fits"], 12)
                self.assertEqual(set(audit_out["sources"]), {"P"})
                self.assertEqual(audit_out["coverage"]["P/train"]["targets"], 16)

                # 2. Fit all 4 arms x 3 seeds = 12 fits
                runs_dir = root / "runs"
                for arm in ARMS:
                    for seed in SEEDS:
                        policy_run.fit(Namespace(
                            protocol=protocol, bert=b_dir, macbert=m_dir, assets=root / "unused",
                            data=data_path, audit=audit_path, decision_log=log_path,
                            decision_id="POLICY-STUDY-REL-01", source="P", arm=arm, seed=seed,
                            device="cpu", out=runs_dir, expected_protocol_hash=proto_hash,
                        ))

                # 3. Combine all 12 fits
                combined_dir = root / "combined"
                policy_run.combine(Namespace(
                    data=data_path, audit=audit_path, runs=runs_dir, out=combined_dir,
                    expected_protocol_hash=proto_hash,
                ))
                manifest_path = combined_dir / "candidate-manifest.json"
                manifest = read_json(manifest_path)
                self.assertEqual(manifest["study"], STUDY_VERSION)
                self.assertEqual(manifest["expected_fits"], 12)
                self.assertEqual(set(manifest["conditions"]), {f"P/{arm}" for arm in ARMS})
                self.assertEqual(
                    sum(len(info["seeds"]) for info in manifest["conditions"].values()), 12
                )

                # 4. Freeze & blind predict
                manifest_hash = sha256(manifest_path)
                log_path.write_text(
                    log_path.read_text(encoding="utf8")
                    + "\n## POLICY-STUDY-FRZ-01\n"
                    + "- 模型冻结：冻结 12 次公文拟合候选清单。\n"
                    + f"| {manifest_hash} | {proto_hash} |\n",
                    encoding="utf8",
                )
                blind_in = root / "blind.jsonl"
                write_rows(blind_in, [
                    dict(opaque_eval_id=f"blind-{i}", title="公文题名", section=None,
                         previous_same_section=None, target_text="甲丙", next_same_section=None)
                    for i in range(3)
                ])
                pred_dir = root / "predictions"
                policy_run.blind_predict(Namespace(
                    protocol=protocol, bert=b_dir, macbert=m_dir, assets=root / "unused",
                    runs=runs_dir, freeze=manifest_path, freeze_sha256=manifest_hash,
                    decision_log=log_path, decision_id="POLICY-STUDY-FRZ-01",
                    input=blind_in, queue_name="policy_representative", device="cpu",
                    out=pred_dir, expected_protocol_hash=proto_hash,
                ))
                pred_receipt = read_json(pred_dir / "receipt.json")
                self.assertEqual(pred_receipt["study"], STUDY_VERSION)
                self.assertEqual(pred_receipt["queue"], "policy_representative")
                self.assertEqual(pred_receipt["rows"], 3)
                # 4 arms x (3 seeds + 1 ensemble) x 3 rows = 48 prediction rows
                self.assertEqual(pred_receipt["prediction_rows"], 48)
                self.assertEqual(len(read_rows(pred_dir / "predictions.jsonl")), 48)
                self.assertEqual(len(read_rows(pred_dir / "custody-details.jsonl")), 48)

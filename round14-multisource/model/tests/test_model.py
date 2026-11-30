import math
from hashlib import sha256
import tempfile
import unittest
from pathlib import Path

import torch
from transformers import BertTokenizerFast

from contract import batches, development_rows, load_anchors, lock_for_batch, verify_decision, verify_release
from modeling import objective, reduce_windows, WorkingModel
from windows import WindowBuilder
from evaluation import calibration, metrics, paired_bootstrap, validate_prediction_ids, design_weight, macro_ap


def make_row(i, source="P", split="train", group=None):
    return dict(package_version="toy", target_id=str(i), group_id=group or f"g{i}",
                source_type=source, split=split, title=None, section=None,
                previous_same_section=None, target_text="甲乙", next_same_section=None,
                labels=[i % 2, 0, None, 1], label_mask=[1, 1, 0, 1])


class ContractTests(unittest.TestCase):
    def test_disjoint_groups_and_whitelist(self):
        a, b = make_row(1), make_row(2, "S", "dev", "g1")
        with self.assertRaisesRegex(ValueError, "crosses splits"):
            development_rows([a, b])
        with self.assertRaises(ValueError):
            development_rows([dict(a, website="synthetic")])
        with self.assertRaises(ValueError):
            development_rows([dict(a, label_mask=[1, 1, 1, 1])])

    def test_anchors(self):
        protocol = Path(__file__).resolve().parents[3] / "coordination/research_protocol.md"
        anchors = load_anchors(protocol)
        self.assertEqual(tuple(anchors), tuple("RCAE"))
        self.assertTrue(anchors["A"].startswith("可识别的风险模式"))

    def test_locked_order_and_valid_pairs(self):
        rows = development_rows([make_row(i) for i in range(32)])
        plan = batches(rows, 13)
        self.assertEqual(len(plan), 6)
        self.assertEqual(plan, batches(list(reversed(rows)), 13))
        first = plan[0]
        self.assertEqual(len(first.ids), 16)
        masked = lock_for_batch(first, {r["target_id"]: r for r in rows})
        self.assertEqual(sum(map(len, masked[0])), 16)
        self.assertEqual(masked[0][0], tuple(i for i, row_id in enumerate(first.ids) if int(row_id) % 2))
        self.assertTrue(all(not pos or not neg for pos, neg in masked[1:]))

    def test_no_training_from_current_log(self):
        log = Path(__file__).resolve().parents[3] / "decision_log.md"
        with self.assertRaisesRegex(ValueError, "training release"):
            verify_release(log, "R14-MS-05", "a" * 64, "fixture-v1")


    def test_decision_checks_artifact_binding_and_stage(self):
        digest = "a" * 64
        approve = "## R14-MS-TEST\n- 训练放行：数据与实现就绪，批准正式训练。\n" + f"| fixture-v1 | {digest} |\n"
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "decision.md"
            log.write_text(approve, encoding="utf8")
            self.assertEqual(verify_release(log, "R14-MS-TEST", digest, "fixture-v1"), sha256(log.read_bytes()).hexdigest())
            with self.assertRaisesRegex(ValueError, "model freeze"):
                verify_decision(log, "R14-MS-TEST", digest, "model freeze")
            with self.assertRaisesRegex(ValueError, "training release"):
                verify_release(log, "R14-MS-TEST", "b" * 64, "fixture-v1")
            with self.assertRaisesRegex(ValueError, "training release"):
                verify_release(log, "R14-MS-TEST", digest, "fixture-v2")
            log.write_text(approve.replace("数据与实现就绪，批准正式训练", "待数据审计，未放行"),
                           encoding="utf8")
            with self.assertRaisesRegex(ValueError, "training release"):
                verify_release(log, "R14-MS-TEST", digest, "fixture-v1")


class ModelTests(unittest.TestCase):
    def test_window_budget_and_shared_reconstruction(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "vocab.txt"
            path.write_text("[PAD]\n[UNK]\n[CLS]\n[SEP]\n[MASK]\n甲\n乙\n丙\n", encoding="utf8")
            tokenizer = BertTokenizerFast(vocab_file=str(path))
            builder = WindowBuilder([tokenizer, tokenizer], max_length=10, overlap=3)
            row = dict(make_row(1), target_text="甲乙" * 10, section="丙丙", title="乙", next_same_section="甲")
            result = builder.encode(row)
            self.assertEqual(result[0].start, 0)
            self.assertEqual(result[-1].end, 20)
            self.assertEqual(result[0].end - result[1].start, 3)
            self.assertTrue(all(len(ids) <= 10 for window in result for ids in window.ids))
            self.assertTrue(all(w.ids[0] == w.ids[1] for w in result))
            one = builder.encode(dict(row, target_text="甲乙"))[0]
            self.assertEqual(one.context_lengths, (2, 1, 0, 0))

    def test_segment_max_and_matched_loss(self):
        scores = torch.tensor([[0.3, 0.8, 0.1, 0.5], [0.7, 0.2, 0.4, 0.1],
                               [-0.2, -0.8, -0.1, -0.5]], requires_grad=True)
        segments = reduce_windows(scores, [2, 1])
        self.assertTrue(torch.allclose(segments[0], torch.tensor([0.7, 0.8, 0.4, 0.5])))
        pairs = (((0,), (1,)), ((0,), ()), ((), ()), ((), ()))
        loss = objective("S-rank", segments, pairs)
        self.assertAlmostEqual(loss.item(), math.log1p(math.exp(-18)), places=12)
        for arm in ("B", "M", "S-bce"):
            self.assertTrue(torch.isfinite(objective(arm, segments, pairs)))
        objective("S-bce", segments, pairs).backward()
        self.assertEqual(torch.count_nonzero(scores.grad[:, 1:]), 0)

    def test_pooling_excludes_special_tokens(self):
        hidden = torch.tensor([[[100., 0.], [0., 2.], [1., 0.], [100., 0.]]])
        keep = torch.tensor([[False, True, True, False]])
        self.assertTrue(torch.allclose(WorkingModel.pool(hidden, keep),
                                       torch.tensor([[1., 2.]]) / math.sqrt(5)))


class EvaluationTests(unittest.TestCase):
    def test_threshold_tie_and_group_support(self):
        result = calibration([1, 0, 1, 0], [0.79, 0.2, 0.8, 0.1], list("abcd"))
        self.assertEqual(result["threshold"], 0.79)
        self.assertTrue(all(x is None for x in result["leave_one_group_out"].values()))
        self.assertIsNone(calibration([1, 0, 1, 0], [1, 0, 1, 0], list("abad"))["threshold"])

    def test_ap_weights_and_abstention_denominator(self):
        result = metrics([1, 0, 1, 0, 1], [0.8, 0.9, None, 0.1, .75], list("abcde"), .7,
                         [2, 1, 1, 1, 1])
        self.assertAlmostEqual(result["ap"], 25 / 36)
        self.assertAlmostEqual(result["recall"], 3 / 4)
        self.assertEqual(result["unscored_positive"], 1)
        self.assertIsNone(metrics([1, 0], [None, None], list("ab"), .5)["ap"])

    def test_evaluation_alignment_and_two_stage_weights(self):
        self.assertEqual(validate_prediction_ids(["a", "b"], {"b": .2, "a": None}), [None, .2])
        with self.assertRaisesRegex(ValueError, "ID"):
            validate_prediction_ids(["a", "b"], {"b": .2, "c": .1})
        self.assertEqual(design_weight(.2, .5), 10)
        self.assertEqual(macro_ap({"P": [1.] * 4, "S": [0.] * 4, "N": [0.5] * 4}), 0.5)
        self.assertIsNone(macro_ap({"P": [1.] * 4, "S": [0.] * 4, "N": [0.5] * 3 + [None]}))

    def test_paired_group_resampling(self):
        result = paired_bootstrap([1, 1, 0, 0], [.8, .7, .4, .3], [.8, .7, .4, .3],
                                  list("abcd"), [1, 1, 1, 1],
                                  [{"a": 1, "b": 1, "c": 1, "d": 1}, {"a": 4}])
        self.assertEqual(result["difference"], 0)
        self.assertEqual(result["unsupported_draws"], 1)

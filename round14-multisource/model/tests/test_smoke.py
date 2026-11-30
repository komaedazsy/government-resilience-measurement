import tempfile
import unittest
from pathlib import Path

import torch
from transformers import BertConfig, BertModel, BertTokenizerFast

from contract import ARMS, DIMENSIONS, blind_rows, development_rows, load_anchors, read_rows, write_rows
from run import (anchor_batch, configure, ensemble, get_plan, make_model, predict, prepare,
                 train_model)
from test_model import make_row


class LocalSmokeTests(unittest.TestCase):
    def test_four_arms_and_frozen_replay(self):
        device = torch.device("cpu")
        configure(13, device)
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            b, m = base / "toy-bert", base / "toy-macbert"
            for folder, suffix in [(b, "调\n整\n"), (m, "甲乙\n")]:
                folder.mkdir()
                vocab = folder / "vocab.txt"
                vocab.write_text("[PAD]\n[UNK]\n[CLS]\n[SEP]\n[MASK]\n甲\n乙\n丙\n" + suffix, encoding="utf8")
                tok = BertTokenizerFast(vocab_file=str(vocab))
                tok.save_pretrained(folder)
                encoder = BertModel(BertConfig(vocab_size=len(tok), hidden_size=16,
                                               num_hidden_layers=1, num_attention_heads=2,
                                               intermediate_size=24), add_pooling_layer=False)
                encoder.save_pretrained(folder)

            toks = [BertTokenizerFast.from_pretrained(p) for p in (b, m)]
            anchors = load_anchors(Path(__file__).resolve().parents[3] / "coordination/research_protocol.md")
            rows = development_rows([dict(make_row(i), target_text="甲丙" if i % 2 else "乙甲",
                                          labels=[i % 2, 1 - i % 2, None if i % 4 == 0 else i % 2, i % 2],
                                          label_mask=[1, 1, int(i % 4 != 0), 1])
                                     for i in range(16)])
            ids = [r["target_id"] for r in rows]
            encoded = prepare(rows, toks)
            long_row = dict(rows[1], target_id="long", target_text="甲乙" * 390)
            long_windows = prepare([long_row], toks)["long"]
            self.assertEqual(long_windows[0].end - long_windows[1].start, 128)
            self.assertEqual(long_windows[-1].end, 780)
            self.assertTrue(all(max(map(len, w.ids)) <= 512 for w in long_windows))
            plan = get_plan(rows, 13)
            self.assertEqual(len(plan), 3)
            for arm in ARMS:
                with self.subTest(arm=arm):
                    configure(13, device)
                    index = int(arm != "B")
                    path = [b, m][index]
                    tok = toks[index]
                    model = make_model(path, arm, device)
                    definitions = anchor_batch(tok, anchors, device) if arm.startswith("S-") else None
                    before = next(model.parameters()).clone()
                    history = train_model(model, tok, index, definitions, plan, encoded, device)
                    self.assertEqual(sum(r["updated"] for r in history), 3)
                    self.assertFalse(torch.equal(before, next(model.parameters())))
                    checkpoints = base / f"{arm}.pt"
                    torch.save(model.state_dict(), checkpoints)
                    fresh = make_model(path, arm, device, pretrained=False)
                    fresh.load_state_dict(torch.load(checkpoints, map_location="cpu", weights_only=True))
                    results = predict(model, tok, index, definitions, ids, encoded, device)
                    self.assertEqual(results, predict(fresh, tok, index, definitions, ids, encoded, device))
                    self.assertEqual(len(results), 16)
                    self.assertTrue(all(len(r["scores"]) == len(DIMENSIONS) for r in results))
                    self.assertEqual([r["scores"] for r in results],
                                     [r["scores"] for r in ensemble([results, results], ids)])
                    path_predictions = base / f"{arm}.jsonl"
                    write_rows(path_predictions, results)
                    self.assertEqual(read_rows(path_predictions), results)

    def test_blind_input_rejects_nested_fields_and_labels(self):
        row = dict(opaque_eval_id="synthetic", title=None, section=None, previous_same_section=None,
                   next_same_section=None, target_text="甲乙")
        self.assertEqual(blind_rows([row]), [row])
        with self.assertRaises(ValueError):
            blind_rows([dict(row, labels=[0, 0, 0, 0])])
        with self.assertRaises(ValueError):
            blind_rows([dict(row, title={"labels": "hidden"})])

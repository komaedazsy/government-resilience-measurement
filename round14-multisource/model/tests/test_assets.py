from argparse import Namespace
import os
from pathlib import Path
import tempfile
import unittest

import torch

from contract import ARMS, PROTOCOL_HASH, SOURCES, load_anchors, read_json, sha256, write_json, write_rows
from run import (anchor_batch, audit, configure, configured_assets, make_model, predict,
                 prepare, tokenizers)
from test_model import make_row


MODEL = Path(__file__).resolve().parents[1]
PROTOCOL = MODEL.parents[1] / "coordination/research_protocol.md"


@unittest.skipUnless(os.environ.get("R14_VERIFY_BASES") == "1", "offline public snapshots not requested")
class OfficialBaseChecks(unittest.TestCase):
    def test_official_snapshots_and_synthetic_preflight(self):
        lock_file = MODEL / "base-lock.json"
        lock = read_json(lock_file)
        dirs = {arm: MODEL / "bases" / item["repository"].split("/")[-1] / item["revision"]
                for arm, item in lock.items()}
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            args = Namespace(bert=dirs["B"], macbert=dirs["M"], assets=lock_file, protocol=PROTOCOL,
                             data=root / "fixture.jsonl", audit=root / "audit.json",
                             out=root / "preflight.json")
            rows = []
            for index, source in enumerate(SOURCES):
                for split, lo, hi in (("train", 0, 16), ("dev", 16, 18), ("calibration", 18, 22)):
                    for i in range(lo, hi):
                        row = make_row(index * 100 + i, source, split)
                        row.update(package_version="fixture-v1", labels=[i % 2, 1 - i % 2, i % 2, None],
                                   label_mask=[1, 1, 1, 0])
                        rows.append(row)
            write_rows(args.data, rows)
            write_json(args.audit, dict(protocol_sha256=PROTOCOL_HASH, package_version="fixture-v1",
                                        package_sha256=sha256(args.data), train_group_cap=1,
                                        verified_group_isolation=True, verified_ai_consensus=True,
                                        verified_matching=True))
            audit(args)
            result = read_json(args.out)
            self.assertEqual(result["package_version"], "fixture-v1")
            self.assertEqual(result["package_sha256"], sha256(args.data))
            self.assertEqual(result["data_audit_sha256"], sha256(args.audit))
            self.assertEqual(result["assets"], lock)
            self.assertEqual(result["sources"]["P"]["batches"]["13"]["rank_comparisons"], [192, 192, 192, 0])
            self.assertEqual(result["coverage"]["S/train"]["label_groups"]["R"]["positive"], 8)

            paths, _ = configured_assets(args)
            toks = tokenizers(paths)
            sample = dict(rows[22], target_text="甲方在虚构发布会上介绍演练方案。",
                          section=None, title="合成答复", previous_same_section=None,
                          next_same_section="同一回答的下一段。")
            encoded = prepare([sample], toks)
            self.assertEqual(encoded[sample["target_id"]][0].context_lengths[2], 0)
            anchors = load_anchors(PROTOCOL)
            device = torch.device("cpu")
            predictions = {}
            for arm in ARMS:
                with self.subTest(arm=arm):
                    configure(13, device)
                    index = int(arm != "B")
                    model = make_model(paths[index], arm, device)
                    expected_params = 101_677_056 if arm.startswith("S-") else 101_680_132
                    self.assertEqual(sum(p.numel() for p in model.parameters()), expected_params)
                    definitions = anchor_batch(toks[index], anchors, device) if arm.startswith("S-") else None
                    predictions[arm] = predict(model, toks[index], index, definitions,
                                               [sample["target_id"]], encoded, device)
                    self.assertTrue(all(s is not None for s in predictions[arm][0]["scores"]))
                    del model
            self.assertEqual(predictions["S-rank"], predictions["S-bce"])

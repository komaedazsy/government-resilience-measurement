from argparse import Namespace
from pathlib import Path
import tempfile
import unittest

from contract import PROTOCOL_HASH, SOURCES, sha256, write_json, write_rows
from run import audited_receipt, configured_assets, development_input, fit, split_counts
from test_model import make_row


class HandoffTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        path = Path(folder.name)
        self.args = Namespace(data=path / "development.jsonl", audit=path / "audit.json",
                              decision_log=path / "decision.md", decision_id="FIXTURE-01",
                              out=path / "runs")
        self.rows = [
            make_row(i + offset * 32, source)
            for offset, source in enumerate(SOURCES) for i in range(16)
        ]
        write_rows(self.args.data, self.rows)
        self.receipt = dict(protocol_sha256=PROTOCOL_HASH, package_sha256=sha256(self.args.data),
                            package_version="toy", train_group_cap=1,
                            verified_group_isolation=True, verified_ai_consensus=True,
                            verified_matching=True)
        write_json(self.args.audit, self.receipt)

    def test_tampered_package_fails_before_row_parsing(self):
        self.assertEqual(len(development_input(self.args, self.receipt)), 48)
        self.args.data.write_text("not JSON", encoding="utf8")
        with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
            development_input(self.args, audited_receipt(self.args.audit)[0])

    def test_receipt_disagrees_with_rows(self):
        write_json(self.args.audit, dict(self.receipt, package_version="toy-v2"))
        with self.assertRaisesRegex(ValueError, "revision mismatch"):
            development_input(self.args, audited_receipt(self.args.audit)[0])

    def test_fit_requires_version_in_release_before_reading_payload(self):
        self.args.data.unlink()
        self.args.decision_log.write_text(
            "## FIXTURE-01\n- 正式训练放行：批准已审计开发包。\n"
            + f"| toy-v2 | {self.receipt['package_sha256']} |\n",
            encoding="utf8",
        )
        with self.assertRaisesRegex(ValueError, "training release"):
            fit(self.args)
        self.assertFalse(self.args.out.exists())

    def test_fit_refuses_unverified_receipt_before_payload(self):
        self.args.data.unlink()
        write_json(self.args.audit, dict(self.receipt, verified_ai_consensus=False))
        with self.assertRaisesRegex(ValueError, "audit is incomplete"):
            fit(self.args)

    def test_base_manifest_substitution_is_rejected(self):
        from contract import read_json

        self.args.assets = self.args.data.parent / "assets.json"
        lock = read_json(Path(__file__).resolve().parents[1] / "base-lock.json")
        lock["M"]["revision"] = "a" * 40
        write_json(self.args.assets, lock)
        with self.assertRaisesRegex(ValueError, "locked public revisions"):
            configured_assets(self.args)

    def test_coverage_reports_groups_by_dimension(self):
        self.assertEqual(split_counts(self.rows)["P/train"]["label_groups"]["R"],
                         {"positive": 8, "negative": 8, "unknown": 0})

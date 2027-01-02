"""Offline regression tests for archive evidence preservation."""
import importlib.util
import unittest
from pathlib import Path
from unittest.mock import patch

spec = importlib.util.spec_from_file_location(
    "recover", Path(__file__).resolve().parents[1] / "scripts" / "recover-wayback-2018.py")
recover = importlib.util.module_from_spec(spec)
spec.loader.exec_module(recover)


class EvidencePreservation(unittest.TestCase):
    def setUp(self):
        self.prior = dict(path="/a", status="capture-incomplete", originalDate="2018-06-05",
                          originalTitle="A title", sourceBodySha256="hash", sourceBodyWords=45,
                          archiveUrl="capture-a", attemptCount=49, indexable=False)
        self.failed = dict(path="/a", status="fetch-failed", error="URLError",
                           archiveUrl="capture-b", alternatesExamined=3, indexable=False)
        self.verified = dict(self.prior, status="evidence-metadata", sourceBodyWords=80,
                             archiveUrl="capture-c")

    def test_partial_to_failure(self):
        r = recover.preserve_evidence(self.prior, self.failed, "now")
        for key in ("originalDate", "originalTitle", "sourceBodySha256", "sourceBodyWords", "archiveUrl", "status"):
            self.assertEqual(r[key], self.prior[key])
        self.assertEqual((r["attemptCount"], r["lastAttemptStatus"], r["lastAttemptError"],
                          r["lastAttemptAlternatesExamined"]), (50, "fetch-failed", "URLError", 3))

    def test_50_failures(self):
        r = self.prior
        for _ in range(50):
            r = recover.preserve_evidence(r, self.failed, "now")
        self.assertEqual(r["attemptCount"], 99)
        self.assertEqual(r["sourceBodySha256"], "hash")
        self.assertFalse(r["indexable"])

    def test_upgrade(self):
        r = recover.preserve_evidence(self.prior, self.verified, "now")
        self.assertEqual(r["status"], "evidence-metadata")
        self.assertEqual(r["archiveUrl"], "capture-c")

    def test_verified_to_failure(self):
        self.assertEqual(recover.preserve_evidence(self.verified, self.failed, "now")["status"],
                         "evidence-metadata")

    def test_initial_failure(self):
        self.assertEqual(recover.preserve_evidence({}, self.failed, "now")["attemptCount"], 1)

    def test_date_preserved(self):
        poorer = dict(self.prior, originalDate=None, sourceBodyWords=1000)
        self.assertEqual(recover.preserve_evidence(self.prior, poorer, "now")["originalDate"],
                         self.prior["originalDate"])

    def test_path_mismatch(self):
        with self.assertRaises(ValueError):
            recover.preserve_evidence(self.prior, dict(self.failed, path="/b"), "now")

    def test_partial_alternate_after_initial_failure(self):
        with patch.object(recover, "_process_capture", side_effect=[self.failed.copy(), self.prior.copy()]), \
             patch.object(recover, "_alternative_snapshots", return_value=["alternate"]):
            result = recover.process({"path": "/a"})
        self.assertEqual(result["status"], "capture-incomplete")
        self.assertEqual(result["alternatesExamined"], 1)


if __name__ == "__main__":
    unittest.main()

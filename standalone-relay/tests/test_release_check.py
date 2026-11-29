"""Release identity/evidence checks use synthetic artifacts, never private data."""
from pathlib import Path
from unittest.mock import patch
import copy
import json
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import release_check as release


class ReleaseCheckTest(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)
        tools = self.root / "standalone-relay/tools"
        tools.mkdir(parents=True)
        self.identity = {"packageName": "com.example.opponotificationrelay", "signerSha256": "a" * 64,
                         "version": "1.0.130", "versionCode": 10130}
        (tools / "release-policy.json").write_text(json.dumps(self.identity), encoding="utf-8")
        self.apk = self.root / "new.apk"
        self.previous = self.root / "previous.apk"
        self.apk.write_bytes(b"new synthetic artifact")
        self.previous.write_bytes(b"old synthetic artifact")
        self.gate = self.root / "gate.json"
        self.evidence = {"status": "passed", "checks": [{"name": n, "passed": True, "exit_code": 0}
                                                       for n in ("self", "host", "home")]}
        self.gate.write_text(json.dumps(self.evidence), encoding="utf-8")
        self.metadata = {**self.identity, "sourceCommit": "b" * 40, "sourceDirty": False,
                         "sha256": release.sha(self.apk), "preflight": "gate.json",
                         "preflightSha256": release.sha(self.gate)}
        self.old = {**self.identity, "version": "1.0.129", "versionCode": 10129}
        self.addCleanup(patch.stopall)
        patch.object(release, "ROOT", self.root).start()
        patch.object(release, "inspect_apk", side_effect=lambda p: copy.deepcopy(self.identity if p == self.apk else self.old)).start()

    def check(self):
        Path(str(self.apk) + ".build.json").write_text(json.dumps(self.metadata), encoding="utf-8")
        return release.check_release(self.apk, self.previous, "preview")

    def test_candidate_reports_artifact_checks_separately_from_device_upgrade(self):
        report = self.check()
        self.assertEqual(report["status"], "artifact_checks_passed")
        self.assertEqual(report["sourceCommit"], "b" * 40)
        self.assertEqual(report["runtimeUpgrade"], "not_verified_by_this_tool")
        self.assertEqual(report["previousVersionCode"], 10129)

    def test_rejects_missing_or_dirty_source_identity(self):
        for change in ({"sourceDirty": True}, {"sourceCommit": ""}, {"sourceDirty": None}):
            with self.subTest(change=change), patch.dict(self.metadata, change):
                with self.assertRaisesRegex(RuntimeError, "clean committed source"):
                    self.check()

    def test_rejects_legacy_manifest(self):
        self.metadata = {"version": "1.0.130", "sha256": release.sha(self.apk), "preflight": "gate.json"}
        with self.assertRaisesRegex(RuntimeError, "legacy"):
            self.check()

    def test_rejects_different_maintainer_identity(self):
        for change in ({"packageName": "different.app"}, {"signerSha256": "f" * 64}):
            with self.subTest(change=change), patch.dict(self.identity, change):
                with self.assertRaisesRegex(RuntimeError, "maintainer"):
                    self.check()

    def test_rejects_incompatible_previous_apk(self):
        for change in ({"packageName": "different.app"}, {"signerSha256": "f" * 64}, {"versionCode": 10130}):
            with self.subTest(change=change), patch.dict(self.old, change):
                with self.assertRaises(RuntimeError):
                    self.check()

    def test_rejects_modified_artifact_or_manifest_identity(self):
        for change in ({"sha256": "0" * 64}, {"version": "1.0.1"}, {"versionCode": 1}, {"signerSha256": "0" * 64}):
            with self.subTest(change=change), patch.dict(self.metadata, change):
                with self.assertRaises(RuntimeError):
                    self.check()

    def test_rejects_changed_gate(self):
        self.gate.write_text("{}", encoding="utf-8")
        with self.assertRaisesRegex(RuntimeError, "gate checksum"):
            self.check()

    def test_rejects_missing_failed_or_nonzero_checks(self):
        cases = [[], [{"name": n, "passed": True, "exit_code": 1} for n in ("self", "host", "home")],
                 [{"name": n, "passed": False, "exit_code": 0} for n in ("self", "host", "home")]]
        for checks in cases:
            with self.subTest(checks=checks):
                self.evidence["checks"] = checks
                self.gate.write_text(json.dumps(self.evidence), encoding="utf-8")
                self.metadata["preflightSha256"] = release.sha(self.gate)
                with self.assertRaisesRegex(RuntimeError, "self/host/home"):
                    self.check()

    def test_failed_cli_does_not_publish_output(self):
        target = self.root / "unpublished/report.json"
        with patch.object(release, "check_release", side_effect=RuntimeError("rejected")):
            with self.assertRaisesRegex(RuntimeError, "rejected"):
                release.main(["--apk", str(self.apk), "--previous-apk", str(self.previous),
                              "--channel", "stable", "--out", str(target)])
        self.assertFalse(target.exists())


class ApkInspectionTest(unittest.TestCase):
    def test_reads_verified_certificate_and_manifest_version(self):
        outputs = ["Signer #1 certificate SHA-256 digest: " + "a" * 64,
                   "package: name='example.app' versionCode='10130' versionName='1.0.130'\n"]
        with patch.object(release, "android_jar", return_value=Path("sdk/platforms/android-35/android.jar")), \
                patch("subprocess.run", side_effect=[subprocess.CompletedProcess([], 0, stdout=s) for s in outputs]) as run:
            result = release.inspect_apk(Path("fixture.apk"))
        self.assertEqual(result["versionCode"], 10130)
        self.assertIn("verify", run.call_args_list[0].args[0])
        self.assertIn("badging", run.call_args_list[1].args[0])

    def test_platform_verifier_failure_is_not_success(self):
        with patch.object(release, "android_jar", return_value=Path("sdk/platforms/android-35/android.jar")), \
                patch("subprocess.run", side_effect=subprocess.CalledProcessError(1, ["apksigner"])):
            with self.assertRaises(subprocess.CalledProcessError):
                release.inspect_apk(Path("fixture.apk"))


if __name__ == "__main__":
    unittest.main()

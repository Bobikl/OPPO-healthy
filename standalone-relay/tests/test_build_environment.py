"""Success and rejection paths for clean-machine dependency setup."""
from pathlib import Path
from unittest.mock import patch
import hashlib
import io
import os
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import build_environment as environment
import prepare_build
import reproduce_build
import prepare_official_account as account


class BuildEnvironmentTest(unittest.TestCase):
    def setUp(self):
        self.work = tempfile.TemporaryDirectory()
        self.addCleanup(self.work.cleanup)
        self.root = Path(self.work.name)

    def test_missing_jdk_has_no_machine_fallback(self):
        with patch.dict(os.environ, {}, clear=True), patch("shutil.which", return_value=None):
            with self.assertRaisesRegex(RuntimeError, "JAVA_HOME"):
                environment.java_bin()

    def test_java_home_supports_spaces(self):
        folder = self.root / "JDK 17/bin"
        folder.mkdir(parents=True)
        for name in ("java.exe", "javac.exe"):
            (folder / name).touch()
        with patch.dict(os.environ, {"JAVA_HOME": str(folder.parent)}, clear=True):
            self.assertEqual(environment.java_bin(), folder)

    def test_sdk_root_and_missing_platform(self):
        with patch.dict(os.environ, {"ANDROID_SDK_ROOT": str(self.root)}, clear=True):
            with self.assertRaisesRegex(RuntimeError, "android-35"):
                environment.android_jar()
            jar = self.root / "platforms/android-35/android.jar"
            jar.parent.mkdir(parents=True)
            jar.touch()
            self.assertEqual(environment.android_jar(), jar)

    def test_json_does_not_depend_on_android_studio(self):
        with patch.dict(os.environ, {}, clear=True), patch.object(environment, "ROOT", self.root):
            with self.assertRaisesRegex(RuntimeError, "prepare_build"):
                environment.json_jar()

    def test_download_verifies_before_publishing(self):
        data = b"dependency fixture"
        pin = {"url": "https://example.invalid/json.jar", "sha256": hashlib.sha256(data).hexdigest()}
        target = self.root / "deps/json.jar"
        with patch("urllib.request.urlopen", return_value=io.BytesIO(b"wrong bytes")):
            with self.assertRaisesRegex(RuntimeError, "checksum"):
                prepare_build.ensure_json(target, pin)
        self.assertFalse(target.exists())
        with patch("urllib.request.urlopen", return_value=io.BytesIO(data)):
            prepare_build.ensure_json(target, pin)
        self.assertEqual(target.read_bytes(), data)
        target.write_bytes(b"damaged")
        with self.assertRaisesRegex(RuntimeError, "checksum"):
            prepare_build.ensure_json(target, pin)
        self.assertEqual(target.read_bytes(), b"damaged")

    def test_reproduction_rejects_dirty_source_before_snapshot(self):
        result = __import__("subprocess").CompletedProcess([], 0, stdout=b" M source.java\n")
        with patch("subprocess.run", return_value=result) as runner:
            with self.assertRaisesRegex(RuntimeError, "Source checkout has changes"):
                reproduce_build.main(["--temporary-root", str(self.root)])
        self.assertEqual(runner.call_count, 1)

    def test_account_pin_compares_classes_independent_of_list_order(self):
        class SubsetReached(Exception):
            pass

        (self.root / "runtime-classes.txt").write_text("Lshared;\n", encoding="utf-8")
        (self.root / "account-classes.txt").write_text("Lz;\nLa;\n", encoding="utf-8")
        apk = self.root / "official.apk"
        apk.touch()

        for classes, expected in (("La;\nLshared;\nLz;\n", SubsetReached),
                                  ("La;\nLshared;\nLextra;\nLz;\n", SystemExit),
                                  ("La;\nLshared;\n", SystemExit)):
            with self.subTest(classes=classes):
                def run(arguments, **kwargs):
                    if "RuntimeClosure" in arguments:
                        closure = Path(arguments[-1])
                        closure.mkdir()
                        (closure / "classes.txt").write_text(classes, encoding="utf-8")
                    if "RuntimeSubset" in arguments:
                        raise SubsetReached()

                argv = ["prepare_official_account.py", "--apk", str(apk), "--jadx-jar", str(apk),
                        "--java-home", str(self.root), "--out", str(self.root / "out")]
                with patch.object(account, "HERE", self.root), patch.object(account, "sha", return_value=account.PIN), \
                        patch.object(sys, "argv", argv), patch("subprocess.run", side_effect=run):
                    with self.assertRaises(expected):
                        account.main()


if __name__ == "__main__":
    unittest.main()

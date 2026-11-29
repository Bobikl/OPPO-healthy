"""Prepare pinned dependencies from explicit inputs, without phone data."""
from pathlib import Path
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import urllib.request

from build_environment import ROOT, android_jar, java_bin


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def ensure_json(path, pin):
    if path.is_file():
        if sha(path) != pin["sha256"]:
            raise RuntimeError("JSON dependency checksum mismatch; inspect or remove that generated file before retrying.")
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="json-download-", dir=path.parent) as work:
        downloaded = Path(work) / "json.jar"
        with urllib.request.urlopen(pin["url"], timeout=45) as response, downloaded.open("wb") as output:
            while block := response.read(65536):
                output.write(block)
        if sha(downloaded) != pin["sha256"]:
            raise RuntimeError("Downloaded JSON dependency checksum mismatch.")
        downloaded.replace(path)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apk", type=Path, required=True)
    parser.add_argument("--jadx-jar", type=Path, required=True)
    parser.add_argument("--temporary-root", type=Path, required=True)
    args = parser.parse_args(argv)
    pins = json.loads((ROOT / "tools/build-dependencies.json").read_text(encoding="utf-8"))
    apk, jadx, scratch = args.apk.resolve(), args.jadx_jar.resolve(), args.temporary_root
    official = json.loads((ROOT / "tools/ui-source.json").read_text(encoding="utf-8"))["sourceApkSha256"]
    if not apk.is_file() or sha(apk) != official:
        raise RuntimeError("Official APK checksum mismatch; supply the documented 6.6.7 APK.")
    if not jadx.is_file() or sha(jadx) != pins["jadx"]["jarSha256"]:
        raise RuntimeError("Use lib/jadx-1.5.6-all.jar from the documented official release.")
    java = java_bin()
    sdk = android_jar().parents[2]
    version = subprocess.run([str(java / "javac.exe"), "-version"], capture_output=True, text=True, check=True)
    if not re.search(r"\bjavac 17(?:\.|\s|$)", version.stdout + version.stderr):
        raise RuntimeError("This build requires JDK 17.")
    ndk = Path(os.environ.get("ANDROID_NDK_HOME") or sdk / "ndk/29.0.14206865")
    required = [java / name for name in ("jar.exe", "keytool.exe")]
    required += [sdk / "build-tools/36.0.0" / name for name in ("aapt2.exe", "d8.bat", "zipalign.exe", "apksigner.bat")]
    required += [ndk / "toolchains/llvm/prebuilt/windows-x86_64/bin" / name for name in ("clang++.exe", "llvm-strip.exe")]
    for path in required:
        if not path.is_file():
            raise RuntimeError("Missing build tool: " + str(path))
    if not scratch.is_absolute() or not str(scratch).isascii():
        raise RuntimeError("--temporary-root must be an absolute ASCII path for Android build tools.")
    scratch.mkdir(parents=True, exist_ok=True)
    ensure_json(ROOT / "build-deps/json-20240303.jar", pins["json"])
    with tempfile.TemporaryDirectory(prefix="oppo-prepare-", dir=scratch) as work:
        env = os.environ.copy()
        env.update(TEMP=work, TMP=work, JAVA_HOME=str(java.parent), ANDROID_HOME=str(sdk),
                   PYTHONIOENCODING="utf-8", PYTHONDONTWRITEBYTECODE="1")
        common = ["--apk", str(apk), "--jadx-jar", str(jadx), "--java-home", str(java.parent)]
        for name in ("ui", "osa", "account"):
            command = [sys.executable, "-X", "utf8", "-B", str(ROOT / ("tools/prepare_official_" + name + ".py")), *common]
            if name == "ui":
                command += ["--sdk", str(sdk)]
            print("PREPARING " + name, flush=True)
            subprocess.run(command, env=env, check=True)
    print("DEPENDENCIES_READY: UI, OSA, account and pinned host-test JSON; no phone or credentials required.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, subprocess.CalledProcessError) as error:
        raise SystemExit(str(error))

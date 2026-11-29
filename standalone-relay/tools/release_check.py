"""Check a candidate APK and its build evidence before a maintainer release."""
from pathlib import Path
import argparse
import hashlib
import json
import re
import subprocess

from build_environment import android_jar

ROOT = Path(__file__).resolve().parents[2]


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def inspect_apk(apk):
    tools = android_jar().parents[2] / "build-tools/36.0.0"
    def run(command):
        return subprocess.run(command, capture_output=True, text=True, encoding="utf-8", check=True).stdout

    signature = run([str(tools / "apksigner.bat"), "verify", "--print-certs", str(apk)])
    signers = re.findall(r"certificate SHA-256 digest: ([0-9a-f]{64})", signature, re.I)
    if len(signers) != 1:
        raise RuntimeError("Expected one verified APK signer.")
    package = run([str(tools / "aapt2.exe"), "dump", "badging", str(apk)])
    match = re.search(r"^package: name='([^']+)' versionCode='(\d+)' versionName='([^']+)'", package, re.M)
    if not match:
        raise RuntimeError("Cannot read APK package/version.")
    return {"packageName": match[1], "versionCode": int(match[2]), "version": match[3], "signerSha256": signers[0].lower()}


def check_release(apk, previous, channel):
    policy = json.loads((ROOT / "standalone-relay/tools/release-policy.json").read_text(encoding="utf-8"))
    metadata = json.loads(Path(str(apk) + ".build.json").read_text(encoding="utf-8-sig"))
    if metadata.get("sourceDirty") is not False or not re.fullmatch(r"[0-9a-f]{40}", metadata.get("sourceCommit", "")):
        raise RuntimeError("Release requires a build from clean committed source; missing/legacy evidence cannot be filled by guessing.")
    current = inspect_apk(apk)
    old = inspect_apk(previous)
    if current["packageName"] != policy["packageName"] or current["signerSha256"] != policy["signerSha256"]:
        raise RuntimeError("Candidate does not match the maintainer package/signing certificate.")
    if old["packageName"] != current["packageName"] or old["signerSha256"] != current["signerSha256"]:
        raise RuntimeError("Previous APK has a different package or signing certificate.")
    if current["versionCode"] <= old["versionCode"]:
        raise RuntimeError("Candidate versionCode must be greater than the previous distributed version.")
    digest = sha(apk)
    if metadata.get("sha256", "").lower() != digest:
        raise RuntimeError("APK checksum differs from its build manifest.")
    if any(metadata.get(key) != current[key] for key in ("version", "versionCode", "signerSha256")):
        raise RuntimeError("APK version/certificate differs from its build manifest.")
    gate = ROOT / metadata["preflight"]
    if metadata.get("preflightSha256") != sha(gate):
        raise RuntimeError("Build gate checksum differs from its build manifest.")
    evidence = json.loads(gate.read_text(encoding="utf-8"))
    checks = evidence.get("checks", [])
    passed = {item["name"] for item in checks if item.get("passed") is True and item.get("exit_code") == 0}
    if evidence.get("status") != "passed" or not {"self", "host", "home"} <= passed or any(item.get("passed") is not True or item.get("exit_code") != 0 for item in checks):
        raise RuntimeError("Release requires successful self/host/home build checks.")
    return {"status": "artifact_checks_passed", "channel": channel, **current,
            "apk": str(apk), "sha256": digest, "sourceCommit": metadata["sourceCommit"],
            "preflight": metadata["preflight"], "preflightSha256": metadata["preflightSha256"],
            "previousVersion": old["version"], "previousVersionCode": old["versionCode"],
            "previousApkSha256": sha(previous), "runtimeUpgrade": "not_verified_by_this_tool"}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apk", type=Path, required=True)
    parser.add_argument("--previous-apk", type=Path, required=True)
    parser.add_argument("--channel", choices=("preview", "stable"), required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    report = check_release(args.apk.resolve(), args.previous_apk.resolve(), args.channel)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("RELEASE_ARTIFACT_CHECKS_PASS: device upgrade acceptance and publication remain separate.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, ValueError, KeyError, subprocess.CalledProcessError) as error:
        raise SystemExit(str(error))

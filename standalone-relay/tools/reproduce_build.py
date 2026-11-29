"""Rebuild an unchanged source checkout through the existing full build gate."""
from pathlib import Path
import argparse
import os
import shutil
import subprocess
import sys
import uuid

ROOT = Path(__file__).resolve().parents[2]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--temporary-root", required=True, type=Path)
    args = parser.parse_args(argv)
    status = subprocess.run(["git", "status", "--porcelain", "--untracked-files=normal"],
                            cwd=ROOT, capture_output=True, check=True)
    if status.stdout.strip():
        raise RuntimeError("Source checkout has changes. Use the development baseline/change-record workflow instead.")
    shell = shutil.which("pwsh") or shutil.which("powershell")
    if not shell:
        raise RuntimeError("Install PowerShell or put pwsh/powershell on PATH.")
    report = "analysis/source-reproduction/" + uuid.uuid4().hex + "/before.json"
    env = os.environ.copy()
    env.update(PYTHONIOENCODING="utf-8", PYTHONDONTWRITEBYTECODE="1")
    subprocess.run([sys.executable, "-X", "utf8", "-B", "standalone-relay/tools/quality_gate.py",
                    "snapshot", "--out", report], cwd=ROOT, env=env, check=True)
    subprocess.run([shell, "-NoProfile", "-File", str(ROOT / "standalone-relay/build.ps1"),
                    "-Baseline", report, "-ChangeRecord", "docs/engineering/changes/source-reproduction.json",
                    "-TemporaryRoot", str(args.temporary_root)], cwd=ROOT, env=env, check=True)


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, subprocess.CalledProcessError) as error:
        raise SystemExit(str(error))

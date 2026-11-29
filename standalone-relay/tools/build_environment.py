"""Resolve declared build inputs without developer-machine cache paths."""
from pathlib import Path
import os
import shutil

ROOT = Path(__file__).resolve().parents[1]


def java_bin():
    configured = os.environ.get("JAVA_HOME")
    executable = shutil.which("javac") if not configured else None
    folder = Path(configured) / "bin" if configured else Path(executable).parent if executable else None
    if folder is None or not all((folder / name).is_file() for name in ("java.exe", "javac.exe")):
        raise RuntimeError("Set JAVA_HOME to JDK 17, or put its java/javac on PATH.")
    return folder


def android_jar():
    configured = os.environ.get("ANDROID_HOME") or os.environ.get("ANDROID_SDK_ROOT")
    if not configured:
        raise RuntimeError("Set ANDROID_HOME to the Android SDK directory.")
    path = Path(configured) / "platforms/android-35/android.jar"
    if not path.is_file():
        raise RuntimeError("Install platforms;android-35 in the configured Android SDK.")
    return path


def json_jar():
    path = Path(os.environ["JSON_JAR"]) if os.environ.get("JSON_JAR") else ROOT / "build-deps/json-20240303.jar"
    if not path.is_file():
        raise RuntimeError("Run tools/prepare_build.py first, or set JSON_JAR to an org.json implementation.")
    return path

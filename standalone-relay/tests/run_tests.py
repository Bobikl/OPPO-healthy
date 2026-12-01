"""Host-side pure Java tests. No phone credentials or Health APK required."""
import pathlib
import subprocess
import os
import sys
sys.stdout.reconfigure(encoding="utf-8")

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from build_environment import java_bin, json_jar
JAVA = java_bin()
os.environ.setdefault("JSON_JAR", str(json_jar()))
for module in ("test_build_environment.py", "test_release_check.py", "test_health_export.py", "test_private_storage.py", "test_health_recovery.py"):
    subprocess.run([sys.executable, "-B", "-m", "unittest", "discover", "-s", str(ROOT / "tests"),
                    "-p", module], check=True, timeout=30)
SOURCE = ROOT / "app/src/main/java/com/example/opponotificationrelay"
BUILD = ROOT / "tests/build"
BUILD.mkdir(exist_ok=True)
extra = [str(ROOT / "tests/SyncSafetyTest.java"),str(ROOT / "tests/ConnectionQueueTest.java"),str(ROOT / "tests/ResourcePolicyTest.java"),str(ROOT / "tests/UidOptimizationTest.java")]
extra.append(str(ROOT / "tests/ScreenFilterTest.java"))
extra.append(str(ROOT / "tests/RecoveryBoundaryTest.java"))
extra.append(str(ROOT / "tests/HealthReadWindowTest.java"))
extra.append(str(ROOT / "tests/HealthTimeTest.java"))
extra.append(str(ROOT / "tests/HealthChannelLockTest.java"))
names = ["SyncCommit","OafFragments","HealthTime","HealthSnapshotWindow","HealthReadWindow","OafCrypto", "OafWire", "OafSession", "RelayPayloadEncoder", "RelayEvent", "HandoverPolicy", "ObserverMessage", "RelayIcon", "WatchIconBitmap", "PairingRecord", "HandoverNoticePolicy", "ScreenForwardPolicy", "StartupPolicy", "RootListenerCommands"]
names.extend(["ConnectionQueue", "NotificationSwitchPolicy", "NapQuietPolicy", "OafTraceMetadata", "MessageBudget", "ConnectionState", "SendDeadline", "BoundedWorker", "EventStatistics"])
extra.append(str(ROOT / "tests/NotificationSwitchTest.java"))
extra.append(str(ROOT / "tests/NotificationControlsTest.java"))
names.extend(["NotificationForwardPolicy","ActivityBridgePolicy","HealthMetricsData","DailyActivityData","WatchSleepProjection","WatchMentalProjection","WatchOxygenProjection"])
names.append("WatchSunshineProjection")
names.append("WatchWristProjection")
extra.append(str(ROOT / "tests/WatchWristTest.java"))
names.append("HealthPageTransition")
names.append("HealthReadWorker")
extra.append(str(ROOT / "tests/HealthReadWorkerTest.java"))
extra.append(str(ROOT / "tests/HealthPageTransitionTest.java"))
extra.append(str(ROOT / "tests/WatchSunshineTest.java"))
extra.append(str(ROOT / "tests/HealthMetricsTest.java"))
names.append("OxygenChartData")
names.append("HealthPageReadiness")
extra.append(str(ROOT / "tests/HealthPageReadinessTest.java"))
extra.append(str(ROOT / "tests/OxygenChartDataTest.java"))
extra.append(str(ROOT / "tests/WatchOxygenTest.java"))
extra.append(str(ROOT / "tests/SleepProjectionTest.java"))
extra.append(str(ROOT / "tests/MentalProjectionTest.java"))
extra.append(str(ROOT / "tests/ActivityBridgePolicyTest.java"))
extra.append(str(ROOT / "tests/OafTraceMetadataTest.java"))
extra.append(str(ROOT / "tests/NapQuietTest.java"))
extra.append(str(ROOT / "tests/NativeLaunchTest.java"))
extra.append(str(ROOT / "tests/MessageBudgetTest.java"))
extra.append(str(ROOT / "tests/ConnectionSafetyTest.java"))
extra.append(str(ROOT / "tests/BackgroundWorkTest.java"))
names.extend(["RollingLogSink", "ReconnectPolicy", "RetrySignal", "ObserverLaunch"])
names.extend(["CoalescedRecheck","ObserverStateGate"])
names.extend(["ObserverRegistration","PairingImportLaunch"])
names.extend(["OfficialSettingsPreview", "SettingsPreviewProtocol", "MmkvSnapshot"])
names.extend(["SettingsImportPlan","NapWritePolicy","ServiceLease"])
names.extend(["DeviceUiState","DeviceIdentity","DeviceTelemetry","DeviceStatusProtocol","OafDeviceChannel"])
names.extend(["HealthProto","HealthSyncProtocol","HealthSetting","HealthSettingsProtocol","SleepSettingsProtocol","OafHealthChannel"])
extra.append(str(ROOT / "tests/HealthSettingsTest.java"))
extra.append(str(ROOT / "tests/SleepSettingsTest.java"))
extra.append(str(ROOT / "tests/HealthSyncTest.java"))
extra.append(str(ROOT / "tests/DeviceUiStateTest.java"))
extra.append(str(ROOT / "tests/DeviceStatusTest.java"))
extra.append(str(ROOT / "tests/ServiceLeaseTest.java"))
extra.append(str(ROOT / "tests/NapWriteTest.java"))
extra.append(str(ROOT / "tests/SettingsImportTest.java"))
extra.extend([str(ROOT / "tests/SettingsPreviewTest.java"), str(ROOT / "tests/MmkvSnapshotTest.java")])
names.extend(["SnoreWavWriter", "OsaWatchProtocol"])
names.extend(["OsaAnalysisScope", "NativeAssetIntegrity"])
extra.extend([str(ROOT / "tests/OsaAnalysisScopeTest.java"), str(ROOT / "tests/NativeAssetIntegrityTest.java")])
extra.append(str(ROOT / "tests/SnoreWavTest.java"))
extra.append(str(ROOT / "tests/OsaWatchProtocolTest.java"))
subprocess.run([str(JAVA / "javac.exe"), "-J-Dfile.encoding=UTF-8", "-encoding", "UTF-8", "-d", str(BUILD), *extra,
                *[str(SOURCE / (name + ".java")) for name in names], str(ROOT / "tests/OafProtocolTest.java"), str(ROOT / "tests/RootListenerCommandsTest.java")],
               check=True, encoding="utf-8")
subprocess.run([str(JAVA / "java.exe"), "-Dfile.encoding=UTF-8", "-cp", str(BUILD),
                "com.example.opponotificationrelay.WatchWristTest"], check=True, timeout=15, encoding="utf-8")
subprocess.run([str(JAVA / "java.exe"), "-Dfile.encoding=UTF-8", "-cp", str(BUILD),
                "com.example.opponotificationrelay.ScreenFilterTest"], check=True, timeout=15, encoding="utf-8")
subprocess.run([str(JAVA / "java.exe"), "-Dfile.encoding=UTF-8", "-cp", str(BUILD),
                "com.example.opponotificationrelay.OafProtocolTest"], check=True, timeout=15, encoding="utf-8")
subprocess.run([str(JAVA / "java.exe"), "-Dfile.encoding=UTF-8", "-cp", str(BUILD),
                "com.example.opponotificationrelay.RootListenerCommandsTest"], check=True, timeout=15, encoding="utf-8")
subprocess.run([str(JAVA / "java.exe"), "-Dfile.encoding=UTF-8", "-cp", str(BUILD),
                "com.example.opponotificationrelay.ConnectionQueueTest"], check=True, timeout=15, encoding="utf-8")
subprocess.run([str(JAVA / "java.exe"), "-Dfile.encoding=UTF-8", "-cp", str(BUILD),
                "com.example.opponotificationrelay.ResourcePolicyTest"], check=True, timeout=15, encoding="utf-8")
subprocess.run([str(JAVA / "java.exe"), "-Dfile.encoding=UTF-8", "-cp", str(BUILD),
                "com.example.opponotificationrelay.UidOptimizationTest"], check=True, timeout=15, encoding="utf-8")

subprocess.run([str(JAVA / "java.exe"), "-Dfile.encoding=UTF-8", "-cp", str(BUILD),
                "com.example.opponotificationrelay.NotificationSwitchTest"], check=True, timeout=15, encoding="utf-8")

subprocess.run([str(JAVA / "java.exe"), "-Dfile.encoding=UTF-8", "-cp", str(BUILD),
                "com.example.opponotificationrelay.OafTraceMetadataTest"], check=True, timeout=15, encoding="utf-8")

subprocess.run([str(JAVA / "java.exe"), "-Dfile.encoding=UTF-8", "-cp", str(BUILD),
                "com.example.opponotificationrelay.NapQuietTest"], check=True, timeout=15, encoding="utf-8")

subprocess.run([str(JAVA / "java.exe"), "-Dfile.encoding=UTF-8", "-cp", str(BUILD),
                "com.example.opponotificationrelay.NativeLaunchTest"], check=True, timeout=15, encoding="utf-8")

subprocess.run([str(JAVA / "java.exe"), "-Dfile.encoding=UTF-8", "-cp", str(BUILD),
                "com.example.opponotificationrelay.MessageBudgetTest"], check=True, timeout=15, encoding="utf-8")

subprocess.run([str(JAVA / "java.exe"), "-Dfile.encoding=UTF-8", "-cp", str(BUILD),
                "com.example.opponotificationrelay.ConnectionSafetyTest"], check=True, timeout=15, encoding="utf-8")

subprocess.run([str(JAVA / "java.exe"), "-Dfile.encoding=UTF-8", "-cp", str(BUILD),
                "com.example.opponotificationrelay.BackgroundWorkTest"], check=True, timeout=15, encoding="utf-8")

for test in ["SettingsPreviewTest", "MmkvSnapshotTest", "SettingsImportTest", "NapWriteTest", "ServiceLeaseTest"]:
    fixtures = BUILD / "settings-synthetic"
    fixtures.mkdir(exist_ok=True)
    subprocess.run([str(JAVA / "java.exe"), "-Dfile.encoding=UTF-8", "-cp", str(BUILD),
                    "com.example.opponotificationrelay." + test, str(fixtures)],
                   check=True, timeout=15, encoding="utf-8")

subprocess.run([str(JAVA / "java.exe"), "-Dfile.encoding=UTF-8", "-cp", str(BUILD),
                "com.example.opponotificationrelay.DeviceUiStateTest"], check=True, timeout=15, encoding="utf-8")

subprocess.run([str(JAVA / "java.exe"), "-Dfile.encoding=UTF-8", "-cp", str(BUILD),
                "com.example.opponotificationrelay.DeviceStatusTest"], check=True, timeout=15, encoding="utf-8")

subprocess.run([str(JAVA / "java.exe"), "-Dfile.encoding=UTF-8", "-cp", str(BUILD),
                "com.example.opponotificationrelay.NotificationControlsTest"], check=True, timeout=15, encoding="utf-8")

subprocess.run([str(JAVA / "java.exe"), "-Dfile.encoding=UTF-8", "-cp", str(BUILD), "com.example.opponotificationrelay.HealthSettingsTest"], check=True, timeout=15, encoding="utf-8")

subprocess.run([str(JAVA / "java.exe"), "-Dfile.encoding=UTF-8", "-cp", str(BUILD), "com.example.opponotificationrelay.SleepSettingsTest"], check=True, timeout=15, encoding="utf-8")

subprocess.run([str(JAVA / "java.exe"), "-Dfile.encoding=UTF-8", "-cp", str(BUILD), "com.example.opponotificationrelay.HealthSyncTest"], check=True, timeout=15, encoding="utf-8")

subprocess.run([str(JAVA / "java.exe"), "-Dfile.encoding=UTF-8", "-cp", str(BUILD), "com.example.opponotificationrelay.ActivityBridgePolicyTest"], check=True, timeout=15, encoding="utf-8")

subprocess.run([str(JAVA / "java.exe"), "-Dfile.encoding=UTF-8", "-cp", str(BUILD), "com.example.opponotificationrelay.HealthMetricsTest"], check=True, timeout=15, encoding="utf-8")

subprocess.run([str(JAVA / "java.exe"), "-Dfile.encoding=UTF-8", "-cp", str(BUILD), "com.example.opponotificationrelay.SleepProjectionTest"], check=True, timeout=15, encoding="utf-8")

subprocess.run([str(JAVA / "java.exe"), "-Dfile.encoding=UTF-8", "-cp", str(BUILD), "com.example.opponotificationrelay.OxygenChartDataTest"], check=True, timeout=15, encoding="utf-8")

subprocess.run([str(JAVA / "java.exe"), "-Dfile.encoding=UTF-8", "-cp", str(BUILD), "com.example.opponotificationrelay.RecoveryBoundaryTest"], check=True, timeout=15, encoding="utf-8")

subprocess.run([str(JAVA / "java.exe"), "-Dfile.encoding=UTF-8", "-cp", str(BUILD), "com.example.opponotificationrelay.HealthReadWindowTest"], check=True, timeout=15, encoding="utf-8")

subprocess.run([str(JAVA / "java.exe"), "-Dfile.encoding=UTF-8", "-cp", str(BUILD), "com.example.opponotificationrelay.HealthTimeTest"], check=True, timeout=15, encoding="utf-8")

subprocess.run([str(JAVA / "java.exe"), "-Dfile.encoding=UTF-8", "-cp", str(BUILD), "com.example.opponotificationrelay.HealthChannelLockTest"], check=True, timeout=15, encoding="utf-8")

subprocess.run([str(JAVA / "java.exe"), "-Dfile.encoding=UTF-8", "-cp", str(BUILD), "com.example.opponotificationrelay.SnoreWavTest"], check=True, timeout=15, encoding="utf-8")

subprocess.run([str(JAVA / "java.exe"), "-Dfile.encoding=UTF-8", "-cp", str(BUILD), "com.example.opponotificationrelay.OsaWatchProtocolTest"], check=True, timeout=15, encoding="utf-8")

subprocess.run([str(JAVA / "java.exe"), "-Dfile.encoding=UTF-8", "-cp", str(BUILD), "com.example.opponotificationrelay.MentalProjectionTest"], check=True, timeout=15, encoding="utf-8")

subprocess.run([str(JAVA / "java.exe"), "-Dfile.encoding=UTF-8", "-cp", str(BUILD), "com.example.opponotificationrelay.SyncSafetyTest"], check=True, timeout=15, encoding="utf-8")

subprocess.run([str(JAVA / "java.exe"), "-Dfile.encoding=UTF-8", "-cp", str(BUILD), "com.example.opponotificationrelay.WatchOxygenTest"], check=True, timeout=15, encoding="utf-8")
subprocess.run([str(JAVA / "java.exe"), "-Dfile.encoding=UTF-8", "-cp", str(BUILD), "com.example.opponotificationrelay.WatchSunshineTest"], check=True, timeout=15, encoding="utf-8")
subprocess.run([str(JAVA / "java.exe"), "-Dfile.encoding=UTF-8", "-cp", str(BUILD), "com.example.opponotificationrelay.HealthPageTransitionTest"], check=True, timeout=15, encoding="utf-8")
for test in ("OsaAnalysisScopeTest", "NativeAssetIntegrityTest", "HealthPageReadinessTest", "HealthReadWorkerTest"):
    subprocess.run([str(JAVA / "java.exe"), "-Dfile.encoding=UTF-8", "-cp", str(BUILD),
                    "com.example.opponotificationrelay." + test], check=True, timeout=15, encoding="utf-8")

subprocess.run([sys.executable, "-X", "utf8", "-B", str(ROOT / "tests/run_defensive_tests.py")], check=True, timeout=90)

# 新电脑从源码构建

范围：Windows、JDK 17、Python 3.11+、Git 和 PowerShell。推荐 PowerShell 7；本轮不把未执行的系统版本或另一台实体机器列为已验证。构建不需要手机、Root、官方账号、配对凭据或健康数据库；运行 APK 的 Root 要求不变。

## 1. 准备通用工具

- JDK 17，须包含 `java`、`javac`、`jar` 和 `keytool`，不能只安装 JRE。
- Python 3.11 或更新版本；确保 `python --version` 和 `git --version` 可执行。
- PowerShell，确保 `pwsh` 或 `powershell` 在 PATH。
- Android SDK：Platform 35、Build Tools 36.0.0、NDK 29.0.14206865。无需安装 Android Studio。
- [JADX 1.5.6 官方发行包](https://github.com/skylot/jadx/releases/tag/v1.5.6) `jadx-1.5.6.zip`，解压后使用 `lib/jadx-1.5.6-all.jar`。ZIP SHA-256 为 `545ea2be9c242511bc145755cf4bda2485ade42966e096f8b4d3da2a230e8974`。

通过 Android SDK Command-Line Tools 的 `sdkmanager.bat` 安装固定包，例如：

```powershell
& 'D:\Android\Sdk\cmdline-tools\latest\bin\sdkmanager.bat' `
  --sdk_root='D:\Android\Sdk' `
  'platforms;android-35' 'build-tools;36.0.0' 'ndk;29.0.14206865'
```

按工具提示阅读并接受适用的 SDK 许可。工具来源和安装说明见 [Android SDK 文档](https://developer.android.com/tools/sdkmanager)。这里没有自动安装整套 SDK 或修改系统环境变量。

## 2. 取得源码和指定输入

```powershell
git clone -c core.longpaths=true https://github.com/Bobikl/OPPO-healthy.git 'D:\Build\OPPO-healthy'
Set-Location 'D:\Build\OPPO-healthy'
```

`core.longpaths=true` 仅为新仓库设置 Git 长路径支持，避免研究资料中的长类名在 Windows 默认配置下检出失败；不修改全局 Git 或系统注册表。

自行提供官方健康 `6.6.7_097c6ef_260803` APK，SHA-256 必须为：

```text
d8163ec849de6ee121171d1d1312b05f1500c8d4ec225c19f949042ae185aeaf
```

官方完整 APK 不由准备工具下载。不使用其他版本 APK、旧项目生成目录、手机账号配置或健康数据代替这些输入。

## 3. 一次准备三组运行依赖和测试库

在同一个 PowerShell 终端设置本机工具位置；这些值只影响当前终端及其子进程。以下路径须改成自己机器的实际位置；没有 D 盘时可改用其他盘的英文路径。

```powershell
$env:JAVA_HOME = 'D:\Tools\jdk-17'
$env:ANDROID_HOME = 'D:\Android\Sdk'
$env:ANDROID_NDK_HOME = Join-Path $env:ANDROID_HOME 'ndk\29.0.14206865'

python -X utf8 -B '.\standalone-relay\tools\prepare_build.py' `
  --apk 'D:\Inputs\health-6.6.7.apk' `
  --jadx-jar 'D:\Tools\jadx-1.5.6\lib\jadx-1.5.6-all.jar' `
  --temporary-root 'D:\BuildTemp\oppo'
if ($LASTEXITCODE -ne 0) { throw '依赖准备失败，请先检查上方错误' }
```

源码和临时目录建议使用英文路径。临时目录参数必须是绝对英文路径，以避免 Android 工具对中文路径的限制；大文件不需要写入系统 TEMP。

准备入口会：

1. 核对 APK、JADX JAR 的 SHA-256、JDK 17 以及所需 SDK／NDK 工具。
2. 从 Maven Central 下载约 78 KB 的 `org.json:json:20240303`，校验 SHA-256 后保存到 `standalone-relay/build-deps/`。这份库只用于电脑侧测试，不进入 APK。
3. 依次从输入 APK 生成 `official-ui/`、`official-osa/`、`official-account/` 和相应固定资源。
4. 结束时清理本次依赖准备临时目录，保留可复用的生成依赖。失败返回非零；错误校验值不以旧缓存掩盖。

版本与校验值见 [build-dependencies.json](../../standalone-relay/tools/build-dependencies.json)。测试不再默认借用维护者 Android Studio 插件中的 JAR。确需使用另一份测试 JSON 库时，可显式设置当前终端的 `JSON_JAR`；复现本次固定输入时保持该变量未设置。

## 4. 运行测试和生成 APK

依赖准备成功后，在同一个终端运行：

```powershell
python -X utf8 -B '.\standalone-relay\tools\reproduce_build.py' `
  --temporary-root 'D:\BuildTemp\oppo'
if ($LASTEXITCODE -ne 0) { throw '测试或构建失败，请保留错误日志核对' }
```

这是未修改源码的复现入口：先检查 Git checkout 干净，再记录源码起点，向正式 `build.ps1` 提供基线和复现记录，并执行完整 self／host／home 检查。不会跳过失败的测试或绕过签名验证。源码有未提交修改或未忽略的新文件时会拒绝；开发改动应走 [开发基线与变更记录流程](CHANGE_AND_TEST.md)。

需要单独运行主机测试时，也可以执行：

```powershell
python -X utf8 -B '.\standalone-relay\tests\run_tests.py'
```

构建会在仓库根目录生成 `oppo-notification-relay-v<版本>-debug.apk` 及对应 `.build.json`，签名验证成功后按现有规则递增本地 `version.txt`。再次使用复现入口之前，先核对构建造成的版本号变化，不要在有业务改动的工作区重新拍基线来绕过拒绝。

第一次会在本机生成 `debug.keystore`。保留它才能给自己的后续 APK 使用同一签名；它不进入 Git，也不要上传。你的调试签名通常与维护者安装包不同，不能直接覆盖不同签名的已有应用。本流程只生成 APK，不自动安装或操作任何手机。

## 5. 验收边界与常见错误

- `Official APK checksum mismatch`：输入不是固定版本／内容，先核对哈希。
- `Use lib/jadx-1.5.6-all.jar`：JADX 文件不匹配；不要拿其他版本 JAR 或整个 ZIP 作为参数。
- `Run tools/prepare_build.py first`：测试 JSON 库尚未生成，或运行测试的目录／环境不对。
- `Missing build tool`：根据报出的路径补齐相应 SDK／NDK／JDK 工具，不能用旧生成物代替。
- `Source checkout has changes`：复现入口只接受干净源码。先核对修改，或按开发变更流程使用原始基线；不要清空未知修改。

签名和包结构检查通过只能证明产物具备安装包结构，不等于真机业务功能重新验收。另一台实体电脑、不同 Windows／PowerShell 版本以及实际安装结果应另列；同机隔离构建不冒称这些已经通过。

本轮实际执行范围、失败原因和产物指纹见 [2026-11-29 验收记录](audits/CLEAN-BUILD-20261129.md)。

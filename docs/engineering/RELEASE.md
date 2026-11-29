# 签名、升级与版本交付

适用于维护者通过 GitHub 交付的 APK。自主／第三方材料边界沿用 [分发说明](../../DISTRIBUTION.md)，构建方式沿用 [新电脑构建](CLEAN_BUILD.md)。本规范不将历史安装包补认定为稳定版。

## 签名连续性

继续使用现有维护者签名，包名保持 `com.example.opponotificationrelay`。已经核对本地 `debug.keystore` 与 1.0.129 APK 的公有证书一致，SHA-256 为：

```text
ce46fdc9168f22ae63ab99c675d434dc0dcb20429d9fcb1cce88fabaf38524d4
```

固定值存于 [release-policy.json](../../standalone-relay/tools/release-policy.json)，不含私钥。证书历史名称为 Android Debug；本次不更换密钥，也不修改现有安装身份。Android 更新依赖包名、签名连续性及版本代码，不能靠更改文件名解决签名不兼容。[Android 更新要求](https://developer.android.com/google/play/app-updates)

维护者保管要求：

- 保留原密钥，并自行准备可恢复的离线加密备份；备份恢复后核对公有证书指纹。当前备份情况尚未验收。
- 密钥、口令和包含它们的备份不上传仓库、Release、日志或源码归档。现有 `*.keystore`／`*.jks` 忽略规则继续保留。
- 发布前必须通过固定证书检查。原密钥缺失时停止维护者发布；构建脚本自动生成的新本地调试密钥仅用于个人构建，不能接续维护者版本。
- 需要更换密钥时另行设计签名迁移；不得指引用户卸载或清数据来完成普通升级。[Android 签名说明](https://developer.android.com/studio/publish/app-signing)

## 版本与渠道

| 类型 | 约定 |
| --- | --- |
| 稳定版 | GitHub 普通 Release；声明范围的回归及真实覆盖升级验收通过，列出已知问题 |
| 测试版 | GitHub Pre-release；明确本轮待测内容和限制，同样核对源码、签名和版本 |
| 本地构建 | 不自动成为维护者版本；自行构建通常使用不同签名 |

稳定版和测试版使用同一包名及维护者签名，当前不支持并行安装。`versionCode` 必须高于此前已分发版本，包括测试版；使用现有 `version.txt` 和构建脚本的递增方式，不另建一套编号。历史文件名中的 `-debug.apk` 暂时保留，发布渠道以 Release 标记及校验报告为准。

`version.txt` 是下一构建版本；实际版本以 APK 和 `.build.json` 为准。构建清单保留原有 `version`、`apk`、`sha256`、`preflight`，并新增 `versionCode`、`sourceCommit`、`sourceDirty`、`signerSha256`、`preflightSha256`。脏工作区的本地构建必须如实记录，不能用于维护者正式交付。

## 从候选源码到交付

1. 完成当前变更的原始基线、变更记录及必要测试，把本次交付源码固定为提交；隔离其他未完成改动。未修改源码复现使用既有 `reproduce_build.py`，开发改动继续使用其原始基线。
2. 在干净候选源码和维护者原签名下构建。构建自动记录起始提交和工作区状态；构建后的自动版本递增不属于这个起始提交，不拿递增后的提交冒充 APK 源码。
3. 对候选 APK 执行下述校验，以此前已分发的最高版本 APK 为比较基准。历史比较包不要求具有新格式清单，候选包必须具有。
4. 完成下一节的真实升级和业务验收，记录版本、设备环境、结果和已知问题。测试版可以保留明确的功能待验项，不能省略签名和数据保留核对。
5. 需要发布时，从清单中的实际源码提交创建标签及源码归档；先准备 Draft Release，附件和说明核对完成后再公开。测试版选择 Pre-release。不得覆盖已有版本的附件或移动已发布标签，修订使用新版本。[GitHub Release 操作](https://docs.github.com/en/repositories/releasing-projects-on-github/managing-releases-in-a-repository)

发布前校验示例：

```powershell
python -X utf8 -B '.\standalone-relay\tools\release_check.py' `
  --apk '.\oppo-notification-relay-v<新版本>-debug.apk' `
  --previous-apk '.\oppo-notification-relay-v<此前最高版本>-debug.apk' `
  --channel preview `
  --out 'analysis\release-<新版本>\release.json'
if ($LASTEXITCODE -ne 0) { throw '发布前校验失败' }
```

稳定版使用 `--channel stable`。工具核对 APK 签名、包名、递增版本、构建清单哈希、干净源码记录及完整 self／host／home 门禁。它不上传、不创建标签，也不执行安装；成功字段为 `artifact_checks_passed`，`runtimeUpgrade` 仍为 `not_verified_by_this_tool`，真实验收按下一节另附记录。

历史 1.0.129 及此前复现验收 APK 的清单缺少部分新字段，不符合新发布校验要求。不要按当前 HEAD 补造它们的来源，应按新流程构建后续候选版本。

## 覆盖升级与数据保留

每次正式交付至少从此前最高分发版本覆盖升级一次，不卸载、不清数据。涉及存储格式变化时，还要覆盖受影响的旧结构；仅同版本重装不能证明迁移成功。

| 对象 | 升级前后核对 |
| --- | --- |
| 配置 | 转发应用选择、通知开关、防断连及同步模式保留 |
| 配对 | 已保存的目标设备与凭据仍可使用，能够认证；不要求用户重新配对或导入来掩盖丢失 |
| 健康记录 | 相同账号／设备／日期的既有记录、原始腕温与温差语义保留；核对数量／摘要结果，不把真实健康值贴入报告 |
| 账号归属 | 会话与数据仍属于原账号／设备，不显示其他身份的数据 |
| 升级后重启 | 应用重新启动后仍可读取上述状态；通知投递与必要健康读取按本版本范围实测 |

测试前确保有可恢复的一致性备份；本轮未新增通用备份功能。设备操作按实际授权执行，记录产物哈希、升级路径、结果及失败现象，不导出配对秘密或整个健康数据库来反馈问题。

## 回退与发布附件

同签名和高版本号只解决安装身份问题。数据库结构发生变化后，旧版未必能够读取；未验证兼容性时不建议强制降级。优先交付更高版本的修复包；需要恢复数据时使用匹配版本的一致性备份，并明确适用范围。卸载、清数据和强制降级都不是默认回退步骤。

每次 Release 至少附 APK、对应 `.build.json`、发布校验报告、对应提交的源码归档或固定链接，并在说明中列出变化、支持范围、升级验收、已知问题和回退限制。配套模板沿用 [分发说明](../../DISTRIBUTION.md)；不上传密钥、用户日志、数据库或完整官方安装包。

当前状态：发布工具的主机检查和构建清单区段验证单列；本轮不构建／发布新版 APK，不操作手机。真实旧版覆盖升级、数据保留和密钥备份恢复仍待验收，不据此将未完成的云同步或其他功能改为已完成。

本轮本地证据位于 `analysis/release-onboarding-20261129/`：`metadata-integration.json` 验证实际生产脚本区段（Git 干净／脏状态、真实 APK 证书和清单字段；属于格式区段测试，不是旧 APK 的源码证明），`legacy-rejection.json` 记录旧清单拒绝结果，`gate.json` 及 `checks/` 保存原始任务基线的完整门禁。密钥及历史 `.build.json` 保持原样。

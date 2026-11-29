# 无项目缓存构建验收（2026-11-29）

本机隔离验证通过：从公开源码和本次工具改动出发，在空生成目录准备依赖，运行完整 self／host／home，再由正式构建脚本生成 APK。另一台实体电脑、完整远端克隆及真机安装尚未执行。

使用步骤见 [新电脑构建说明](../CLEAN_BUILD.md)。本轮没有操作手机、官方账号、健康数据库或云服务器，没有把本地未完成的健康同步改动混入验收源码。

## 输入与隔离

| 项目 | 本次输入／状态 |
| --- | --- |
| 公开源码起点 | `4dd2cf2aeea77ae5d2215956c81791f950e029f0`，通过 Git archive 导出 |
| 最终隔离源码提交 | 本地验收仓库 `7bc4180bc8a4d4397de1b850091a9274fde4f38a`；仅叠加本次工具改动 |
| 初始不存在 | `official-ui/`、`official-osa/`、`official-account/`、`build-deps/`、`tests/build/`、`debug.keystore` |
| 通用工具 | 复用已安装的 JDK 17、Python 3.11、SDK Platform 35、Build Tools 36.0.0、NDK 29.0.14206865、JADX 1.5.6；未复制项目依赖缓存 |
| 官方 APK SHA-256 | `d8163ec849de6ee121171d1d1312b05f1500c8d4ec225c19f949042ae185aeaf` |
| JSON | Maven Central 的 `org.json:json:20240303`，重新下载并校验；未设置 `JSON_JAR`，未使用 Android Studio 缓存 |
| 临时目录 | 本任务独立的 D 盘英文路径，子进程 TEMP／TMP 指向该目录 |

隔离仓库的本地提交用于标识验收源码，不是 GitHub 上的提交；源码指纹、起点、工具副本和构建门禁保存在本地证据目录。公开后的文档补记不影响此次 APK 的业务源码。

## 修复和验证

| 检查 | 结果 |
| --- | --- |
| 统一依赖准备入口 | 完整执行通过，UI／OSA／账号依赖均从指定 APK 重新生成 |
| 账号清单失败 | 实际集合与固定集合均为 1,533 个类，仅排序不同；对预期清单排序后比较，继续拒绝增加、缺失和重复项 |
| 账号生成结果 | DEX SHA-256 仍为固定值 `8a2d5afe5cdf4790375d701adb5a66ffa20a085746b95f12f7d9e529b3517035` |
| 工具测试 | 7 项通过；覆盖缺少 JDK／SDK、带空格路径、JSON 错误下载／损坏文件、脏源码拒绝复现、账号清单乱序通过及增删拒绝 |
| 错误官方 APK | 实际输入旧 APK 时返回非零，没有使用旧提取物掩盖失败 |
| Windows Git 长路径 | 默认配置失败；仅设置隔离仓库 `core.longpaths=true` 后，275 字符绝对路径文件检出成功，字节一致 |
| 首次签名日志 | keytool 显式使用 UTF-8；实际生成一次测试签名，严格 UTF-8 解码和中文回读通过 |
| 隔离源码完整门禁 | self／host／home 全部退出 0 |
| 正式构建 | `reproduce_build.py` 检查干净源码，向原 `build.ps1` 提供基线和记录；构建退出 0 |
| APK 校验 | apksigner、16 KB 对齐、包名／版本及必需文件检查通过；测试 JSON 与签名文件未进入 APK |
| 当前开发工作区门禁 | 使用任务开始前 `analysis/clean-build-20261129/before.json`，与隔离源码验收分开记录 |

本次采用自审，没有独立评审者。构建仍存在原有 Java 过时 API／unchecked 警告，未为消除警告改动业务代码。

## 产物与证据

验收 APK：`analysis/clean-build-20261129/reproduction/oppo-notification-relay-v1.0.130-debug.apk`，49,440,941 字节。

SHA-256：

```text
afe891e267bb65ff399b4e557a3816ae28d609dfd9eb995b7ce1c7a01773145e
```

这是使用本次新建调试签名的复现验收产物，未发布为正式更新，也未安装到手机。主项目现有 APK、签名和下一版本号未被这次隔离构建覆盖。

详细证据均在本地忽略目录 `analysis/clean-build-20261129/`，不向 Git 提交 APK、密钥或完整日志：

- `result.json`、`isolation.json`、`longpath.json`：验收结论与隔离／检出记录。
- `reproduction/prepare-final.log`、`build-final.log`：最终完整入口输出。
- `reproduction/build-preflight/3782510245f24bd9b86fb1eebbffd6cf/`：对应此次 APK 的门禁与各组日志。
- `reproduction/source-reproduction/`、`tooling-source/`、依赖 manifest、APK `.build.json`：源码和产物对应证据；原清单中的临时绝对路径对应本目录保存的副本。
- `reproduction/signature.log`、`alignment.log`、`package.log`：额外包检查；本机新调试签名仅在本地保留。
- `gate.json`：当前开发工作区的最终门禁；包含历史未提交代码，不能拿它替代上述公开源码隔离验收。

后续另一台电脑应从 GitHub 克隆后按构建说明操作，再单独记录系统／工具版本、退出码和产物哈希。不同调试签名及打包时间会影响 APK 字节，不要求不同电脑 APK 哈希相同。

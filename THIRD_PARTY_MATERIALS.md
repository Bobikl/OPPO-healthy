# 第三方材料与许可范围

核对日期：2026-11-29。本文提供来源和当前核对状态，不是第三方授权书，也不表示所有依赖已完成许可兼容性审查。

本项目当前提供包含自主实现与第三方提取组件的完整实现。自主部分的 [非商业源码可见许可证](LICENSE.md) 不适用于下列官方提取材料和第三方独立组件。完整分发的选择不改变各材料原有权利。

## 来源与进入成品的方式

主要适配来源：官方健康 `6.6.7_097c6ef_260803`，源 APK SHA-256：

```text
d8163ec849de6ee121171d1d1312b05f1500c8d4ec225c19f949042ae185aeaf
```

| 材料 | 仓库／生成位置 | 是否进入现有成品 | 当前状态 |
| --- | --- | --- | --- |
| 官方反编译代码、原始 DEX、提取库及研究资源 | [official-app](official-app/README.md) | 该目录本身不作为整目录打包输入；下列构建流程另行提取运行依赖 | 来源有记录；旧资料部分版本不明；逐材料分发依据待核实 |
| 官方 UI 运行时、Compose／COUI／图表相关闭包和资源 | `standalone-relay/official-ui/`，由 `prepare_official_ui.py` 生成 | 是，写入 DEX 和 `assets/official-ui-resources.apk` | 哈希固定；闭包中自有／开源组件的逐项许可待核对 |
| 官方账号运行闭包及 SQLCipher 原生库 | `standalone-relay/official-account/`，由 `prepare_official_account.py` 生成 | 是，写入 DEX 和 `lib/arm64-v8a/libsqlcipher.so` | 来源固定；账号专有部分和内含开源库的版本、修改及许可待逐项核对 |
| 官方睡眠算法 JNI、数据类、OSA 原生库 | `standalone-relay/official-osa/`，由 `prepare_official_osa.py` 生成 | 是，写入 DEX、`liblibOsahsSDK.so`、`libOSALib.so` | 来源和哈希固定；分发依据待核实 |
| 账号页面的固定配置／动画资源 | 账号准备脚本写入 `app/src/main/assets/` 的 `open_req_feq_config.json`、四个 `nx_no_*` JSON | 是，作为资源打包 | 来自源 APK，不作为本项目原创资源重新许可 |
| Kotlin、AndroidX 及其他运行库等独立开源组件 | 原始依赖闭包及其公开上游 | 具体以运行类清单和实际 APK 为准 | 不能将整个闭包统一认定为厂商专有；也不能在尚未核实版本／修改／原声明时宣称完成 NOTICE 或源码义务 |
| 编译期 API 签名桩 | 各 `compile-only-api.jar` | 构建脚本明确不作为运行时打包 | 根据源 APK 生成，来源单列；不因为编译期使用而宣称其版权状态已核实 |

构建输入及验证元数据见 [UI pin](standalone-relay/tools/ui-source.json)、[账号 pin](standalone-relay/tools/account-source.json)、[OSA pin](standalone-relay/tools/osa-source.json)。静态研究二进制的路径、大小和哈希见 [材料清单](docs/engineering/audits/publication-materials-20261129.json)。哈希验证证明输入／产物的一致性，不证明已经取得分发许可。

## 许可适用顺序

1. 本项目有权许可且按 [LICENSE.md](LICENSE.md) 提供的原创部分，适用该非商业源码可见许可证。
2. 第三方已明确许可的材料继续适用原许可。不得删除原署名、LICENSE、NOTICE 或源码提供要求，也不得用本项目的非商业限制覆盖其自身授权。
3. 官方提取或来源待查的材料，不因被提交、打包或提供下载而获得本项目授予的使用或再分发权。本项目目前未建立所有这类材料的分发依据。
4. 将本项目受限许可部分与 GPL、LGPL 或其他依赖组合分发时，还需按实际组件和结合方式核对兼容条件。目录分开、改成插件或添加免责声明不自动解决这些条件。

因此，本仓库和现有混合 APK 不能整体标为 MIT、Apache、GPL 或“全部原创”。其完整的可维护源码指本项目实现源码；官方研究输出是反编译材料，不是已取得的官方原始开发工程。

## 本地数据与第三方软件材料的区别

原始官方完整安装包、本地签名密钥、真实配对凭据、账号令牌、健康数据库、通知正文、用户录音、运行日志和截图不属于应随源码归档或 Release 附件分发的材料。依赖生成过程不要求开发者公开这些个人数据。

后续按组件核实来源、许可文本及实际改动，再补充精确的第三方署名文件。本文不以未知版本猜写许可证，也不将尚未核实的内容标记为“已合规”。

## 新电脑构建的测试依赖

`org.json:json:20240303` 从 Maven Central 取得，原始 POM 声明为 Public Domain；版本、URL 和 SHA-256 记录在 [构建依赖清单](standalone-relay/tools/build-dependencies.json)。准备工具下载并校验该 JAR，仅供电脑侧测试，不加入最终 APK。它与从官方 APK 提取的 Android 运行时组件分开处理。[原始 POM](https://repo.maven.apache.org/maven2/org/json/json/20240303/json-20240303.pom)

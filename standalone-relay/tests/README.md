# 测试入口与适用范围

- `test_health_recovery.py`：实际本地恢复和维护所有者、真实 SQLite，覆盖备份核对失败、身份不符、应用前损坏、删除重试、忙碌拒绝及配对／外部文件保留；Android 启动与目录提供者使用平台桩，真机恢复／删除另验。

- `run_tests.py`：当前实际纯 Java 协议、策略、状态与文件检查。不能代替 Android 服务、数据库或真实设备验收。
- `run_health_home_tests.py`：实际管理器加隔离 Android/存储边界与 SQLite 查询检查；不读取真实健康数据库。
- `run_defensive_tests.py`：由 `run_tests.py` 调用，直接执行资源 API 分支、归属失败后的原包保留、云重试、服务回执、Cookie 清理和 OSA 读取的生产方法；平台边界使用隔离桩，不代表真机验收。JSON 默认使用 `tools/prepare_build.py` 下载校验的 `build-deps/json-20240303.jar`，也可显式指定 `JSON_JAR`；无需 Android Studio，不打包进应用。
- `test_build_environment.py`：由主机入口调用，检查缺失 JDK／SDK、带空格工具路径、JSON 校验失败不发布错误文件，以及脏源码拒绝复现；不操作手机或真实数据。新电脑步骤见 [干净构建](../../docs/engineering/CLEAN_BUILD.md)。
- `test_release_check.py`：由主机入口调用，检查发布产物与签名／包名／版本／源码记录／门禁一致性；坏清单、脏源码、不可升级版本及失败门禁被拒绝，失败不生成发布报告。使用合成文件，不代替真机覆盖升级；见 [发布规范](../../docs/engineering/RELEASE.md)。
- `test_health_export.py`：编译实际导出类，执行生产 IO／快照清理逻辑；合成 SQLite 验证字段、结构、触发器、计数、凭据残留与事务回滚，覆盖取消、写入／关闭错误、回读损坏和 UTF-8。SQLite 使用主机适配器，未代替 Android SQLCipher／SAF 真机验收；见 [第六项审查](../../docs/engineering/audits/09-data-integrity-recovery.md)。
- `test_private_storage.py`：实际缓存／账号文件类与真实 AES-GCM，覆盖旧缓存迁移、写入／清理失败、篡改、缺钥、目标不符及旧账号格式；Keystore 和 AtomicFile 使用主机平台桩，不代替真实设备密钥及认证验收。
- `test_quality_gate.py`：本地范围、记录、编码、失败退出、构建必需检查及检查中源码变化的反例。
- `verify_v106.py`、`verify_v108.py`、`verify_v109.py`：仅针对历史 1.0.6、1.0.8、1.0.9 的源码/旧 APK 检查，必须显式传 `--historical`，禁止优化模式；不作为当前交付验收。旧产物或源码不匹配时失败是正常保护，不应删除断言使之通过。
- `*Instrumentation.java`：Android 专用探针，范围各异，部分需要设备、真实连接或可写隔离库。运行前逐个审查其副作用、目标版本及输出；不可批量安装/执行后把它们全部算作通过。

当前构建须传本任务 `-Baseline`、`-ChangeRecord`；构建入口强制执行 self/host/home 三组本地检查。成功构建产生 APK 及 `.build.json` 清单，其中保存版本、APK 哈希和本次 preflight 证据路径。真实运行验收单列，不以打包成功替代。

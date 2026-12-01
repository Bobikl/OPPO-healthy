# 0009：配对缓存认证加密与公共私有文件

2026-12-01。处理 PRIV-001，不改变手表长期密钥或官方配对资料。账号会话已有认证加密，将相同的 AES-GCM／AtomicFile 封装放入 PrivateJsonFile；会话和配置保留原 alias、AAD、版本字节、12 字节 IV 与密文排列，原调用者继续负责账号验证和锁。

配对缓存使用独立 alias `oaf_pairing_credentials_v1`、AAD `oppo-relay/pairing/v1` 和 NoBackup 目录文件。PairingCredentialStore 是唯一读写所有者；RelayConfig 保留读取接口，并给现有官方导入与隔离测试提供统一保存入口。蓝牙认证、健康数据归属及验证标记继续校验相同 MAC 和核心字节。

首次读取旧缓存时，先验证格式和当前目标，再写入密文、重新解密核对身份，最后移除旧 SharedPreferences 明文字段。加密／校验失败不删原材料。旧字段清理失败时保留可用密文并显示“清理未完成”，后续读取重试清理；不能标为已完成迁移。文件已存在后，缺钥、篡改或解密失败不回退到明文，不自动生成替代配对材料。

明确重新读取官方凭据时先撤销旧鉴权标记；文件写入失败保留旧密文并尝试恢复旧标记。新密文写完后即使后续校验暂不可用，也不恢复旧验证状态；须实际认证才能重新标记。失败提示不再笼统声称缓存完全未改动。手表认证密钥原值保持不变，Keystore 只管理本地加密封装密钥。

设置页每两秒读取状态的入口改为后台、单任务查询，页面仅取最近状态；KeyStore 和文件解密不在 UI 刷新中执行。状态查询与密文读写使用不同短锁，界面不等待后台文件锁。

| 消费者 | 保留与验证 |
| --- | --- |
| HealthAccountStore 会话／配置 | 旧字节格式及 alias／AAD 保持，真实 JCE 验证旧封装兼容、错误 AAD 拒绝、AtomicFile 备份恢复 |
| RelayConfig → 蓝牙与健康归属 | 接口不变，格式／MAC／核心字节校验不放宽；新导入重置鉴权标记 |
| 诊断状态 | 后台查询，加密未就绪和旧缓存清理失败明确呈现，不删除缓存或记录秘密 |
| CloudUploadProbe | 通过统一保存方法准备合成凭据，不再直接注入已弃用明文字段 |

回退旧应用前需在旧版使用原有官方只读导入重建缓存；不为兼容旧版自动保留或导出明文。Android Keystore／AtomicFile 的真机行为和真实认证另验，用户本轮暂缓该验收；主机以合成平台提供者和真实 AES-GCM 检查迁移、篡改、缺钥、读写／清理失败及旧会话兼容。参见 [Keystore](https://developer.android.com/privacy-and-security/keystore) 和 [AtomicFile](https://developer.android.com/reference/android/util/AtomicFile)。

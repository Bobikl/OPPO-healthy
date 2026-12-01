# 工程规范入口

版本：1；生效日期：2026-10-24。适用于本项目新增变更和对既有问题的渐进整改。

| 文件 | 作用 |
| --- | --- |
| [开发规则](DEVELOPMENT.md) | 需求、缺陷、变更边界、可维护性及需求异议 |
| [架构与契约](ARCHITECTURE.md) | 当前实现、逻辑职责、数据与生命周期约束 |
| [变更与验证](CHANGE_AND_TEST.md) | 从基线到交付的检查、证据和命令 |
| [决策 0001](decisions/0001-incremental-governance.md) | 为什么渐进治理、如何与既有迁移设计衔接 |
| [决策 0002](decisions/0002-bounded-remediation.md) | 本轮修复、审查更正、兼容与暂缓边界 |
| [决策 0003](decisions/0003-cached-summary-and-chart-host.md) | 本地汇总就绪、腕温读取范围及图表宿主复用 |
| [决策 0004](decisions/0004-mental-partial-confirmation.md) | 身心日汇总部分确认、HRV 保留与后续修订 |
| [腕温连点验收](audits/WRIST-BURST-20261024.md) | 1.0.119 触摸、日期/曲线、部分快照与回归证据 |
| [本轮修复记录](changes/20261024-remediation.json) | 各批目标、范围、验收和剩余项目 |
| [变更模板](change-template.json) | 每批变更的范围、影响、验收与待验证项 |
| [本次变更](changes/20261024-engineering-baseline.json) | 规范和质量门禁建立的具体记录 |
| [领域审查计划](AUDIT_PLAN.md) | 分批审查边界、完成标准和进度 |
| [问题台账](audits/FINDINGS.md) | 有稳定编号的事实、整改与验证状态 |
| [开源与第三方材料边界](audits/08-publication-boundary.md) | 逆向重实现案例、材料清单、源码／APK／历史处置建议与待确认许可 |
| [当前源码与 APK 分发路线](../../DISTRIBUTION.md) | 维护者选定的完整实现分发、非商业源码可见许可及第三方核对状态 |
| [签名、升级与版本交付](RELEASE.md) | 既有签名延续、发布前校验、稳定／测试版及真实升级验收 |
| [隐私](../../PRIVACY.md)、[贡献](../../CONTRIBUTING.md)与[安全反馈](../../SECURITY.md) | 用户数据去向、保管与最小反馈材料，以及贡献边界 |
| [数据完整性与恢复](audits/09-data-integrity-recovery.md) | 第六项分项现状、官方本机导出及尚未完成的恢复边界 |
| [决策 0008](decisions/0008-official-health-export.md) | 独立导出所有者、凭据清理、目录权限及完成清单 |
| [决策 0009](decisions/0009-private-credential-storage.md) | 配对缓存加密迁移、账号文件兼容及失败处理 |
| [决策 0010](decisions/0010-local-health-recovery.md) | 独立版本地备份恢复、删除、启动维护与同步隔离 |
| [通信与安全反馈整改](audits/10-privacy-network-inventory.md) | 自主／第三方网络入口、静态清单、动态待验及私密报告开关 |
| [领域 02—07](AUDIT_PLAN.md) | 存储、同步、连接、设置、分析与依赖关键边界的首轮审查 |
| [资料来源](SOURCES.md) | 公开工程资料与本项目采用方式 |

`AGENTS.md` 是执行入口；上述文件是项目规范。现有代码与规范不符时登记遗留问题，禁止扩大新的违反；不要把“已有这种写法”视为继续复制的依据。

历史版本说明、`analysis/` 下证据、根目录旧状态记录和 01—05 设计文档保留其时间/版本范围。现有三层迁移设计是目标方案，当前运行实现主要仍为 Java/Android 原生和复用的官方 View/Compose 控件。没有完成迁移前，不用目标设计描述当前实现。

事实来源顺序：本次源码与受控实测 → 对应基线的测试/产物记录 → 标明版本的历史材料。设计文档只能证明设计意图。本规范建立时的交付基线为 1.0.114；后续实际交付以 APK 的 `.build.json` 和安装验收为准。`standalone-relay/version.txt` 保存下一次构建号，不能据此判断已安装版本。

规范变更也需记录原因、影响与验证。所有规则按风险使用，不追求文件数量、测试数量、抽象层数或某种框架本身；目标是可解释、可回归、可维护的行为。

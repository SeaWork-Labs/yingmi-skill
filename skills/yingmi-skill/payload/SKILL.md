---
name: yingmi-skill
display_name: 盈米基金Skills
display_name_en: Yingmi Fund Skills
description: 基于盈米基金连接器，当用户提出基金查询与深度分析、基金比较、条件选基与债基排雷、投顾策略穿透、基金组合诊断与回测、市场行情解读与早报复盘、家庭财务体检与四笔钱规划、大类资产配置方案、客户备访洞察、产品费率规则与异议沟通、投顾内容创作与多渠道改写，或要求生成金融分析 HTML/PDF 报告时使用。
description_zh: 基于盈米基金连接器，提供家庭财富规划、基金投研、投顾策略分析、组合诊断与资产配置等专业能力，输出可追溯、可复核的投顾分析与报告
description_en: Powered by Yingmi Fund Connector, covering fund due diligence, screening, strategy look-through, portfolio diagnosis, 4-bucket wealth planning, asset allocation, market briefs, and visual report generation.
category: finance
version: 0.2.0
author: 盈米基金
---

# 盈米开放平台全场景投顾技能套件（盈米基金Skills v0.2.0）

本技能是由盈米基金研发、基于盈米基金连接器（`yingmi-mcp`）的买方投顾与财富管理全场景能力套件，内置主意图路由、10 大专业分析模块与共享高保真报告引擎（支持交付结构化 Markdown、离线交互式 HTML 与标准 A4 PDF 报告）。

## 路由原则

1. **一个明确主意图选择一个主模块。** 相关领域作为证据或下游需求时，在满足转交条件后再加载。
2. **先完成会改变下游结论的工作。** 例如先确认家庭目标，再做资产配置；先做市场研究，再做渠道改写。
3. **多模块任务复用已核验事实。** 下游继承同一对象、区间、指标、数据日期、口径与局限。
4. **以进入条件和转交条件判定路由。** “报告、分析、规划、话术”等泛词结合对象、任务和交付目的判断。
5. **能力缺口透明呈现。** 实时金融查询依赖目标环境已接入并授权的盈米 MCP 连接器（`yingmi-mcp`）；个人数据能力缺失或未授权时，不得用公开产品数据冒充个人持仓数据。

## 十大专业模块快速路由

确定主意图后，读取对应模块的工作流定义、方法论参考与输出规范完成任务：

| 主意图与触发场景 | 对应专业模块入口 | 核心能力覆盖 |
|---|---|---|
| **基金深度分析**：已知单只或多只基金名称/代码，查业绩、回撤、经理、持仓或同口径对比 | [@references/fund-analysis-workflow.md](references/fund-analysis-workflow.md) | 身份核验、阶段业绩排名、日频净值与回撤、经理画像、股票 Brinson / 债券 Campisi 归因 |
| **条件选基排雷**：按类型、收益回撤、规模费率、持仓风格、信用评级或券种寻找基金 | [@references/fund-screener-workflow.md](references/fund-screener-workflow.md) | 自然语言转量化筛选口径、热门基金发现、债基净值跳水排雷、申赎限额核查 |
| **投顾策略研究**：已知公开投顾策略名称/代码，查表现、风险、资产穿透、持仓或策略对比 | [@references/strategy-analysis-workflow.md](references/strategy-analysis-workflow.md) | 策略定位、风险等级与建议持有期、六大类资产穿透、成分基金拆解、蒙特卡洛模拟 |
| **持仓组合诊断**：提供两只及以上基金及金额/权重，诊断搭配合理性、重叠度与回测表现 | [@references/portfolio-analysis-workflow.md](references/portfolio-analysis-workflow.md) | 穿透式大类资产检查、基金相关性矩阵、隐性赛道集中度识别、历史回测与前瞻模拟 |
| **市场行情与早报**：询问今日市场涨跌原因、指数表现、市场温度、热点事件或生成市场早报 | [@references/market-analysis-workflow.md](references/market-analysis-workflow.md) | 收盘行情、盈米市场估值温度计、实时财经资讯、AI 快讯解读、基金经理具名观点汇总 |
| **家庭财富规划**：梳理家庭收支与资产负债、财务体检、教育/养老目标精算、四笔钱统筹 | [@references/family-wealth-planning-workflow.md](references/family-wealth-planning-workflow.md) | 7 项财务健康指标体检、教育/养老/置业复利与通胀测算（`scripts/goal_math.py`）、四笔钱与全周期现金流 |
| **顾问资产配置**：目标、金额、期限与最大回撤约束明确后，生成大类资产与基金配置方案书 | [@references/advisor-allocation-workflow.md](references/advisor-allocation-workflow.md) | 投资三性驱动配置模型、多目标分桶与汇总视图、复合基金方案落地、回测与交易规则核验 |
| **顾问客户洞察**：基于客户主动提供或授权脱敏的纪要/问卷，生成会前备访简报与服务分群 | [@references/advisor-client-insights-workflow.md](references/advisor-client-insights-workflow.md) | 事实与待确认假设四层分离、会前备访提纲、客户认知校准、透明规则服务优先级分群 |
| **产品沟通与异议**：围绕具体基金或策略，核验费率规则、生成一页纸产品说明卡与客户 FAQ | [@references/advisor-product-communication-workflow.md](references/advisor-product-communication-workflow.md) | 申赎费率阶梯、限额、T+N 确认到账、分红拆分核验、专业术语转译与高频异议合规应答 |
| **投顾内容工作室**：围绕市场、基金、策略或投教主题进行选题策划、长文创作与多渠道改写 | [@references/advisor-content-studio-workflow.md](references/advisor-content-studio-workflow.md) | 财经热榜选题、市场评论、投教科普、波动陪伴信，一键同源改写为公众号/企微/朋友圈/口播稿 |

遇到意图重叠或需要查看完整进入条件与转交条件时，读取 [@references/skill-routing.md](references/skill-routing.md)。

## 复合任务编排

将跨领域任务拆成可独立验收的阶段，每阶段进入一个主模块；满足转交条件后将结构化交接物传给下游。常见复合链路：

- **家庭全案规划**：`family-wealth-planning`（财务体检与四笔钱目标定额） → `advisor-allocation`（大类配置与基金落地） → `advisor-product-communication`（产品说明卡与沟通话术）
- **投研转内容生产**：`market-analysis` / `fund-analysis`（核验事实底稿） → `advisor-content-studio`（多渠道成稿改写）
- **存量客户检视**：`advisor-client-insights`（客户目标与约束梳理） → `portfolio-analysis`（现有持仓穿透诊断） → `advisor-allocation`（偏离复核与调整方向）
- **选基到建仓测试**：`fund-screener`（建立候选池） → `fund-analysis`（核心标的深度尽调） → `portfolio-analysis`（相关性与组合回测）

具体编排顺序、交接物和停止条件见 [@references/orchestration-patterns.md](references/orchestration-patterns.md)。

## 共同合规边界

- 授权失败、参数错误和空结果按各自状态处理，不可相互替代；严禁编造净值、收益率、费率、持仓或基金经理履历；
- 公开市场事实、产品事实、具名观点、模型推断、模拟结果和个人信息分层呈现；
- 技能输出仅供研究参考或顾问复核讨论，不自动构成正式适当性审批、收益承诺、买卖指令或外部触达授权；
- 处理个人数据、工具异常、适当性或公共能力缺口时，必须遵守 [@references/capability-boundaries.md](references/capability-boundaries.md)。

## 共享视觉与报告交付（MD / HTML / PDF）

交付格式按场景与用户要求选择：
- **Markdown**：快速问答、单点指标核验、短评与话术草稿；
- **HTML 交互式报告**：多基金同口径对比、复杂组合穿透诊断、家庭多目标财富规划与完整策略研究；
- **标准 A4 PDF 报告**：正式客户交付方案书、投研深度报告归档与打印。

生成 HTML/PDF 报告时，统一遵循共享报告规范：
- 交付流程与命令：[@references/reporting-delivery.md](references/reporting-delivery.md)
- 视觉与品牌规范：[@references/reporting-design-system.md](references/reporting-design-system.md)（默认品牌 `yingmi`，严禁手写篡改 Logo 宽高）
- 报告数据契约（Schema 1.3）：[@references/reporting-report-data.md](references/reporting-report-data.md)
- 客户稿编辑与合规声明规范：[@references/reporting-editorial.md](references/reporting-editorial.md)
- 构建与导出脚本：`scripts/build_report.py`、`scripts/validate_report.py`、`scripts/export_pdf.mjs`

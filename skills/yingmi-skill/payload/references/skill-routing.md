# Skill 路由与消歧

## 一、完整能力表

| Skill | 进入条件 | 转交条件 | 典型下游 |
|---|---|---|---|
| `fund-analysis` | 已明确基金名称/代码，需要了解、研究、比较、经理、风险、风格或归因 | 形成已核验基金结论后，按组合分析、产品沟通或内容改写目的转交 | `portfolio-analysis`、`advisor-product-communication`、`advisor-content-studio` |
| `fund-screener` | 从公开基金池按条件寻找、排序、推荐候选或排雷 | 形成满足硬约束的短名单后，按深度研究或搭配分析目的转交 | `fund-analysis`、`portfolio-analysis` |
| `strategy-analysis` | 已明确公开投顾策略，分析定位、业绩、风险、持仓、机制或比较已知候选 | 形成产品层事实与适用条件后，按配置、沟通或内容目的转交 | `advisor-allocation`、`advisor-product-communication`、`advisor-content-studio` |
| `portfolio-analysis` | 用户给出两只以上基金及金额/权重，或六大类资产权重 | 形成结构、风险与改善方向后，且目标约束完整时转交配置 | `advisor-allocation` |
| `market-analysis` | 需要查清公开市场事实、涨跌原因、行业主题、观点或市场简报 | 形成带日期、来源和不确定性的研究底稿后转交渠道改写 | `advisor-content-studio` |
| `family-wealth-planning` | 家庭收支、资产负债、应急金、保障、目标、四笔钱和长期现金流 | 目标、金额、期限、流动性和风险约束明确后转交配置 | `advisor-allocation` |
| `advisor-allocation` | 已明确目标、金额、期限、流动性和风险约束，需要资产配置及实施权重 | 配置结构与实施载体明确后，按具体产品沟通目的转交 | `advisor-product-communication` |
| `advisor-client-insights` | 使用客户主动提供或已授权资料做单客洞察、备访、服务需求分群 | 形成经授权、有来源日期且与当前任务必要的数据后，按分析目标转交 | `portfolio-analysis`、`family-wealth-planning`、`advisor-allocation` |
| `advisor-product-communication` | 已明确具体基金/策略，需要事实问答、客户说明、FAQ、异议处理或同口径比较 | 形成已核验产品口径后，按长篇或多渠道内容目的转交 | `advisor-content-studio` |
| `advisor-content-studio` | 已有核验底稿，需要选题、成稿、通用话术、投教或渠道改写 | 完成目标渠道内容即结束；新增事实研究时转回对应研究 Skill | 对应研究 Skill |

## 二、关键消歧

### 市场分析 vs 内容工作室

- “今天市场为什么跌、做一份有依据的早报” → `market-analysis`；
- “把这份市场分析改成企微/公众号/口播” → `advisor-content-studio`；
- 同时要求研究和发布 → 先 `market-analysis` 形成事实底稿，再由内容工作室改写。

### 产品沟通 vs 内容工作室

- 出现明确基金/策略，问题是费率、交易规则、风险、产品亮点、FAQ、客户异议 → `advisor-product-communication`；
- 已有产品底稿，只需要长文、视频、演讲或多渠道复用 → `advisor-content-studio`。

### 策略分析 vs 资产配置

- 比较已知策略的定位、风险、期限、资产结构和机制 → `strategy-analysis`；
- 决定客户哪笔钱放在哪类资产、配置多少、用什么载体落地 → `advisor-allocation`。

### 家庭规划 vs 资产配置

- 目标、收支、负债、应急储备和长期现金流尚未梳理 → `family-wealth-planning`；
- 目标、金额、期限、流动性和风险约束已经明确 → `advisor-allocation`。

### 基金分析 vs 基金筛选

- 对象先于问题：用户已经指明基金 → `fund-analysis`；
- 条件先于对象：用户希望从基金池找候选 → `fund-screener`。

### 客户洞察 vs 组合分析

- 目标是理解客户资料、准备沟通和安排服务优先级 → `advisor-client-insights`；
- 目标是分析一组已给基金的结构、风险、回测和改善方向 → `portfolio-analysis`。

## 三、受限请求的进入条件

遇到个人账户、交易、资金流或 CRM 请求时，先检查当前环境是否已经挂载对应能力并完成授权：

1. 已挂载且授权范围覆盖任务时，只读取完成当前任务所需的数据；
2. 能力缺失或未授权时，说明边界，并可使用用户主动提供且完成必要脱敏的数据；
3. 不得用公开基金或策略数据替代个人账户事实；
4. 不得转向一个未安装或不存在的 Skill 名称。

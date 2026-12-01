# 工具路由

只调用支持当前配置阶段的工具。工具注册说明不等于完整返回 Schema，最终字段以本次实际返回为准。

## 大类资产方案

### `GetAssetAllocationPlan`

至少传以下一个字段。若当前运行时 Schema 未声明 `required` / `anyOf`，调用前仍由本 Skill 完成这项检查；空对象通过 Schema 解析不代表业务入参完整：

| 字段 | 口径 |
|---|---|
| `expectedInvestTime` | `spare` / `oneYear` / `oneToThree` / `threeToFive` / `overFive` |
| `expectedDrawdown` | 小数，例如 0.10 表示 10%；必须来自用户确认或有效规划结论 |
| `expectedAnnualizedReturnRate` | 小数；只有与期限、风险约束一致时才传 |

使用规则：

- 接口最低字段要求不等于业务准入条件；先满足 SKILL.md 的客户输入要求，不因一个字段即可调用而跳过采集。
- 每个目标/资金桶单独调用，避免不同期限混入同一方案。
- 期限和风险是约束；收益目标是愿望。三者冲突时不反复调参数寻找“更好看”的方案。
- 记录返回的 `assetPlanId` 和六大类权重；权重缺失或合计异常时先说明，不自行归一化掩盖问题。

### `GetCompositeModel`

- 入参：`assetPlanId`，必须来自本次 `GetAssetAllocationPlan` 返回。
- 用途：查看大类资产方案对应的具体基金与比例。
- 该结果是模型实现，不代表客户已持有、已开户、已下单或基金当前可交易。
- 不把 `assetPlanId` 当作策略代码，也不用策略详情工具查询它。
- 模型与目标明显不一致时，先核对方案 ID、数据时点、权重分母和资产分类/穿透口径。未查清前暂停该模型实施结论，保留原始结果供顾问复核，不擅自重配。

## 方案评估与情景

| 工具 | 入参 | 使用场景 | 注意事项 |
|---|---|---|---|
| `AnalyzeInvestmentPerformance` | 总可投资额、中短期/中长期方案金额与年化假设，可选期望回报 | 两段式方案金额与收益假设的可行性复核 | 年化采用客户确认或可追溯的规划假设；接口默认 4% 仅是技术缺省值，不得作为客户假设 |
| `MonteCarloSimulate` | 六大类权重、周期、频率、模拟次数 | 用户明确要概率分布或压力情景 | 权重合计为 1；最少 1000 次；披露模型假设，不能称为成功概率承诺 |
| `AnalyzePortfolioRisk` | `holdings[]`：基金代码和权重 | 已经形成具体基金篮子后的组合风险 | 不能只凭大类权重调用；结果用于风险复核而非适当性替代 |
| `GetFundsBackTest` | `fundList[]`：只传基金代码和金额，不传 `fundName` | 基金篮子的历史回测 | 历史区间和样本限制必须可见；不代表未来 |
| `GetFundsCorrelation` | `fundList[]`：每项仅含 `fundCode` | 检查底层基金重叠和相关性 | 不是字符串数组，也不传金额；高相关不一定错误，要结合每只基金角色解释 |

最大回撤、波动和夏普等组合指标应来自组合级工具或透明的净值计算。禁止按子方案权重简单加权最大回撤。

回测使用指数或估算序列补齐时说明覆盖区间与影响，不能作为真实账户历史或已确认风险上限。模拟频率、步数与返回指标定义须支持所解释的风险；一年仅一个年度步长不足以描述年内回撤路径，未核实内部路径口径时不输出年内最大回撤。目标结构模拟和实施篮子回测不能互相证明。

## 基金实施核对

| 工具 | 使用场景 | 关键规则 |
|---|---|---|
| `BatchGetFundsDetail` | 核对复合模型或顾问候选基金的名称、类型、风险、申购/认购状态和交易限制 | 单次最多 20 只；`canAllot` 是申购、`canSubscribe` 是认购，不得混用 |
| `GetBatchFundPerformance` | 顾问需要候选基金同区间业绩证据 | 只比较实际返回的共同口径；深度分析转 `fund-analysis` |
| `GuessFundCode` | 顾问只给模糊名称 | 多候选时请确认，不擅自选取 |
| `BatchGetFundTradeLimit` | 候选进入实施表前批量初筛申购、认购、赎回、转换状态及起购/定投门槛 | 入参 `fundCodes[]`，单次最多 20 只；认购不可用不等于申购不可用 |
| `BatchGetFundTradeRules` | 已明确操作类型和预计实施时间后，核对金额上下限、确认/到账/收益日期和费率规则 | 入参 `fundCodes[]`、`op`，可选 `txnTime`；`op` 仅为 `subscribe` / `allot` / `redeem` / `convert`，尽量提供准确时间 |
| `GetTxnDayRange` | 交易规则需要校验具体日期附近是否为交易日时 | 必传字符串 `beforeDays`、`afterDays`；可选 `fundCode`、`centerTime`，后者格式 `YYYY-MM-DD HH:mm:ss`；通常不传 `centerTime` 即使用当前时间 |

实施核对采用最小充分链：`BatchGetFundTradeLimit` 初筛 → `BatchGetFundTradeRules` 按操作和时间精查 → 日期解释需要时调用 `GetTxnDayRange`。结果只用于待确认实施条件，不创建订单；全市场基金筛选统一转 `fund-screener`。

## 现有基金方案复核

现有方案以基金代码与持有金额为必要输入，并按问题选择最小充分工具链：

| 工具 | 关键入参 | 复核角色 | 边界 |
|---|---|---|---|
| `DiagnoseFundPortfolio` | `fundList[]`：`fundCode`、`amount`，`fundName` 可选 | 组合总览：资产配置、相关性、回测及诊断评分 | 综合诊断是线索；关键结论仍需结合分项证据和样本限制 |
| `GetFundAssetClassAnalysis` | `holdingList[]`：`fundCode`、`amount`，`fundName` 可选 | 按持有金额穿透总体资产大类分布 | 当前暴露不等于目标配置，基金名称不是必填 |
| `GetAssetAllocation` | `fundList[]`：`fundCode`、`amount`，`fundName` 可选但通常不传 | 获取当前基金组合的资产配置诊断与大类明细 | 不把诊断建议直接转成买卖指令 |

推荐复核链：先 `DiagnoseFundPortfolio` 识别问题 → 用 `GetFundAssetClassAnalysis` 核对穿透分布 → 需要配置评分/明细时补 `GetAssetAllocation` → 再与 `GetAssetAllocationPlan` 的目标权重比较。三项结果冲突时保留原始口径和数据日期，不擅自合并评分。

## 策略候选核对

| 工具 | 使用场景 | 关键规则 |
|---|---|---|
| `StrategySearchByKeyword` | 顾问给策略名称或关键词 | 多候选时确认策略代码 |
| `GetStrategyDetails` | 核对策略状态和公开详情 | 当前入参是 `strategyCodes[]` |
| `GetStrategyRiskInfo` | 核对策略风险 | 适当性以当前政策/接口为准，不硬编码历史 C/R 表 |
| `BatchGetStrategyRiskInfo` | 同时复核多只策略候选的风险信息 | 入参 `strategyCodes[]`；批量结果按策略代码回填，缺失项保持待核，不以相邻结果代填 |
| `GetStrategyAssetClassAnalysis` | 取得策略穿透大类权重 | 用于验证策略在整体配置中的实际角色 |
| `BatchGetStrategiesComposition` | 用户确需底层基金时 | 当前持仓截面，不等于交易组成 |

需要完整业绩、回撤、基准、持仓和机制分析时转 `strategy-analysis`，本 Skill 只提取配置决策所需结论。

## 市场背景（可选）

| 工具 | 用途 | 限制 |
|---|---|---|
| `GetLatestQuotations` | 用户明确要求近期市场概览 | 标明交易日，不据此改写长期目标配置 |
| `SearchFinancialNews` | 补充带来源的宏观或政策事实 | 搜索结果是材料，不自动等于配置观点 |
| `searchRealtimeAiAnalysis` | 查找近期分析内容 | 作为辅助观点，不覆盖一手数据和客户约束 |
| `searchInvestAdvisorContent` | 查找带日期的投顾内容 | 说明标题、日期、来源，不作为实时交易指令 |

市场模块仅在用户明确需要近期背景时调用。顾问自带观点标记为“顾问观点”；工具生成的事实和分析保持可追溯，二者不得混写。

## 失败与降级

- 大类方案失败：停止该资金桶的实施层，不从静态配置表补权重。
- 复合模型失败：交付大类权重，说明具体载体暂不可得。
- 基金/策略身份或状态不明：保留为待核候选，不进入客户正式方案。
- 交易限制成功但交易规则失败：只保留可用性初筛，不输出确认日、到账日、费率或可执行结论。
- 回测、风险或相关性失败：删除相应量化结论，不用单基金指标拼成组合指标。
- 适当性映射不可得：只陈述产品风险和客户已知风险，不宣称匹配通过。
- 额度或权限失败：不连续重试，标明受影响范围。

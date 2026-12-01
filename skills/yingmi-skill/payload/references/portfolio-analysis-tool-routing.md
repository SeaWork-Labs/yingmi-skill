# 工具路由

所有组合工具均基于用户本次明确提供或确认的组合。以下是当前 yingmi-mcp 注册入口；返回字段以本次实际结果为准。

## 基金身份与输入准备

| 工具 | 入参 | 用途 | 注意事项 |
|---|---|---|---|
| `GuessFundCode` | `fundNameOrCode` | 名称或模糊代码匹配 | 结果不唯一时请用户确认 |
| `BatchGetFundsDetail` | `fundCodes[]` | 核对名称、类型、风险、交易状态和必要基础信息 | 单次最多 20 只；`canAllot` 是申购、`canSubscribe` 是认购 |
| `SearchFunds` | `keyword`，不要同时传 `category` | 名称匹配无结果时列候选 | 仅用于识别，不把搜索结果直接加入组合 |

先使用 [../scripts/portfolio_math.py](../scripts/portfolio_math.py) 生成：

- 金额型工具：`fundList=[{fundCode, amount}]`；
- 权重型工具：`holdings=[{fundCode, weight}]`。

如果输入是权重，脚本生成的 `amount` 是标准化名义金额，只用于计算相对权重。

## 组合诊断工具

| 工具 | 入参 | 回答什么 | 选调条件 |
|---|---|---|---|
| `DiagnoseFundPortfolio` | `fundList` 含代码和金额 | 综合诊断、资产配置/相关性/回测维度及工具评分 | 完整体检，或用户明确要综合诊断/评分 |
| `GetFundAssetClassAnalysis` | `holdingList` 含代码和金额 | 穿透后的六大类资产分布 | 结构、风险、情景和优化模式通常需要 |
| `GetAssetAllocation` | `fundList` 含代码和金额 | 组合资产配置诊断与明细 | 需要工具的配置诊断或与穿透结果交叉核对时 |
| `GetFundsCorrelation` | `fundList` 只需基金代码 | 基金间相关性 | 两只及以上基金，用户关心搭配/分散/风险时 |
| `GetFundsBackTest` | `fundList` 含代码和金额；不要传基金名称 | 年化收益、最大回撤、波动、夏普等历史回测 | 完整、风险、比较模式；快速结构分析在用户关心历史表现时调用 |
| `AnalyzePortfolioRisk` | `holdings` 含代码和 0–1 权重 | 组合风险评分、R 方、残差方差、标准误差等 | 风险专项或完整分析 |
| `GetBatchFundPerformance` | `fundCodes[]` | 单基金阶段表现与组合内横向证据 | 需要定位拖累/贡献或比较基金时；单次最多 20 只 |
| `AnalyzeFundRisk` | `fundCodes[]` | 多只基金各自的风险字段 | 需要解释单基金风险来源时 |
| `GetFundDiagnosis` | `fundCode` | 单只重点基金的风险、估值、业绩、行业和资产配置 | 只对少数关键持仓按需调用；必须先确认基金代码，完整单基研究转 `fund-analysis` |
| `BatchGetFundNavHistory` | `fundCodes[]`，可选 `dimensionType`、`isDesc` | 单只基金净值序列 | 只在需要个别基金趋势时；不能直接冒充组合净值。默认 `dimensionType=oneYear` 日频，不要抽成月末；回撤与净值用同一份序列 |

## 流动性与交易可达性（条件）

只有用户关心应急用款、赎回到账、暂停交易、限额或改善方案的可实施性时才调用；这些接口描述基金产品规则，不代表用户账户一定可交易。

| 工具 | 入参 | 回答什么 | 选调条件 |
|---|---|---|---|
| `BatchGetFundTradeLimit` | `fundCodes[]`，单次最多 20 只 | 申购/认购/赎回/转换可用性、起购与定投门槛等限制 | 快速核对组合的赎回可达性或交易状态；认购不可用不等于申购不可用 |
| `BatchGetFundTradeRules` | `fundCodes[]`、`op`；可选 `txnTime` | 指定交易操作与时间下的确认日、到账日、金额范围和费率规则 | 用户明确问赎回到账、费用或某时点能否操作时；流动性分析通常用 `op="redeem"`，尽量提供精确 `txnTime`，无法确定先询问 |
| `GetCurrentTime` | 无 | 增强可选：报告需要精确生成时点且运行环境未提供可信时间 | 仅用于校准当前时点；生成日与组合、交易规则等业务数据截至日分别标注 |

只需要判断当前能否赎回时优先 `BatchGetFundTradeLimit`；需要具体到账/确认/费用时再用 `BatchGetFundTradeRules`，按问题选择最小充分接口。没有账户授权时，不得把产品规则写成用户订单状态、实际到账日或实际费用。

### 最小调用组合

| 模式 | 默认工具 |
|---|---|
| 快速结构 | 身份核对 → `GetFundAssetClassAnalysis` → `GetFundsCorrelation` |
| 完整分析 | 身份核对 → `DiagnoseFundPortfolio` → 资产穿透 → 相关性 → 回测 → 组合风险 |
| 风险专项 | 身份核对 → 资产穿透 → 相关性 → 回测 → 组合风险 |
| 改善方向 | 完整分析；单基金表现/风险仅在需要定位问题时增加 |
| 双组合比较 | 两套组合分别运行相同链路；尽量并行，最后统一口径 |
| 流动性专项 | 身份核对 → `BatchGetFundTradeLimit`；明确交易操作和时间后按需加 `BatchGetFundTradeRules` |
| 当前组合对照策略目标 | 当前组合穿透 → 策略身份/穿透 → 策略风险与基准（问题涉及这些维度时） |

`DiagnoseFundPortfolio` 与子工具有重叠。完整分析可用它取得总览，再按用户关心的维度调用必要子工具。

## 未来统计情景

`MonteCarloSimulate` 仅接收六大类资产权重：

```json
{
  "weights": {
    "equity": 0.40,
    "fixedIncome": 0.35,
    "overseasEquity": 0.10,
    "overseasFixedIncome": 0.05,
    "commodity": 0.05,
    "cash": 0.05
  },
  "periodCount": 3,
  "frequency": "YEAR",
  "simulationCount": 10000
}
```

调用规则：

- 基金组合先用 `GetFundAssetClassAnalysis` 得到六大类权重；策略比较场景用 `GetStrategyAssetClassAnalysis`；纯大类输入直接使用用户确认权重。
- 六类键必须齐全、非负且合计为 1；明确为零的类别传 0；未知或未穿透的缺失类别不能当作零，不根据名称猜测暴露。
- `periodCount` 按用户明确要求的年份调用，最小 1；不自动连打 1/3/5 年。
- `simulationCount` 至少 1000；尾部风险要求更稳定时可提高，并在输出说明。
- 年度期限通常用 `frequency=YEAR`。接口未解释其他频率与期限关系时，不自行扩展到不足一年。
- 只使用实际返回的分位、概率和描述；字段缺失时删除对应结论。

该工具没有首投金额、月投或追加现金流入参。金额只在工具返回的收益率口径明确后用于结果换算，不能把定投路径写成模拟结果。

## 策略目标对照（条件）

仅当用户要比较实际基金篮子和明确策略目标时使用：

| 工具 | 用途 |
|---|---|
| `StrategySearchByKeyword` | 名称查策略代码；多候选确认 |
| `GetStrategyDetails` | 核对策略身份和状态 |
| `GetStrategyAssetClassAnalysis` | 获取策略目标/当前大类穿透 |
| `BatchGetStrategiesComposition` | 获取策略当前持仓截面 |
| `GetStrategyRiskInfo` | 用户同时比较风险定位时，取得该策略的风险信息 |
| `GetStrategyBenchmark` | 用户要判断偏离基准或比较目标依据时，取得策略业绩基准 |

`GetStrategyRiskInfo` 与 `GetStrategyBenchmark` 都使用已确认的 `strategyCode`，不从策略名称猜代码。只比较大类权重时不额外调用风险或基准；对策略自身做全面业绩、持仓和管理机制分析时转 `strategy-analysis`。

## 专用与受限工具

- `GetPortfolioNavHistory` 只接受投顾组合 `poCode`，不能用于任意基金篮子的组合净值。
- `GetAssetAllocationPlan` / `GetCompositeModel` 用于生成目标配置，不是组合分析常规链；需要新方案时转 `advisor-allocation`。
- `AnalyzeInvestmentPerformance` 是两段式配置方案判断工具，不提供基金篮子的月度定投路径。
- 不调用未注册工具或使用模型记忆构造基准线。
- 没有基金列表时不调用基金回测、相关性或组合风险，也不虚构代表基金。

## 失败与降级

- 身份核对失败：删除对应基金；若权重因此不完整，请用户确认剩余组合后再分析。
- 资产穿透失败：可以完成历史回测/相关性，但不能调用蒙特卡洛，也不能用基金名称猜六大类权重。
- 综合诊断失败：保留成功的子工具结果，不生成替代总分。
- 回测失败或样本不足：删除历史指标结论，保留结构和相关性；不要用单基金收益加权冒充组合回测。
- 相关性失败：不根据基金类型推断相关系数。
- 交易限制失败：保留结构与风险分析，将流动性/实施可达性标为未核验；不得根据基金类型猜到账日、暂停状态或费率。
- 策略风险或基准失败：仍可比较已核验的大类权重，但删除风险定位或基准偏离结论。
- 蒙特卡洛部分期限失败：只展示成功期限；全部失败时保留历史与结构分析。
- 额度、权限或授权失败：不循环重试，说明受影响维度。

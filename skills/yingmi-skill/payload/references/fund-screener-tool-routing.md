# 基金筛选工具路由

只使用当前环境实际暴露的工具，并以实时 Schema 为准。表内工具不可用时，不猜测名称相近的替代接口。

## 1. 候选池生成

| 目的 | 工具 | 使用规则 |
|---|---|---|
| 按类型、关键词、收益、规模、费率等搜索 | `SearchFunds` | 默认候选入口；`keyword` 与 `category` 不同时传。按需传 `tradeStatus`、`sortColumn`、`sortOrder`、从 0 开始的 `page` 和 `size`；指数跟踪筛选可用 `sortColumn="跟踪误差"` |
| 识别用户提到的基金名称 | `GuessFundCode` | 传 `fundNameOrCode`；用于“排除某基金”“找与某基金同类”等请求，多候选时请用户确认 |
| 按债券券种筛选 | `filterBondFundByBondType` | 场景必调；`thresholdList` 必传，按需传 `operator`、`bondType`、`timeRange`、`reportDate`、`assetType` 和 `maxResultSize` |
| 按债券信用评级筛选 | `filterBondFundByCreditRating` | 场景必调；`thresholdList` 必传，按需传 `operator`、`sumRatingType`、`timeRange`、`reportDate`、`assetType` 和 `maxResultSize` |
| 按股票换手率筛选 | `filterStockFundByStockTurnover` | 场景必调；`thresholdList` 必传，按需传 `operator`、`timeRange`、`reportDate` 和 `maxResultSize` |
| 查看近期热门基金 | `GetPopularFund` | 传 `size`（默认 6、最大 20）；结果表示访问热度，不作为投资质量排序 |
| 查询债基异动或跳水记录 | `getBondFundWithAlertRecord` | 按需传 `bondAlterType`（`unusual`/`dailyDive`/`weekDive`）、`divingThreshold` 和 `maxResultSize`；不推断异动原因 |

筛选工具的 `operator` 可取 `eq`、`lt`、`gt`、`lte`、`gte`、`between`；前五种在 `thresholdList` 传一个值，`between` 传 `[最小值, 最大值]`。债券筛选的 `assetType` 使用 camelCase 枚举 `totalAsset`、`totalNetAsset`、`bondAsset`，不要与持仓查询工具的 snake_case 枚举混用。

专项筛选结果只有代码或字段不完整时，使用详情工具补充名称和类型。多个硬条件来自不同工具时，对基金代码取交集。

## 2. 候选信息补充

| 筛选维度 | 工具 | 何时调用 |
|---|---|---|
| 名称、类型、规模、成立日期、经理、费率等 | `BatchGetFundsDetail` | 候选池形成后先调用；单批最多 20 只；经理历史从业期回报不能当作当前基金任职回报 |
| 阶段收益、同类排名和风险收益指标 | `GetBatchFundPerformance` | 用户按收益、持续性或同类表现筛选时 |
| 风险评分及风险模型字段 | `AnalyzeFundRisk` | 用户强调稳健、回撤、波动或风险时；只对已收敛候选调用 |
| 回撤修复能力 | `fund-recovery-ability` | 用户明确关注回撤修复时；按单只 `fundCode` 调用 |
| 跳水与异动次数 | `getFundDiveCount` | 用户明确要求排查全类型净值异动时；传 `fundCodeList`，按需传 `timeRange`，只作为排雷证据 |
| 申购、赎回、起购和限额字段 | `BatchGetFundTradeLimit` | 只有用户提出交易规则或限额条件时调用 |
| 指定交易时点的费率、确认、到账和收益产生日期 | `BatchGetFundTradeRules` | 交易条件涉及这些字段时场景必调；传 `fundCodes`、`op`（`subscribe`/`allot`/`redeem`/`convert`）和尽量精确的 `txnTime` |
| 当前时间与交易日范围 | `GetCurrentTime`、`GetTxnDayRange` | 增强可选，仅用于校准时间敏感规则；`GetTxnDayRange` 必传字符串 `beforeDays`、`afterDays` |

详情或业绩工具已经返回所需字段时，复用该字段并继续完成筛选。

## 3. 类型专项验证

这些工具用于验证用户明确提出的风格条件，深度分析由 `fund-analysis` 承接：

| 基金类型或条件 | 工具 | 可用于筛选的证据 |
|---|---|---|
| 权益仓位 | `fund-equity-position` | 权益暴露及其报告期 |
| 行业配置或集中度 | `getFundIndustryAllocation`、`getFundIndustryConcentration` | 行业占比和集中程度 |
| 板块或行业偏好 | `fund-sector-preference`、`getFundIndustryPreference` | 工具明确返回的偏好字段 |
| 换手率短名单核验 | `getFundTurnoverRate` | 对 `filterStockFundByStockTurnover` 初筛结果核验具体数值、区间与报告期 |
| 债基久期、杠杆、集中度 | `getBondIndicator` | 与用户风险或风格条件直接相关的指标 |
| 债券券种配置 | `getBondAllocationByFundCode` | 券种占比及报告期 |
| 债券信用评级 | `getBondFundCreditRatingLevel` | 评级分布及报告期 |
| QDII 地区暴露 | `getQdFundAreaAllocation` | 地区配置及报告期 |
| 指数基准 | `getFundBenchmarkInfo` | 核验短名单跟踪的基准；跟踪误差排序仍使用 `SearchFunds.sortColumn` |

基金类型不适配时不调用对应专项工具。持仓、行业、券种和地区数据必须显示报告期，不描述为实时暴露。

## 4. 调用优先级与最小组合

- **默认必调**：普通筛选以 `SearchFunds` 生成候选，候选形成后以 `BatchGetFundsDetail` 核对名称、类型和基础字段；已由专项筛选或热门工具直接生成代码池时，可省略重复搜索但不能省略详情核验。
- **收益型/多目标筛选**：搜索 → 详情 → `GetBatchFundPerformance`；收益或同类表现是条件时，业绩为场景必调。
- **稳健型筛选**：搜索 → 详情 → 业绩 → `AnalyzeFundRisk`；明确比较修复能力时场景必调 `fund-recovery-ability`。
- **债券专项筛选**：`filterBondFundByBondType` / `filterBondFundByCreditRating` → 详情；久期、杠杆、券种配置或信用分布工具按用户条件场景必调。
- **权益风格筛选**：换手率硬条件先用 `filterStockFundByStockTurnover` 建池，短名单再以 `getFundTurnoverRate` 核验；仓位、行业和板块工具按条件场景必调。
- **指数筛选**：用 `SearchFunds.sortColumn="跟踪误差"` 排序；需要解释短名单基准时追加 `getFundBenchmarkInfo`。
- **热门发现**：`GetPopularFund(size)` → 详情；用户要求比较业绩或风险时再补充对应工具。
- **异动排查**：债基用 `getBondFundWithAlertRecord` → 详情；全类型基金短名单按需补 `getFundDiveCount`。
- **交易条件筛选**：`BatchGetFundTradeLimit` 为场景必调；涉及费率、确认、到账或收益产生日期时再调 `BatchGetFundTradeRules(op, txnTime)`，必要时用时间工具校准。

候选池超过批量上限时，先按首要条件收敛到 20 只以内，再对短名单做增强查询。

## 5. 能力分工

- 单只基金或固定名单的经理、持仓、风险、Brinson/Campisi 归因和完整诊断交给 `fund-analysis`。
- 基金相关性、组合权重、回测和搭配交给 `portfolio-analysis`。
- 投顾策略查找、策略详情和策略对比交给 `strategy-analysis`。

筛选回答可以引用用于排序的少量业绩和风险证据，但不展开上述专项报告。

## 6. 工具异常

- 初始搜索失败：停止并说明候选池无法建立。
- 专项筛选失败：不能声称候选满足该专项条件；可询问用户是否接受去掉该条件。
- 详情失败：删除无法核实名称或类型的候选。
- 业绩或风险工具失败：保留满足硬条件的候选，但不按缺失维度排序。
- 交易限制或规则工具失败：不判断交易状态、费率、确认到账日期或渠道可买性。

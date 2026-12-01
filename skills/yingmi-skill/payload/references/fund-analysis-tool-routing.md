# 开放平台基金分析工具路由

只使用当前环境实际暴露的工具，并以实时 Schema 为准。表内工具不可用时，不猜测名称相近的替代接口。

## 1. 识别与基础信息

| 目的 | 首选工具 | 使用规则 |
|---|---|---|
| 名称模糊匹配 | `GuessFundCode` | 传 `fundNameOrCode`；返回多个候选时请用户确认 |
| 搜索候选基金 | `SearchFunds` | 名称匹配失败或需要候选列表时使用 |
| 核对名称、类型、规模、经理和净值摘要 | `BatchGetFundsDetail` | 代码也必须核对；单批最多 20 只 |

不要根据记忆补全基金代码或名称。

## 2. 通用分析工具

| 分析目的 | 工具 | 何时调用 |
|---|---|---|
| 阶段收益、同类排名、风险收益指标 | `GetBatchFundPerformance` | 快速、完整、风险、经理和对比模式的主要证据 |
| 风险模型 | `AnalyzeFundRisk` | 用户问风险或做完整分析时 |
| 历史净值 | `BatchGetFundNavHistory` | 完整分析、走势或回撤路径场景必调；默认传 `fundCodes`、`dimensionType="oneYear"`、`isDesc=false` |
| 综合诊断/持有人体验 | `GetFundDiagnosis` | 增强可选；传单只 `fundCode`，底层事实仍以对应专业接口为准 |
| 回撤修复 | `fund-recovery-ability` | 风险专项明确需要修复能力时场景必调；传单只 `fundCode` |
| 跳水与异动次数 | `getFundDiveCount` | 用户明确关注净值异动或风险事件时；传 `fundCodeList`，按需传 `timeRange`，只描述次数，不推断原因 |
| 择时指标 | `getMarketTimingIndicator` | 仅在用户明确询问权益类基金择时能力时增强调用；传 `fundCode`，区间字段为 `timeInterval` |
| 合同业绩基准 | `getFundBenchmarkInfo` | 指数基金完整分析或用户问基准时场景必调；传单只 `fundCode`，无基准收益序列时不计算主动超额 |

### 净值序列的默认区间

净值走势默认取**近一年日频正序**：`BatchGetFundNavHistory({"fundCodes":["基金代码"],"dimensionType":"oneYear","isDesc":false})`。`isDesc` 默认值是 `true`，不可省略，否则净值和回撤图时间轴会倒置。图表标题写明区间（如「单位净值（近1年）」）。日频是这张图的信息量所在：报告里的图表可以沿时间轴放大，逐级展开后能读到单日的净值和日期，月频序列放大只是把同样几个点摊开，没有更深的内容。

改用月频的场景只有两种：需要三年以上的长周期对比（日频点太密失去形状），或接口在该区间只返回月度数据。此时在图表 `note` 里明确说明频率及改用原因。

回撤路径与净值走势使用同一份序列，保持区间和频率一致。

### 调用优先级与最小组合

- **默认必调**：任何模式先用 `BatchGetFundsDetail` 核对对象；快速、完整、风险、经理和对比模式再调 `GetBatchFundPerformance`。
- **快速了解**：默认必调详情 + 业绩；只有用户明显关注风险时场景必调 `AnalyzeFundRisk`。
- **完整分析**：详情 + 业绩 + `AnalyzeFundRisk` + `BatchGetFundNavHistory`（`dimensionType="oneYear", isDesc=false`）均为默认必调；再按基金类型调用下文的场景必调工具包。`GetFundDiagnosis` 是增强可选，不能替代风险、持仓和归因事实。
- **风险专项**：详情 + 业绩 + `AnalyzeFundRisk` 默认必调；问走势或回撤路径时场景必调同一份近一年正序净值；问修复能力时调 `fund-recovery-ability`，问异动时调 `getFundDiveCount`。
- **持仓/归因专项**：详情默认必调，再按基金类型调用对应持仓与归因工具；归因工具必须传与分析一致的 `timePeriod`。
- **多基金比较**：批量详情 + 批量业绩默认必调；涉及相关性时场景必调 `GetFundsCorrelation`。比较净值走势时追加同口径正序净值。
- **经理专项**：详情 + 业绩为默认必调；风险、类型归因和 `SearchManagerViewpoint` 按用户问题场景调用。

## 3. 股票型与偏股混合

| 目的 | 工具 |
|---|---|
| 行业配置 | `getFundIndustryAllocation` |
| 行业集中度 | `getFundIndustryConcentration` |
| 持仓估值、盈利质量和集中度指标 | `getStockAllocationAndMetricsByFundCode` |
| 行业收益贡献 | `getFundIndustryReturns` |
| Brinson 配置/选股归因 | `getFundBrinsonIndicator`（区间字段 `timePeriod`） |
| 换手率 | `getFundTurnoverRate` |
| 权益仓位 | `fund-equity-position` |
| 板块偏好 | `fund-sector-preference` |
| 行业偏好 | `getFundIndustryPreference` |

权益类完整分析中，行业配置、行业集中度、持仓指标和 Brinson 归因为场景必调；权益仓位、板块/行业偏好、换手率和行业收益贡献按报告问题增强调用。`getStockAllocationAndMetricsByFundCode`、`getFundIndustryPreference` 的代码参数为 `fundCodeList`，其余单基金工具按实时 Schema 传 `fundCode`。股票归因仅用于基金类型和实际权益暴露适配的对象。

## 4. 债券基金

| 目的 | 工具 |
|---|---|
| 久期、杠杆和债券集中度 | `getBondIndicator`（区间字段 `timeInterval`） |
| 券种配置 | `getBondAllocationByFundCode`（代码字段 `fundCodeList`；`assetType` 取 `total_asset` / `total_net_asset` / `bond_asset`） |
| 信用评级分布 | `getBondFundCreditRatingLevel` |
| Campisi 归因 | `getFundCampisiIndicator`（区间字段 `timePeriod`） |

债券基金完整分析中，上述四项均为场景必调。`getBondFundCreditRatingLevel` 的代码字段为 `fundCodeList`。Campisi 的收入、国债、利差和券种选择效应是历史归因，不代表未来收益来源不变。

## 5. QDII、指数、货币和FOF

- QDII：完整分析或用户问地区暴露时场景必调 `getQdFundAreaAllocation`（传 `fundCodeList`），按地区和市场暴露组织解释。
- 指数基金：完整分析场景必调 `getFundBenchmarkInfo`；侧重基准、费率、规模和业绩偏离，只有工具明确返回相应字段时才写跟踪误差或信息比率。
- 货币基金：侧重 7 日年化、万份收益、规模和流动性；通常不启动股票归因和复杂风险模型。
- FOF/偏债混合：先看实际资产配置，再据此选择股、债分析工具和归因方法。

## 6. 基金经理模式

经理分析优先使用：

1. `BatchGetFundsDetail.managers[]` 获取入口基金披露的经理身份、从业年限、历史从业期回报和在管描述；
2. `GetBatchFundPerformance`、`AnalyzeFundRisk` 和类型适配的归因工具，评价经理在当前基金上的可验证表现；
3. 用户明确问经理观点时，可用 `SearchManagerViewpoint` 补充有日期和来源的公开观点；
4. 需要枚举在管产品时，只能使用当前工具实际返回且可核验的经理标识或产品列表；`BatchGetFundsDetail` 的入参不支持 `fundManagerId` 过滤，不得用公司关键词搜索结果冒充经理全量在管产品。

若识别的产品数少于 `curtDesc` 描述数量，写“已识别 n / total 只”；不得借外部记忆补齐。

## 7. 对比与回测

| 目的 | 工具 | 限制 |
|---|---|---|
| 多基金相关性 | `GetFundsCorrelation` | 传 `fundList:[{"fundCode":"..."}]`，不要加入 `amount` 或 `fundName`；只解释本次返回集合 |
| 用户给出基金及权重的组合回测 | `GetFundsBackTest` | 传 `fundList:[{"fundCode":"...","amount":金额}]`，不要传 `fundName`；不替代单基金业绩，披露接口返回的回测口径与假设 |

## 8. 成本、交易规则、产品事件与公开事实

| 优先级 | 场景 | 工具 | 调用规则 |
|---|---|---|---|
| 场景必调 | 完整分析确实呈现申购/赎回可用性、起购或限额 | `BatchGetFundTradeLimit` | 传 `fundCodes`；产品规则不等于特定渠道一定可交易 |
| 场景必调 | 呈现指定时点的费率、确认、到账或收益产生日期 | `BatchGetFundTradeRules` | 传 `fundCodes`、`op`（`subscribe`/`allot`/`redeem`/`convert`）和尽量精确的 `txnTime`；不确定交易时点时先询问 |
| 场景必调 | 成本与运作章节讨论历史分红或拆分 | `BatchGetFundsDividendRecord`、`BatchGetFundsSplitHistory` | 均传 `fundCodes`；只呈现接口返回的历史记录 |
| 增强可选 | 需要校准当前时点或确认交易日范围 | `GetCurrentTime`、`GetTxnDayRange` | 后者必传字符串 `beforeDays`、`afterDays`；只为时间敏感规则服务 |
| 增强可选 | 深度分析需核验产品变化、流动性事件或相关公开事实 | `SearchFinancialNews`、`searchRealtimeAiAnalysis` | 用基金名称/公司/事件关键词检索，保留日期、来源与链接；AI 解读不能替代原始公开事实 |

单独查询费率、交易规则、确认到账、分红、拆分或产品 FAQ 时转 `advisor-product-communication`。这些事实会影响完整分析的成本、流动性或产品理解时，在本 Skill 调用对应场景工具；完整产品问答由相邻能力承接。

## 9. 关键字段防误读

- `managers[].periodReturn`：经理历史从业期回报，不是当前基金任职回报。
- `curtDesc`：文本化在管数量/规模描述，可解析但须保留口径说明。
- `getFundBenchmarkInfo`：若只返回基准名称，不得自行计算基金相对基准收益。
- 持仓、行业和配置数据：必须写报告期；不应描述成实时持仓。
- 收益、风险和排名：必须写区间和同类分类；不同区间不得直接排序。

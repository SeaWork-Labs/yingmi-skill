# 工具路由

以下是本轮 `yingmi-mcp` 69 个业务接口中可用于产品沟通的入口。只调用能支持用户当前问题的最小集合，返回字段以本次实际结果和运行时 Schema 为准；不引入其他命名空间的同名或近似工具。

## 一、产品识别

### 基金

| 工具 | 当前入参 | 用途 | 注意 |
|---|---|---|---|
| `GuessFundCode` | `fundNameOrCode` | 名称、简称或代码匹配候选 | 多候选时请用户确认 |
| `SearchFunds` | `keyword` 或 `category` 等；`page` 从 0 开始 | Guess 无法唯一识别时搜索 | 使用 `keyword` 时不要同时传 `category` |
| `BatchGetFundsDetail` | `fundCodes[]`，单次最多 20 只 | 以官方详情核对名称、代码和产品类型 | 名称搜索命中后仍需详情确认 |

### 投顾策略

| 工具 | 当前入参 | 用途 | 注意 |
|---|---|---|---|
| `StrategySearchByKeyword` | `keyword`，可选 `pageNum`、`pageSize` | 根据策略名称取得候选和代码 | 返回的“策略代码”是后续唯一标识 |
| `GetStrategyDetails` | `strategyCodes[]`，可选分页 | 核对官方名称、代码和当前详情 | 不根据代码前缀猜测策略形态 |

若当前环境没有策略搜索入口，要求用户提供策略代码或完整名称；不要根据历史文档猜测工具名。

## 二、基金产品事实

### `BatchGetFundsDetail`

输入：`fundCodes[]`，单次最多 20 只。当前常见结构为每只基金的 `data`，包括：

- `summary`：基金名称、代码、类型、风险等级、成立日期、净值及日期、规模及更新日、基准等；
- `managers[]`：当前经理及相关公开资料；
- `assetPortfolios[]`、`industryPortfolios[]`：资产和行业配置，使用其报告期；
- `tradeLimit`：申购、认购、赎回、转换开关和部分限额/到账字段；
- `fundOperationInfo`、`configuration`：存在时仅取与用户问题有关的公开事实。

关键规则：

- `risk5Level` 是产品风险字段，不等于客户风险测评。
- `canAllot` 表示日常申购，`canSubscribe` 表示募集期认购；认购不可用不能推导为申购不可用。
- `navDate`、`netAssetUpdateDate`、资产/行业报告期可能不同，分别标注。
- 基金名称、类型和经理信息都以当前返回为准，不用历史记忆补齐。

### `GetBatchFundPerformance`

输入：`fundCodes[]`，单次最多 20 只。当前常见结构：

- `metricsAnalyzes[]`：业绩与风险相关指标；
- `stageReturns[]`：不同阶段收益；
- `yearPerformances[]`：年度表现，存在时使用；
- `showExcessReturnColumn`：是否可展示超额收益相关列。

只引用实际返回且定义清楚的区间。多基金比较时必须匹配相同的指标名、截止日期和区间；不同区间不排名。

### `GetFundDiagnosis`

输入：`fundCode`。可按需取得基金概览、风险评价、资产配置、行业、表现等组合信息。基金名称或简称必须先经 `GuessFundCode` / `SearchFunds` 消歧并用 `BatchGetFundsDetail` 核对，不能把名称传给本工具。

注意：当前返回可能包含 `userRiskLevel`、盈利概率或生成式诊断文字。开放平台产品沟通不得把其中的 `userRiskLevel` 当作当前客户测评，也不得把盈利概率、温度或文本结论写成收益承诺。优先使用可核验的 `fundRiskLevel`、资产配置、日期和历史指标。

### `BatchGetFundNavHistory`

输入：`fundCodes[]`（单次最多 20 只），可选 `dimensionType` 与 `isDesc`。`dimensionType` 使用运行时 Schema 的时间维度枚举。

- 用于客户明确询问净值走势、阶段波动或需要绘制基金净值图时，返回单位净值、累计净值和日涨跌；
- 净值曲线是历史事实，不替代 `GetBatchFundPerformance` 的统一业绩指标，也不能从局部起止点推导未来趋势；
- 多基金图表必须使用相同时间维度、排序方向和可比日期，并标明净值日期与缺失区间。

### `AnalyzeFundRisk`

输入：`fundCodes[]`。可返回风险评分、说明、有效日及模型指标。风险分数必须与说明和有效日一起解释；不能把分数直接翻译成“安全”或“保本”。

### `getFundBenchmarkInfo`

输入：`fundCode`。返回基金业绩比较基准。基准是评价参照，不是产品承诺收益。

### `BatchGetFundsDividendRecord`

输入：`fundCodes[]`，单次最多 20 只。当前常见分红字段：`recordDate`、`payDate`、`unitDividendAmount`。

- 历史分红记录不代表固定分红频率或未来一定分红。
- 解释分红时提醒净值通常会相应除息，分红不是凭空增加的收益。

### `BatchGetFundsSplitHistory`

输入：`fundCodes[]`，单次最多 20 只。用于核验基金拆分日和拆分比例。

- 拆分改变份额和单位净值的显示口径，不等同于投资者凭空获得额外收益；
- 解释拆分前后净值或份额时必须带事件日期，避免把口径变化误写成涨跌；
- 没有返回记录时只说明本次未查询到拆分事件，不推断基金从未拆分。

## 三、基金交易、费率和流动性

### `BatchGetFundTradeLimit`

输入：`fundCodes[]`，单次最多 20 只。用于：

- `canAllot` / `canSubscribe` / `canRedeem` / `canConvert`；
- 首次和追加申购最低金额、定投最低金额；
- 单笔或累计限额；
- 最低赎回份额、最低持有份额；
- 不可交易原因，若实际返回。

交易开关是查询时点事实，不能作为产品推荐或市场时点判断。

### `BatchGetFundTradeRules`

当前入参：

```json
{
  "fundCodes": ["000000"],
  "op": "allot",
  "txnTime": "YYYY-MM-DD HH:mm:ss"
}
```

`op` 可选 `allot`、`subscribe`、`redeem`、`convert`。时间敏感问题先调用 `GetCurrentTime`，尽量传精确 `txnTime`。

当前常见返回：

- `tradeTimeFlows`：买入或赎回的确认、到账和收益可见流程；
- `feeRateRules`：申购、认购、赎回分档及管理费、托管费、销售服务费、业绩报酬说明；
- `minBuyAmount` / `maxBuyAmount`；
- `redeemSpecialRules`：到盈米宝或银行卡的预计天数/日期。

使用规则：

- 申购费按金额档位、赎回费按持有期档位展示，不合并档位或自行计算折扣。
- 优先使用接口的客户可读区间和费率文案；固定费用与百分比费用分别说明。
- 交易流程与日期必须带查询时点，并提示节假日、交易日和具体路径可能影响结果。
- “可赎回”和“到账快”不能写成低风险、保本或应该赎回。

### `GetTxnDayRange`

输入：必填 `beforeDays`、`afterDays`（均为字符串），可选 `fundCode`、`centerTime`。`centerTime` 格式为 `YYYY-MM-DD HH:mm:ss`；通常省略以当前时间为中心，只有用户指定时点时才传。

用于解释交易日前后、节假日附近的确认或到账日期，不能替代 `BatchGetFundTradeRules` 返回的具体交易流程。若涉及“现在”或需要展示明确查询时点，先调用 `GetCurrentTime`；不要自行按自然日推算交易日。

## 四、投顾策略产品事实

### `GetStrategyDetails`

输入：`strategyCodes[]`，单页最多 100 条。当前常见字段包括：

- 策略名称、代码、简介、描述、成立时间、风险等级；
- 管理人名称与公开介绍；
- 净值、净值日期；
- 日、周、月、季度、半年、年度和成立以来收益；
- 最大回撤、波动率、夏普、年化收益率；
- 产品 URL。

策略简介或描述可能包含“目标年化”“力争”“追求”等产品自述。必须保留其目标性质，不得与实际历史年化收益字段混写。历史指标要带截止日期或工具实际区间。

### `GetStrategyRiskInfo` / `BatchGetStrategyRiskInfo`

单只输入 `strategyCode`；批量输入 `strategyCodes[]`。当前单只常见返回：`riskLevel`、`risk5LevelName`、`riskScore`、`recommendedHoldingDuration`、`scoreEffectiveDate`。

- 风险等级与建议持有期优先使用该工具，并标注有效日。
- 建议持有期不等于锁定期或承诺达到收益的期限。
- 产品风险与客户风险必须经过当前平台适当性规则比较，不能只比较文字标签。

### `GetStrategyAssetClassAnalysis`

输入：`strategyCode`。当前返回大类资产分类及 `ratio`。用于把组合穿透写成客户语言；比例要注明是当前/最近可见配置，不等于长期固定仓位。

### `GetStrategyBenchmark`

输入：`strategyCode`。当前常见字段：`indexDescription` 和 `indexDetail[]` 的指数名称、代码与占比。基准用于说明策略评价参照，不是收益承诺。

### `BatchGetStrategiesComposition`

输入：`strategyCodes[]`。当前返回按基金类别分组的持有成分、持仓占比、净值日期和最新更新时间。用户明确要解释“底层投什么”时调用；产品短介绍缺省呈现资产角色和关键构成。

### `BatchGetPoTradeComposition`

输入：`strategyCodes[]`，策略代码必须来自 `StrategySearchByKeyword` 的候选确认或用户已提供且经 `GetStrategyDetails` 核验的代码。用于客户明确询问策略交易成分、调仓涉及哪些成分时补充交易成分明细。

- 与 `BatchGetStrategiesComposition` 的“当前持仓”分开表述，不能把交易成分直接写成当前持仓；
- 只陈述工具返回的交易事实和时间，不推断调仓动机、后续方向或客户应跟随操作。

### `GetPortfolioNavHistory`

输入：必填 `poCode`，可选 `start`、`end`（`yyyy-MM-dd`）；`poManagerId`、`brokerCode`、`noACL` 不作为常规调用参数。

- `poCode` 必须来自目标环境中已核验、明确提供该字段的策略/组合结果，或由用户直接提供后完成身份核验；不得把 `strategyCode`、产品名称、主理人 ID 或代码前缀猜作 `poCode`；
- 当前上游结果没有明确 `poCode` 时，停止该调用并说明缺少组合净值标识；可继续使用 `GetStrategyDetails` 已返回的历史指标，但不能伪造净值曲线；
- 仅在需要指定区间净值走势或绘图时调用，展示时标明起止日期和数据缺口。

### `GetFundRelatedStrategies`

输入：`fundCode` 或 `fundName` 至少一个；产品沟通优先传已核验的 `fundCode`。用于客户明确询问“哪些投顾策略重仓这只基金”或需要解释基金与策略的公开关联时。

- 返回关联只说明当前接口识别到的重仓关系，不代表平台推荐、策略适合客户或未来继续持有；
- 不把该工具用于从市场中反向筛选策略；若用户转为策略推荐或组合研究，路由到对应能力。

## 五、产品与管理人观点

### `searchInvestAdvisorContent`

用于查询公开的投顾文章、专栏或自有策略内容。当前入参包括 `keyword`、`author`、`type`、日期、分页和 `skip_attachment`。

- 只在产品机制、近期运作说明或主理人观点确实有助于用户问题时调用。
- 月报标题或运营内容不自动等于当前市场观点；先检查正文或摘要。
- 观点需标注作者、日期和链接，不能替代产品事实或当前交易状态。

### `SearchManagerViewpoint`

用于查询基金经理公开观点。当前入参包括关键词、日期和分页。

- 必须先验证观点中的经理与目标基金当前经理关系。
- 同一文章拆成多条主题时按文章和经理去重。
- 基金经理看好某行业不构成该基金未来收益保证。

## 六、当前不支持的策略事实

只有当前注册工具实际返回对应结构化事实时，才声称已经核验策略的：

- 当前能否购买、申赎限制或交易到账规则；
- 投顾费用模型；
- 最新调仓、发车或智能定投信号。

公开内容搜索只能提供已发布内容，不能替代上述结构化状态。对应工具缺失时，说明当前能力边界并建议以平台最新页面或官方规则为准。

## 七、输出工具

| 工具 | 使用条件 |
|---|---|
| `GetCurrentTime` | 交易规则、当前状态、数据新鲜度或“今天/现在” |
| `RenderHtmlToPdf` | 仅作已授权的远端备选；先完成正文，按共享报告模块优先本地导出 |
| `RenderEchart` | 已有核验数据且图表能帮助理解净值走势、同口径比较或构成；`option` 传 JSON 字符串或 JavaScript，`width` / `height` 为像素字符串 |

`RenderEchart` 只负责把既有数据渲染成图片，不是取数工具。不得为装饰补造序列、平滑缺失值或混用不同日期；图中与正文都要保留产品身份、时间区间、指标和必要风险提示。简单产品问答、口语话术和 FAQ 默认直接输出 Markdown；复杂对比或正式沟通卡可主动生成图表、HTML/PDF，见 [报告交付](advisor-product-communication-report-delivery.md)。

## 八、最小调用组合

| 场景 | 建议工具组合 |
|---|---|
| 基金单一费率/规则问题 | 身份确认 → 当前时间（如需要）→ 对应交易限制或规则工具 |
| 基金简短产品说明 | 身份确认 → 详情；提及业绩或风险时再加对应工具 |
| 基金完整沟通卡 | 详情 → 业绩 → 风险；净值历史、构成、规则、基准和关联策略按用户关注追加 |
| 基金异议“安全吗/能赚多少” | 最小集合为详情 + 风险/业绩；涉及申赎、费用或到账时再追加交易规则 |
| 策略简短产品说明 | 策略确认 → 详情 → 风险 → 资产大类 |
| 策略完整沟通卡 | 详情 → 风险 → 大类资产 → 基准；底层持仓、交易成分、组合净值和公开内容按需追加，组合净值仅在取得明确 `poCode` 后调用 |
| 净值走势或正式图表 | 先完成身份与净值取数 → 校验同口径 → `RenderEchart`；图表不替代正文结论和风险说明 |
| 多产品比较 | 每个产品调用相同工具和相同口径；基金与策略跨类型比较时先定义共同维度 |

取得足以回答当前问题的数据后停止，工具链以支撑事实、风险和客户关切的最小集合为准。

# 工具路由

以下均为当前 yingmi-mcp 注册入口。参数和常见返回字段用于选择工具，最终以本次实际返回为准。

## 一、时间与交易日

| 工具 | 当前入参 | 用途 | 调用条件 |
|---|---|---|---|
| `GetCurrentTime` | 空对象 | 当前日期、时间和星期 | 用户使用相对时间，或需要判断数据新鲜度 |
| `GetTxnDayRange` | `beforeDays`、`afterDays` 为字符串；可选 `centerTime` | 取得某日期附近交易日 | 指定历史日期、非交易日、区间首尾或“上周五” |

`centerTime` 格式为 `YYYY-MM-DD HH:mm:ss`。用户没有指定中心日期时通常不传。交易日工具返回的是日期定位依据，不替代行情数据。

## 二、结构化市场行情

### `GetLatestQuotations`

入参：

```json
{ "calDate": "YYYY-MM-DD" }
```

`calDate` 可省略，省略时返回最近交易日。当前常见返回：

| 字段 | 用途 |
|---|---|
| `calDate` | 实际行情交易日 |
| `updatedOn` | 行情更新时间 |
| `temperatureList[]` | `indexName`、`temperature`、`ratingText`、`description` |
| `marketInterpretationsByCategory[]` | 市场分类及其 `interpretations[]` |
| `interpretations[].indexCode/indexName` | 指数身份 |
| `interpretations[].closePrice` | 收盘价 |
| `interpretations[].dailyChange` | 小数形式的单日涨跌 |
| `interpretations[].dailyChangePercent` | 已格式化的单日涨跌幅 |
| `interpretations[].fluctuationDescription` | 接口波动描述 |
| `interpretations[].interpretation` | 接口提供的自然语言解读 |

使用规则：

- 该工具是交易日收盘截面，不是逐笔或盘中实时行情。
- 温度和 `ratingText` 可描述为盈米市场温度/估值温度，不等同于完整 PE、PB 或盈利预测数据。
- `dailyChangePercent` 是当日涨跌幅；比较两个日期时，不能把两个单日涨跌幅相减当作区间收益。
- 需要计算两个日期之间的指数变化时，分别取得同一 `indexCode` 的首尾 `closePrice`，使用 `(期末/期初)-1`，并标明这是首尾点位变化。
- `interpretation` 可能包含来源立场或操作性措辞。将它标为接口解读，独立审视，不直接复述为确定结论或投资建议。
- 没有结构化字段支持两市成交额、北向资金、涨跌家数、行业涨跌榜等内容；不要从该工具中推断这些数字。

## 三、财经事件与实时线索

### `SearchFinancialNews`

当前入参：`keyword`、`startDate`、`endDate`、`page`、`pageSize`，日期格式 `YYYY-MM-DD`。

常见返回位于 `data.items[]`：

| 字段 | 用途 |
|---|---|
| `title` | 新闻或研报标题 |
| `summary` | 摘要 |
| `sources` | 内容来源 |
| `url` | 原文链接 |
| `publishDate` | 发布时间 |

路由规则：

- 宽口径市场简报可先不传 `keyword`；窄主题、行业或事件分析传用户关键词。
- 用户明确时间范围时传起止日期；“最新”查询可以先使用默认最新结果，再按 `publishDate` 过滤。
- 第一页结果不足以覆盖用户指定范围或主题时再翻页，达到足够证据后停止。
- 搜索结果可能混合新闻、研报和机构内容。根据 `sources` 与标题识别内容类型，避免把券商观点当作已发生事实。
- 同一 URL、近似标题或同一事件只保留一次；优先保留时间更新、信息更完整且来源更清楚的条目。

### `searchRealtimeAiAnalysis`

当前入参：`keyword`、`startDate`、`endDate`、`page`、`pageSize`，单页最多 100 条。

常见返回位于 `data.items[]`：

| 字段 | 用途 |
|---|---|
| `content` | 事件或行情线索 |
| `reportDate` | 生成时间 |
| `aiAnalysis` | AI 二次解读 |
| `title` | 条目标题，常为通用标题 |

路由规则：

- 用于盘中事件、政策快讯或对新闻的补充线索，不替代结构化行情或原始新闻。
- 事实层优先抽取 `content`，并尽量用 `SearchFinancialNews` 或其他同批事实来源交叉核对。
- `aiAnalysis` 可能包含推断、长期叙事和个性化投资措辞。只把可追溯且适合问题的分析作为次级观点，不复制其中的买卖、仓位、家庭资金安排或确定性预测。
- 多条内容重复同一事件时合并；按 `reportDate` 标明信息先后。

## 四、具名市场观点

### `SearchManagerViewpoint`

当前入参：`keyword`、`startDate`、`endDate`、`page`、`pageSize`。

常见返回位于 `data.list[]`：`title`、`viewpoint`、`topicName`、`industryName`、`publishTime`、`articleUrl`、`managerName`、`companyName`、`representativeFund`。

- 适合行业、主题和基金经理观点检索，不是行情事实源。
- 同一文章可能按多个主题拆成多条记录。按 `articleUrl + managerName` 或标题合并，再呈现不同主题，避免重复计数。
- 输出时标注经理、机构、日期和链接；代表基金仅作为人物身份信息，不顺带推荐。
- 样本来自检索结果，统一称为“本次检索到的观点”；独立来源充分时可进一步概括共同观点。

### `searchInvestAdvisorContent`

当前入参：`keyword`、`author`、`type`、`startDate`、`endDate`、`page`、`pageSize`、`skip_attachment`。`type` 可选：`文章`、`碎碎念`、`专栏`、`社区`、`自有策略的内容`。

常见返回位于顶层 `items[]`：`title`、`summary` 或 `content`、`author`、`type`、`publishDate`、`url`。

- 用户需要盈米/且慢投顾观点、平台内容或策略动态时按需使用。
- 市场分析优先选 `文章`、`专栏` 或与用户问题直接相关的 `自有策略的内容`；社区帖子仅在其与问题直接相关时纳入。
- 标题相同、URL 相同或内容只是同一报告的重复发布时合并。
- 月报、运作报告不必然包含当前市场观点；先检查摘要/内容是否真正回答用户问题。

## 五、按需工具

### `SearchHotTopic`

当前入参：可选 `keyword`、`publishedDate`；`publishedDate` 格式为 `YYYY-MM-DD`，未传时接口默认取约 30 天前作为发布日期范围起点。

- 适合内容选题或热度榜研究；未指定主题时可不传 `keyword`，指定行业或事件时传关键词收窄结果。
- `publishedDate` 是内容发布日期筛选，不是行情日期或热点发生日；结果可能包含持续传播的长尾内容。
- 不能把返回排序当作当日市场热点、资金热度、新闻重要性或事件真实性依据。需要写入研究结论的事件仍用 `SearchFinancialNews` 等事实来源核验。

### `GetPopularFund`

当前入参：可选 `size`，默认 6，最大 20。

- 仅按平台近 7 日基金详情页访问量返回 Top N，`rank` 和 `heatScore` 是相对访问热度。
- 只有用户明确询问“平台近期关注度/访问热度”时才使用；`size` 按用户所需条数和分析范围设置。
- 不能把访问热度解释为销量、申购量、收益表现、市场风向、平台推荐或适合买入；需要基金事实或深度分析时转 `fund-analysis`。

当前工具未返回的估值分位、资金流、行业结构化排名或实时指标不得自行补造；渠道改写才转 `advisor-content-studio`；本研究的可视化和文件交付直接使用 [报告交付](market-analysis-report-delivery.md)。

## 六、图表与 PDF 远端备选

完整报告优先按共享报告模块走本地 HTML/PDF 交付。当前环境无法使用本地链路、用户明确要求远端文件，或平台只暴露 MCP 渲染工具时，可见且已授权的远端备选为：

### `RenderEchart`

当前入参：必填 `option`（ECharts JSON 字符串或 JavaScript 代码）；可选 `width`、`height`（字符串像素值，默认 `"800"`、`"600"`）和 `devicePixelRatio`（默认 1）。

- 只把本研究已经核验的结构化数据写入 `option`；标题、单位、日期、样本和来源必须可见。
- 返回的是独立图表图片 URL，不是整页报告、长图或事实来源。失败时改用表格或文字。

### `RenderHtmlToPdf`

业务入参必须包含非空 `html`；可选 `options.format`（默认 `A4`）、`options.printBackground`（默认 `true`）以及 `options.margin.top/right/bottom/left`（字符串尺寸，默认均为 `20px`）。若当前运行时 Schema 未声明 `required:["html"]`，调用前仍由本 Skill 校验；空请求通过 Schema 解析不代表可调用。

- 先完成并检查完整 HTML，再调用远端渲染；PDF 只改变交付形式，不改变研究结论。
- 只有工具真实返回可访问 URL 后才声称 PDF 已生成；失败时交付已验证的 Markdown 或 HTML。

## 七、最小调用组合

| 模式 | 建议工具组合 |
|---|---|
| 快速市场判断 | 时间 → `GetLatestQuotations`；用户需要原因时再加 1 个资讯工具 |
| 涨跌归因 | 时间 → 行情 → `SearchFinancialNews` + 按需 `searchRealtimeAiAnalysis` |
| 市场早报/收盘复盘 | 时间 → 行情 → 两类资讯；具名观点仅在用户需要时追加 |
| 区间复盘 | 时间/交易日 → 区间首尾行情 → 区间新闻；连续路径分析使用具备序列字段的工具 |
| 主题或行业分析 | 关键词新闻 + 实时线索；按需加经理观点或投顾内容；行情只在能支持主题映射时调用 |
| 观点汇总 | `SearchManagerViewpoint` 和/或 `searchInvestAdvisorContent`；用新闻核对观点依赖的关键事实 |

按问题选择最小充分工具集。相互独立的资讯和观点工具可并行调用；证据已经足够或新增结果开始重复时停止。

## 八、失败与数据异常

- 行情日期不符合用户目标：用交易日工具定位后重查，并明确说明实际采用的交易日。
- 新闻条目时间超出范围：剔除，不把搜索命中当作时效合格。
- 来源链接为空：保留纯文本来源，不构造链接。
- AI 解读与新闻事实冲突：以可核验事实为准，删除冲突推断。
- 观点工具为空：只说明本次范围未检索到合格观点，不推断行业无人关注。
- 分页后内容高度重复：停止继续翻页并说明样本局限。

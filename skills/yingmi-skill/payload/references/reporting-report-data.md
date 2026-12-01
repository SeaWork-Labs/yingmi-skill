# 报告数据契约 1.3

JSON 用作内部生成输入；对外交付格式按 [delivery.md](reporting-delivery.md) 选择。所有主张须由专业 Skill 核验；脚本负责检查结构、有限值、来源引用和部分数学约束，来源真实性仍由业务核验保证。

## 顶层

新输入使用 `schema_version="1.3"`；脚本兼容读取现有 `1.0`、`1.1`、`1.2` 输入，不丢弃旧段落或指标，并在 `report_warnings` 中明确提示“迁移到1.3”。必填：`schema_version`、`title`、`as_of`、`sources`、`summary`、`risk_notes`。1.2/1.3 客户版还必须填写 `disclaimer_id`；顾问版可选。legacy 客户输入未填 `disclaimer_id` 时，构建器仅为兼容旧数据按 `skill` 推导固定声明：`family-wealth-planning → planning`、`advisor-allocation → allocation`、`advisor-product-communication → product`，其他或缺失 `skill` 均为 `research`；迁移告警仍保留。

`as_of` 是主要数据截至日，不是报告生成日。可另填 `generated_at` 表示生成日期；各指标、图表和来源仍保留各自的 `as_of`，不得把不同截面统一改成当天。日期由底稿提供，脚本不推测。

可选：`subtitle`、`show_subtitle`、`brand`（`yingmi` / `qieman` / `co-brand`，缺省为 `yingmi`）、`skill`、`eyebrow`、`audience`（client/advisor）、`source_style`（compact/detailed，默认 compact）、`demo`（演示必须 true）、`confidential`、`metrics`、`sections`。生产报告不能保留演示数据。`brand` 只表示页眉用哪张包内标识，不改变图表、来源或风险文案；选用规则和页眉宽度见 [design-system.md](reporting-design-system.md)，不得按 Skill 或示例 JSON 推断。

`disclaimer_id` 取 `research | planning | allocation | product`。构建器按共享 [delivery.md](reporting-delivery.md) 中受版本控制的四条固定声明自动注入 MD 与 HTML，并写入 HTML 的 `yingmi-disclaimer-version` meta；自由填写的 `risk_notes` 不能替代、覆盖或改写固定声明。

`skill` 标记业务场景，默认不生成眉题。`eyebrow` 仅在用户有明确栏目需求时填写中文；`subtitle` 仅在 `show_subtitle=true` 时显示。默认 `chart_interaction=true`，HTML 报告内联本地交互（悬停明细、缩放、平移、还原）；显式设为 false 可关闭。PDF、打印和禁用脚本时仍使用构建期静态 SVG。

`data_scopes:[{label,as_of}]` 在标题下集中展示净值与业绩、风险、持仓等关键日期。compact 模式中，与这些日期相同的指标/图表/来源不重复显示日期；底稿和 HTML 的 `data-as-of` 保留逐项关联，未列入概览的日期在对应组件显示。表格若同列都是相同日期，将其改为表级 `as_of`；不要在每行写日期。不可将不同口径合并成“所有数据截至今天”。

`source_style="compact"` 为默认客户版，隐藏正文高频脚注但在文末保留真实来源名称；`detailed` 保留逐项脚注、日期与计算方法。两者都保留底稿完整来源，不把多种资料模糊合并为一个来源类型。

`sources` 是非空数组：每项有唯一 `id`、`label`、`as_of`，可选真实公开 `url`（http/https，不含认证凭据）。标签表达读者可理解的实际来源，例如“用户提供的组合快照”“盈米策略业绩数据”；内部操作名和接口路径不得进入客户来源标签。

- `kind` 可选 `api`、`web`、`user`、`derived`、`other`；没有 URL 不是错误，不造公开链接。
- `derived` 来源须填 `method`（公式、区间与关键处理）和 `based_on:[其他来源id...]`；不把计算结果伪装成接口直接返回。
- 详细来源样式下，HTML 正文脚注跳到报告内的来源条目；有 URL 时再提供“查看原始资料”。简洁来源样式保留实际来源名称，不显示“无公开网页”，也不把 operation ID 或内部接口路径写进客户报告。
- `id` 只用于输入关联；展示编号由脚本生成，不暴露内部代号。不得把接口凭据、会话地址或原始个人资料加入来源。

1.2/1.3 中，每个带来源的文本对象都必须填写：

- `claim_type`：`fact | attributed_view | analysis | scenario | illustration | limitation | unknown`；
- `evidence_status`：`confirmed | observed | attributed | analysis | hypothesis | conflict | insufficient`。

这项要求覆盖摘要、摘要要点、段落、takeaway、bullet 和 comparison item。1.0/1.1 可不填；若填写，值仍须属于上述枚举。

`summary={text,source_ids:[id...],claim_type,evidence_status,points?:[...]}`。`text` 是简短主结论，`points` 是可选的少量关键判断；摘要聚焦结论含义，指标卡承载相应数字。文本按纯文本处理；要点使用数组，每条表达一个独立判断。

`text` 与 `points` 分工明确，不得互相复述：`text` 给整体定性——这是什么、最大特点、最大代价；`points` 给 `text` 之外的分项证据，每条覆盖不同维度，例如业绩持续性、回撤代价、归因来源、基准口径。已在 `text` 中说过的判断不再写进 `points`；已由指标卡展示的数字不在摘要中重复列举，摘要只在该数字本身即结论时引用它。同一事实同时出现在主句、要点和指标卡三处即为重复，应删到只保留信息量最高的一处。

1.2/1.3 的 `risk_notes` 为对象数组，每项至少包含 `text`、`claim_type`、`evidence_status`。`fact`、`attributed_view`、`analysis`、`scenario`、`limitation` 都必须包含 `source_ids` 和 `as_of`，渲染时显示日期与引用；只有 `illustration`、`unknown` 允许无来源和日期。1.0/1.1 继续接受完整文字数组。结构化风险说明用于报告自身的具体风险与局限，不能代替固定声明。

当 `audience="client"` 时，构建器会递归检查整个输入，拒绝 MCP PascalCase、lowerCamel 和明确的连字符工具名（例如 `getFundIndustryPreference`、`searchRealtimeAiAnalysis`、`fund-recovery-ability`），拒绝客户正文出现 `schema_version`、`source_ids`、`claim_type`、`evidence_status` 等 Schema 字段名文本，以及 `operationId`、`/api/` 内部路径；名称含 `credential`、`token`、`secret`、`password` 的敏感字段键继续拦截。校验允许输入本身必需的结构键，只检查它们是否被写进面向客户的文本，避免误伤普通中文。

客户版的摘要要点数、指标数、主章节数和主表格行数由内容需要决定，脚本在 `warnings` 中给出复核提示。篇幅服务于判断：首屏放置能改变结论的内容，完整明细可放 `role="appendix"`；完整分析按问题展开所需章节。

## 指标

每项：`label`、`value`、`unit`、`as_of`、`source_ids`；可选 `decimals`（0—6）。缺失用 `value:null` 并填写 `missing_reason`。

可选 `group` 为卡片组标题，使用读者可直接理解的名称，例如“关键指标”“风险指标”；“截面”“穿透”等内部术语不进入面向客户的标题与副标题。`priority` 为 `primary`（默认，卡片）或 `secondary`（补充指标表）。只把最能支持主结论的指标放在首屏；脚本不自行删减或降级指标。同组指标的来源和日期完全一致时，共享一条来源说明；不一致时保留逐项映射。

单位：

- `percent`：输入小数，0.12 显示 12.00%，不能把 12 当 12%；
- `yuan` / `wan_yuan`：按输入本来的元/万元，不隐式换算；
- `currency_cny` / `currency_usd` / `currency_hkd`：分别显示为元、美元、港元；不接受币种不明的 `currency`；
- `shares`：显示为份；
- `calendar_days` / `trading_days`：分别显示为个自然日、个交易日；
- `index_points` / `people`：分别显示为点、人；
- `number` / `score` / `ratio` / `level` / `months` / `years`：对应数值与单位。`score` 仅用于工具或经确认规则实际支持的评分；夏普比率使用 `ratio`，风险等级使用 `level`。

## 章节

每项有 `title`，以及需要的组合：

- `paragraphs:[{text,source_ids}]`：文字证据/解释；
- `takeaway:{text,source_ids}`：本节一句话判断，在图表前显示；
- `bullets:[{text,source_ids}]`：彼此独立的要点；
- `comparison:[{title,items:[{text,source_ids}]}]`：2–3 组语义对照，例如“较匹配的需求／不匹配的需求”；颜色遵循 [design-system.md](reporting-design-system.md) 的中性指标与语义色规则；
- `table:{columns:[...],rows:[[...]],as_of,source_ids}`：同宽行列，null 显示缺失；单元格文字不支持 HTML；
- `chart:{type,title,unit,labels:[...],series:[{name,values:[...]}],as_of,source_ids,note?}`；
- `image:{path,caption,as_of,source_ids}`：接收当前任务已授权的本地 PNG/JPEG/WebP，文件位于输入目录或 `--asset-dir` 内，单张不超过 10MB。资源输入由调用方先完成授权、下载与格式确认；构建器只读取本地位图，不执行 SVG 内容。

可选 `role="appendix"` 标记口径、计算或限制说明，使用较弱的视觉层级；重要风险保持在正文可见层级。每节围绕一个主判断组织相应图/表和必要解释。脚本按“判断—图/表—解释/要点—对照”排列；必须在图前说明的关键前提放入 `takeaway` 或图表 `note`。

图表可选 type：line/bar/donut/heatmap。值必须有限，允许时间序列 null 断点；全空序列不能绘图。donut 只接收一个完整、同层级的非负系列，百分比合计必须为 1。六大类配置可给与 labels 同长度的 `asset_keys`：equity/fixedIncome/overseasEquity/overseasFixedIncome/commodity/cash。

bar 的序列必须在含义、区间和单位上可比较。所有可读取 Schema 版本都会拒绝把累计收益、年化收益、最大回撤、波动率和短期区间收益等不同语义混在同一柱图；旧输入兼容不包含误导性图表豁免。不可比指标应拆成指标组、风险表或同类区间收益图。若取到了连续净值或回撤序列，优先用 line 展示路径。基金/策略净值走势的默认输入是**近一年日频**（约两百个交易日），标题写明区间；回撤图必须与净值图共用同一 `labels` 与同一频率。不要把日频抽成月末再交给构建脚本——保留实际起伏，不能通过稀疏抽样掩盖风险。只有三年以上长周期或接口只返回月度时才用更粗频率，并在 `note` 写明。

多系列 line 使用不同虚线模式和 marker 元数据，避免只靠颜色区分；单系列保持实线。被缺失值隔开的单个孤立观测点会绘制可见点标记。

折线图可选 `y_axis_scale="data"`，按数据范围显示纵轴，适用于变化较小的净值序列；此时必须在 `note` 明示纵轴并非零起点，不能夸大差异。默认按数据范围展示，需注明非零起点；显式 `zero` 保留零基线；柱状图不支持截断基线。

heatmap 只用于相关性，unit=number；labels 与 series 名称顺序一致，方阵对称、范围 [-1,1]。

图表按数据形态和阅读目标选择。多章节报告采用文字或表格即可完整表达时，在顶层 `visualization_note` 记录原因（例如仅有文本规则、缺少可比数据）；有效说明可满足可视化复核要求，正文仍保留相关数据局限。图表数据必须来自已核验事实，不得为了消除提示编造图表。

## 最小输入

```json
{
  "schema_version": "1.3",
  "title": "资料核对摘要",
  "as_of": "2026-08-26",
  "brand": "yingmi",
  "audience": "client",
  "disclaimer_id": "research",
  "demo": true,
  "sources": [{"id":"s1","label":"合成演示输入","as_of":"2026-08-26"}],
  "summary": {
    "text":"这是演示结构，不包含真实产品结论。",
    "source_ids":["s1"],
    "claim_type":"illustration",
    "evidence_status":"confirmed"
  },
  "risk_notes": [{
    "text":"示例不构成投资建议。",
    "claim_type":"illustration",
    "evidence_status":"confirmed"
  }]
}
```

五份内置合成示例均已迁移到 1.3，覆盖研究、规划、组合与策略结构。脚本仍可读取 1.0/1.1/1.2；当前客户稿质量检查同样适用。脚本从解压后的本地文件组装报告；资源字段使用文件路径，压缩库与图片 Base64 不属于输入契约。

## 1.3：同源数值与客户稿检查

`calculated_facts` 用于原始、完整、正数、按 ISO 日期升序且日期唯一的单系列净值。先给原始 line 图设置 `key`，再定义派生事实：

```json
"calculated_facts": [
  {"id":"nav_low","chart_key":"nav","operation":"min","unit":"number","decimals":4},
  {"id":"mdd","chart_key":"nav","operation":"max_drawdown","unit":"percent","decimals":2}
]
```

正文引用 `{{fact:nav_low}}`、`{{date:nav_low}}`，由构建器填值；同值出现多次时取首次日期。可用 operation：first、last、min、max、period_return、max_drawdown、count；仅 first、last、min、max 和 max_drawdown 有日期。收益与回撤必须 unit=percent。指标卡可用 `fact_id` 替代手工 value；同时传 value 时必须一致（绝对容差 1e-6）。这些只是给定序列的区间统计：单位净值的起止变化不自动等于含分红再投资的收益，不能替代复权业绩。

回撤图填写 `derived_from:"nav"`、title、as_of、source_ids，可省略 type/unit/labels/series，构建器自动填充并采用 `y_axis_scale="drawdown"`，上界为 0。若同时提供日期或数列，必须与原序列计算一致。仍需为派生来源填写 kind=derived、method、based_on；源序列的真实性及分红口径由业务核验。

客户稿阻止 evidence_status=conflict/insufficient、claim_type=unknown，以及未标记为 scenario/illustration 的 hypothesis。不要把不确定判断改标签绕过校验。已确认的资料缺口可写 claim_type=limitation、evidence_status=confirmed，并提供对应来源和日期；只陈述已知缺口及其影响。顾问工作稿可保留未决证据，不得直接转发客户。

相似段落、口语化或制作说明、重复日期列会返回编辑警告；警告记录留在工作区，编辑复核后再交付。脚本不保证识别所有错误，也不验证外部来源的真实性。详见 [editorial.md](reporting-editorial.md)。

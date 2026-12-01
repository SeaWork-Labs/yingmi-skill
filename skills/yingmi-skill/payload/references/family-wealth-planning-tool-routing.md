# 工具路由

当前开放平台可用的是家庭规划分析 MCP；个人账户实时持仓工具不在本 MCP 注册中。工具输出字段以本次实际返回为准。

## 家庭与财务基线

| 工具 | 关键入参 | 使用场景 | 调用前要求 |
|---|---|---|---|
| `AnalyzeFamilyMembers` | `familyMembers[]`：`role`、`name`、`gender`、`birthDate`、`occupation`、`residenceCity`，可选 `ageDescription` | 用户需要生命周期或家庭成员结构分析 | 仅在生命周期判断确有价值且用户愿意提供所需字段时调用；普通快问采用已提供的最小必要信息 |
| `AnalyzeIncomeExpense` | `annualIncome` 与 `annualExpense` 的全部数值字段 | 收入、支出、结余和必要支出分析 | 年/月口径统一；未提项目不能直接填 0，须用户确认 |
| `AnalyzeAssetLiability` | `totalAssets` 与 `totalLiabilities` 的全部分类字段 | 资产结构、负债结构和净资产分析 | 估值日期与家庭/个人口径明确；资产与负债不要重复计入 |
| `AnalyzeFinancialIndicators` | 总资产负债、流动/投资资产负债、年收支、年投资收入、`monthlyEssentialExpense` | 财务健康指标 | 优先使用前三个工具的已验证汇总值；月必要支出按下方来源链传递，不要将毛收入与税后支出混用 |

### `AnalyzeIncomeExpense` 字段组

- 年收入：`salary`、`bonus`、`rentalIncome`、`housingFundWithdrawal`、`investmentIncome`、`businessIncome`、`otherIncome`。
- 年支出：`dailyExpenses`、`utilityBills`、`transportation`、`mortgagePayment`、`carLoanPayment`、`parkingLoanPayment`、`insurancePremium`、`educationExpenses`、`medicalExpenses`、`travelExpenses`、`otherExpenses`。

### `AnalyzeAssetLiability` 字段组

- 流动性资产：`cash`。
- 投资性资产：`fixedDeposit`、`bankFinance`、`fund`、`stock`、`savingsInsurance`、`pension`、`investmentProperty`、`other`。
- 自用性资产：`residentialProperty`、`vehicle`、`parkingSpace`。
- 自用性负债：`residentialPropertyLoan`、`carLoan`、`parkingSpaceLoan`。
- 投资性负债：`investmentMortgage`、`investmentLoans`。
- 流动性负债：`creditCard`、`personalLoan`、`other`。

### `monthlyEssentialExpense` 来源链

1. 先以完整且已确认的收入、支出字段调用 `AnalyzeIncomeExpense`；
2. 读取该次结果中明确返回的“月必要性支出”口径；
3. 不改名、不年化、不与月总支出或月结余混用，原值传给 `AnalyzeFinancialIndicators.monthlyEssentialExpense`；
4. 同时从 `AnalyzeIncomeExpense` 复用年收入、年支出和年投资收入，从 `AnalyzeAssetLiability` 复用资产负债汇总，确保主体与数据时点一致。

若收支工具未返回该字段、结果口径不明或基础支出项不完整，则不调用指标工具：先请用户确认同口径的月必要性现金流出，或只展示已验证的收支/资产负债基线。不得用 `annualExpense ÷ 12`、应急金目标倒推值或任意必要支出分类自算值冒充接口来源。

## 全周期现金流

`AnalyzeCashFlow` 用于多年家庭现金流，不替代单目标复利计算。

| 入参 | 说明 |
|---|---|
| `currentInvestableAssets` | 当前可投资产；不得把自住房、车辆等不可投资资产直接计入 |
| `returnRateConfig[]` | 按本人年龄段提供 `startAge`、`endAge`、`rate`；全部是情景假设 |
| `familyMembers[]` | `role`、`name`、`initialAge` |
| `continuousIncome[]` | 收入类型、金额、本人起止年龄、可选增长率 |
| `continuousExpenses[]` | 支出类型、金额、本人起止年龄、可选通胀率 |
| `oneTimeIncome[]` / `oneTimeExpenses[]` | 类型、金额和发生年龄；一次性项目的起止年龄通常相同 |

使用规则：

- 以本人年龄作为时间轴时，要向用户说明配偶、子女目标如何映射到本人年龄。
- 收入和支出金额的年/月口径必须按接口预期统一；无法确认时先问，不自行换算。
- `returnRateConfig` 缺少可信假设时，缺省使用明确标注的 0% 压力基线，或请用户确认其他情景。
- 输出资金缺口年份、关键目标节点和假设敏感性；不要把远期终值写成保证。

## 单目标确定性计算

使用 [../scripts/goal_math.py](../scripts/goal_math.py) 处理：

- 已知本金、月投入、期限和年化假设，计算目标期终值；
- 已知目标、期限、本金和年化假设，反推月投入；
- 已知目标、本金、月投入和年化假设，反推所需时间。

脚本从标准输入读取 JSON 并输出 JSON。`annual_return` 采用用户确认值；未确认时仅可显式设置为 0% 压力基线并标注情景性质。

```json
{
  "mode": "required_monthly_contribution",
  "target_amount": 500000,
  "current_amount": 50000,
  "years": 10,
  "annual_return": 0.05,
  "contribution_timing": "end"
}
```

`contribution_timing=end` 表示每月末投入；`begin` 表示每月初投入。需要多情景时分别以经确认的收益率调用并并列展示，不能把“乐观”情景当基准。

目标平台不能执行 Python 时，使用相同口径透明计算：令月收益率 `r=(1+annual_return)^(1/12)-1`、月数 `n=round(years×12)`；期末投入的终值为 `current×(1+r)^n + monthly×((1+r)^n-1)/r`，`r=0` 时月投入终值为 `monthly×n`，期初投入再乘 `(1+r)`。反推月投入使用同式代数求解；反推年限使用可靠计算器逐月求解。无法可靠执行计算时，输出公式、已知项和缺失项，不给近似数字冒充脚本结果。

## 四笔钱/综合规划的两段方案复核

`AnalyzeInvestmentPerformance` 只在四笔钱或综合规划已经明确可投资资金、并能归并为中短期与中长期两段时使用：

| 入参 | 来源与规则 |
|---|---|
| `totalInvestableAssets` | 已剔除应急金、近期刚性支出和不可投资资产后的总额 |
| `shortMediumTermScheme` | `type` 使用“中短期配置方案”，金额来自稳钱及适合纳入的近中期投资资金；`annualReturn` 必须有用户确认或可追溯情景来源 |
| `mediumLongTermScheme` | `type` 使用“中长期配置方案”，金额来自长钱及适合纳入的长期资金；即使金额为 0，也按当前 Schema 传完整对象 |
| `expectedReturnRate` | 可选；优先用户确认，其次复用现金流情景中的报酬率。禁止依赖接口默认 4% 作为规划基准 |

使用前检查两段金额非负，并披露“两段金额之和”与 `totalInvestableAssets` 的差额。活钱中承担日常支付、应急或近期刚性用途的部分，以及保险保障，不能为了凑总额塞入两段投资方案。

分工边界：

- 本 Skill 用该工具回答“家庭可投资资金按中短期/中长期两段安排是否自洽、收益假设是否满足规划预期”；
- `advisor-allocation` 在已有具体两段实施方案或现有方案复核时，可用它做方案级可行性证据，并继续负责大类权重、模型/基金/策略和交易条件；
- 两边都不得把接口输出当作大类配置生成器，也不得重复调用同一组已验证输入；从家庭规划转交时一并传递金额、期限和假设来源。

## 失败与降级

- 家庭成员工具缺字段：跳过生命周期工具，使用用户已明确的年龄与责任做有限判断。
- 收支或资产工具缺字段：列出需要用户确认的“未知/确认为 0”项；不得先填 0 再调用。
- 指标工具失败：展示经过核对的基础汇总，不生成评级或综合分。
- 两段方案工具失败：保留四笔钱金额、期限和假设，删除加权收益或可行性判断，不转由目标复利脚本冒充。
- 现金流工具失败：保留单目标计算和定性时间轴，不伪造年度序列。
- 单目标脚本报错：检查模式所需参数、数值单位和收益率范围；修正输入后最多重跑一次。
- 额度、权限或授权失败：说明受影响模块并停止该工具链，不以其他工具冒充。

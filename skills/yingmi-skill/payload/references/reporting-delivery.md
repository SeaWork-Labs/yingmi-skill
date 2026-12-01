# 报告制作与交付

首次制作 MD/HTML/PDF 时读取本页；普通问答不加载全部报告资源。先读 [中文成稿规则](reporting-editorial.md)，输入格式见 [report-data.md](reporting-report-data.md)。

## 默认交付

用户只说“给我做一份某基金分析 PDF”，采用中文客户研究稿，通常约 4–6 页；页数是编辑参考，不得裁剪必要事实或风险。用户指定 PDF 时，最终只链接核验过的 PDF；HTML、JSON、脚本留在任务工作区，除非用户要求不额外交付。简单问题直接用对话 Markdown。用户明确品牌、语言、模板和篇幅时优先遵循。

## 制作流程

1. 核对基金身份、数据日期、区间、份额、币种、分母、基准和字段定义。工具返回不自动证明模型解释正确；冲突和未知项先核验。
2. 按 editorial.md 完成客户成稿，再整理 schema_version="1.3" 的输入。不要从工具清单机械生成全部章节；原始返回、参数、失败记录留在底稿。品牌选择与页眉标识尺寸以 [design-system.md](reporting-design-system.md) 为准：未指定时用 `yingmi`，只用构建器输出的页眉，不手写 logo 宽高。
3. 用 data_scopes 集中列示公共日期，内部指标日期保留。净值极值、日期、收益与回撤使用 calculated_facts 和正文占位符；回撤图通过 derived_from 复用净值图。
4. 运行输入校验、构建和 HTML 检查：

```text
python scripts/validate_report.py report.json
python scripts/build_report.py --input report.json --output output/report --format both
python scripts/validate_report.py output/report.html
```

处理 warnings：修正文案，或在工作区复核记录中说明保留理由；不把告警和处理过程打印给客户。ok=true 仅表示结构、已声明计算关系及静态检查通过，不证明事实和全部文案正确。客户稿拒绝 conflict、insufficient 或 unknown 结论。已核实的资料缺项可标为 limitation，不能借此包装未核验投资结论。

5. 需要 PDF 时使用本地导出：

```text
node scripts/export_pdf.mjs --input output/report.html --output output/report.pdf
```

支持 --python <Python路径>、--playwright <node_modules目录>、--browser <浏览器路径>。先执行 HTML 预检；Playwright 提供页码和字体检查。只有依赖或浏览器启动失败允许本机浏览器回退，内容错误不得回退掩盖。回退使用独立临时配置，不读取日常浏览器资料，缺少页码/字体审计会告警。依赖安装和外部服务须有对应授权，不自行修改系统配置。

6. **查看实际 PDF 全部页面**：标题跟随内容；短表不只剩一行跨页；图例轴字清楚；无异常大空白、乱码和重叠；风险来源完整；页码可见。调整输入信息量和顺序后重新生成；共享样式问题修源文件，不手改交付 HTML。禁止缩小字号、删除必要风险或平滑真实净值来美化报告。
7. 复读摘要与正文：摘要每个判断有正文支持；数值与图同源；收益率/贡献/超额、任职回报等定义一致；来源可定位。最终回复只写已生成报告、PDF 链接和最多 1–2 条重要限制，不描述 Schema、research 声明注入或脚本复跑。

## 固定声明与权限

客户稿按用途选择 disclaimer_id：research / planning / allocation / product。中文文本和独立版本仅由构建器 DISCLAIMERS / DISCLAIMER_VERSION 维护，业务 Skill 不复制。声明不能替代正文核验。

个人资料先最小化、去标识化并标 confidential=true。分析与本地文件生成不等于发送客户、CRM 写回、交易或外部处理授权。远端 PDF 仅在服务可用且用户授权覆盖处理的数据时考虑。

## 降级与兼容

没有 Python 或可靠 PDF 导出能力时，只交付实际可完成的 Markdown 并说明 PDF 缺口；不自行另造 HTML 模板绕过检查，也不将 HTML 改扩展名。用户只要 PDF 时如实说明未完成部分。

1.0/1.1/1.2 结构继续兼容，但必须通过当前内容和数学检查。文件默认不覆盖，明确更新本任务产物时用 --force。HTML 图表默认开启本地交互；显式设置 chart_interaction=false 可关闭。PDF 无需交互，导出时恢复静态 SVG。

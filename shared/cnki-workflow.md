# 共享知网配件：检索、可选全文与证据交接

此文件供三套主流程在需要补充中文文献时读取。先读 [cnki-download-local](../.agents/skills/cnki-download-local/SKILL.md)，按用户当前主题拟检索词，不加入预设学科。三套主流程共用该目录下唯一的可执行配件，无需另外部署旧版知网应用。

以下命令以 **Academic-Skills 根目录**为工作目录；从别处调用时，使用脚本完整路径。输出目录由用户课题决定。

## 在什么情况下进入配件

- 用户需要找论文、补文献、建立候选文献库时进入。只要清单时只检索。
- 已给足够的论文/题录，或只修改、审核、排版已有文本时，直接走主流程，不强制上网。
- 明确需要阅读全文（用户要求下载或建立可精读全文库）时，筛选题录后调用下载。没有明确全文需求时，不自动下载。
- 核心期刊、年份、语种按用户要求筛选。核心期刊需另查带版本的目录，不把未核实标为非核心。

## 执行与续跑

```text
node cnki.cjs doctor
node cnki.cjs search --topic "用户主题" --keyword "该主题的同义词" --out "work/主题/search"
```

检索产生 catalog.json、catalog.md、search-progress.json。读取状态后筛选目标编号。验证码/登录暂停时让使用者在专用 Chrome 手动完成，再用原参数与目录继续。参数不同时换新目录，不混写同一快照。

用户要求全文时：

```text
node cnki.cjs setup-pdf
node cnki.cjs download --catalog "work/主题/search/catalog.json" --id "实际库代码:实际编号" --out "work/主题/search"
```

setup-pdf 仅首次缺 PDF 依赖时执行。下载不会提供机构权限。缺权限、验证码、无法确认归属或格式不支持按报告处理，不以改换下载路线伪装成功。当前版本真实题录已取得过，但最近一次真实全文尝试未确认下载；接入不等于全文可用性已验收。

## 给下游的交接

筛选后导出。--id 可重复；省略时交接当前全部题录。仅统计或分析候选库时，可不传下载报告。输出必须是新目录，不覆盖先前的证据快照。

```text
node .agents/skills/cnki-download-local/scripts/handoff.cjs --catalog "work/主题/search/catalog.json" --out "work/主题/handoff" --id "实际库代码:实际编号"
```

已尝试全文时追加 --download-report "work/主题/search/download-report.json"。各主流程的 scripts/cnki-handoff.cjs 也支持相同参数。

| 文件 | 用途 |
|---|---|
| source-catalog.json | 原题录快照，核对检索范围 |
| source-download-report.json（可选） | 原下载报告，不从题录推断下载成功 |
| literature.json | 统计与文献清单，保留 ID、作者、来源、日期和命中词 |
| records.ris | S03 解析器输入，页面字段派生文件，非知网原生导出 |
| handoff.json | 主题、查询、检索状态、源文件哈希、字段缺失和逐篇证据状态 |

evidence.fulltextVerified 只在下载报告为 ok 且当前文件哈希与报告一致时成立；rawVerified 只表示原件哈希一致，不代表能读出全文。core:null 表示尚未核验目录。题录无摘要、原生关键词、参考文献 CR 和被引次数时保持缺失；不能把命中词填成作者关键词，也不能据题名写研究结果。

后续精读仍需实际读取 PDF、核对题名与作者并保存页码/摘录。文件验证不代表论点获得原文支持。交接中的 PDF 路径为当前电脑实际路径，迁移文献库后需重新核验；分发 Skill 包不含用户论文或登录状态。

## 三套主流程如何接续

1. **CN核心期刊写作skill**（`cn-core-journal-writing-skill`）：文献分析前用 `literature.json` 建表；有实际全文时再精读/比较，没有全文时只筛题录。随后进入大纲与写作。
2. **CN综述写作skill**（`cn-review-writing-skill`）：主题卡后、数据分析前接入。`generic_stats.py` 可直接解析 `literature.json`；统计结果必须披露检索范围与状态。方法/发现/证据等级编码须读摘要或全文，不能自动补全。
3. **毕设开题研究skill**（`thesis-proposal-research-skill`）：S03 前取题录，以 `records.ris` 导入既有转换器。`handoff.json` 作为旁置证据保留，不声称转换器保留了它不支持的全部字段。CiteSpace 所需 CR 若缺失则如实处理，不构造不存在的引文网络。

统计命令示例（以 handoff.json 的真实截止日期、查询和 searchStatus 替换 source-note 示例文字）：

```text
python cn-review-writing-skill/scripts/generic_stats.py --input "work/主题/handoff/literature.json" --domain "用户主题" --report-out "work/主题/统计.md" --source-note "CNKI；实际检索范围与截止时间见同目录 handoff/handoff.json；检索状态按交接记录披露"
```

若检索因验证码等中断，摘要和统计报告均明确标为部分题录，不能写成检索完成或领域全量。

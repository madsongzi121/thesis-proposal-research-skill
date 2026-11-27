# 毕设开题研究skill · Thesis Proposal Research Skill

> **中文简介**：面向毕业设计、学位论文开题与人文/数字人文研究的 12 模块技能套件。涵盖学校模板逆向、文献题录转换、CiteSpace 计量防伪审计、学术史谱系梳理、GB/T 7714 引文核验、Word 原生批注保护性修订与离线汇报演示——按你的一句话需求自动裁剪最短路径，绝不强行跑满全套。
>
> **English Summary**: A 12-module AI Skill suite for thesis proposals and humanities/digital-humanities research—covering spec deconstruction, bibliographic conversion, CiteSpace metric auditing, historiographical mapping, GB/T 7714 verification, protected OOXML Word track-changes/comments, and request-driven DAG routing.

![Platform](https://img.shields.io/badge/Platform-macOS%20%7C%20Windows-7C3AED)
![Python](https://img.shields.io/badge/Python-3.9%2B%20(Stdlib%20First)-3776AB)
![Node](https://img.shields.io/badge/Node.js-22%2B%20(CNKI%20Optional)-339933)
![Modules](https://img.shields.io/badge/Modules-12%20Plug--and--Play-blueviolet)

![毕设开题研究skill 流程图](assets/workflow-overview.png)

---

## 一、用大白话说，这玩意儿是干嘛的？

做毕业设计、写开题报告或做人文社科研究，痛点往往特别碎、特别杂：
- 学校发了个 Word 模板，到底每一级标题几号字、页边距多少？自己肉眼看老看漏；
- 从知网 / WoS 导了一堆题录，格式乱七八糟，导入 CiteSpace 报错，或者别人给的计量指标不知道靠不靠谱；
- 导师已经签字通过的前两章**绝对不能动**，只想在第 5 页改两句话并留 Word 批注，怕 AI 把全文改乱；
- 参考文献缺页码、把 DOI 错填成页码、网页文献 `[EB/OL]` 格式不合规……

**这套 Skill 就像一个「12 件套学术工具箱 + 聪明的前台调度员」**：
- **你说要干嘛，它只掏出对应的那把工具**：你说「只改第 5 页错别字并加批注」，它就只调 `S09` Word 保护性批注，绝不拉着你跑前面 8 步；
- **硬核防造假、讲证据**：所有产出文件都有 SHA-256 留痕；缺原文页码就老实标 `[待核原文]`，绝不胡编；导师锁定的章节走底层字节比对，保证一字不改；
- **脚本零重型依赖**：核心调度引擎与大部分工具只用 Python 标准库就能跑，Mac 和 Windows 通用。

---

## 二、12 个模块一目了然（要啥用啥）

```mermaid
flowchart TD
    REQ["你的一句话需求"] --> R["S12 智能路由总控<br/>自动裁剪最短路径"]
    R --> P1["S01 拆解学校 Word 模板"]
    R --> P2["S02-S03 史料采录 & 题录清洗"]
    R --> P3["S04-S06 CiteSpace审计 · 学术史 · 开题综述"]
    R --> P4["S08-S09 引文核验 & Word 原生批注修订"]
    R --> P5["S10-S11 跨屏交互设计 & 离线汇报 HTML"]
```

| 阶段 | 模块 | 大白话说明 | 状态 |
|---|---|---|---|
| **S01** | `thesis-spec-deconstructor` | 把学校发的论文模板拆解成结构化规范清单（字体/字号/边距/样式继承） | ✅ 可用 |
| **S02** | `archaeological-slip-extractor` | 出土文献/简牍等一手史料核定采录与清洗 | ✅ 可用 |
| **S03** | `bibliographic-retrieval-converter` | 知网 / WoS / RIS 文献题录清洗转换 + PRISMA 去重日志 | ✅ 可用 |
| **S04** | `bibliometric-graph-auditor` | CiteSpace 计量图谱拓扑指标防伪审计（防乱解 Q/S 值与中介中心性） | ✅ 可用 |
| **S05** | `historiographical-genealogy-mapper` | 梳理学术史脉络与流派演进时间轴，检查史学断言依据 | ✅ 可用 |
| **S06** | `literature-review-argument-synthesizer` | 把文献梳理升级成「问题驱动」的开题论证综述 | ✅ 可用 |
| **S07** | `evidence-graph-content-organizer` | 文化遗产/研究证据知识图谱结构校验 | 🚧 待验收 |
| **S08** | `academic-citation-verifier` | GB/T 7714 参考文献清洗与著录核验（区分期刊 `[J]` 与网页 `[EB/OL]`） | 🚧 待验收 |
| **S09** | `ooxml-track-annotator` | **Word 原生修订（Track Changes）+ 批注**，支持锁定受保护章节防篡改 | ✅ 可用 |
| **S10** | `cross-screen-narrative-designer` | 展陈/交互毕设的跨屏情境叙事与交互规格评测 | ✅ 可用 |
| **S11** | `academic-deck-html-builder` | 离线学术答辩 HTML 演示系统校验与本地启动器 | 📋 待验收 |
| **S12** | `research-project-pipeline-router` | **总控调度器**：听懂 12 种自然语言需求，按需拼装最小工作流 | ✅ 可用 |

> 完整模块文档与路由规则见 [skills/research-project-pipeline-router/SKILL.md](skills/research-project-pipeline-router/SKILL.md)。

---

## 三、3 分钟快速上手（Mac / Windows 通用）

### 1）直接让总控按你的自然语言规划步骤

```bash
# macOS / Linux（Windows 把 python3 换成 python）
python3 skills/research-project-pipeline-router/scripts/pipeline_router.py plan-request \
  --request "论文第5页有一处年代错别字，要求带Word批注修订，不要动前面已签字章节"
```

### 2）常见单点工具直接跑

```bash
# 拆解学校 Word 论文模板规范（S01）
python3 skills/thesis-spec-deconstructor/scripts/docx_structure_extractor.py --help

# 清洗/转换文献题录 RIS/WoS（S03）
python3 skills/bibliographic-retrieval-converter/scripts/convert_and_clean_records.py --help

# 对 Word 做保护性修订与原生批注（S09）
python3 skills/ooxml-track-annotator/scripts/docx_track_annotator.py --help
```

### 3）（可选）内置知网本地检索配件

缺中文文献时可直接调用（需本机 Chrome + Node.js 22+）：
```bash
node cnki.cjs doctor
node cnki.cjs search --topic "你的开题方向" --out "work/search"
node scripts/cnki-handoff.cjs --catalog "work/search/catalog.json" --out "work/handoff"
# 导出的 work/handoff/records.ris 可直接输入 S03 转换器
```
> 详细检索与证据交接说明见 [shared/cnki-workflow.md](shared/cnki-workflow.md)。

---

## 四、直接对 AI 这样说（复制即用）

- **只改一小段且不能动其他章**：「用 `thesis-proposal-research-skill`，我只要修改第 3 章里的一段话并留下 Word 批注，前面两章导师已签字必须原样保护。」
- **只做开题文献梳理，不做交互设计**：「用 `thesis-proposal-research-skill`，帮我理清【你的选题】的学术史脉络和开题综述，跳过交互设计和 HTML 演示。」
- **只查文献并清洗去重**：「只跑 S03，把我的知网和 WoS 题录合并去重，输出 PRISMA 清洗记录。」

---

## 五、目录结构

```text
thesis-proposal-research-skill/
├── README.md                  # 本说明文档
├── cnki.cjs                   # 知网本地检索快捷入口
├── skills/                    # S01~S12 全部 12 个专业模块（含 SKILL.md、scripts/、references/）
├── scripts/
│   ├── cnki.cjs               # 知网检索入口
│   └── cnki-handoff.cjs       # 知网题录证据交接脚本
├── shared/cnki-workflow.md    # 知网检索与交接规范
└── .agents/skills/cnki-download-local/  # 内置共享知网配件
```

---

## 六、系列仓库

- **[CN核心期刊写作skill](https://github.com/madsongzi121/cn-core-journal-writing-skill)**：单篇核心期刊 / 学位论文写作、审查、降重、Word 排版
- **[CN综述写作skill](https://github.com/madsongzi121/cn-review-writing-skill)**：大批量文献全景统计、自动制图、多智能体长篇综述与审核闭环
- **毕设开题研究skill**（本仓库）：12 模块毕设开题、文献计量防伪、学术史谱系与 Word 保护性批注修订

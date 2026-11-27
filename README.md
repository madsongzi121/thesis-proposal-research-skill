# Thesis Proposal Research Skill (毕设开题研究skill)

一套面向毕业设计、学位论文开题与人文/数字人文研究的 **12 模块跨平台 AI Agent Skill 套件**（支持 macOS 与 Windows）。

它串联了**从学校模板规范逆向 → 一手史料采录与多源题录清洗 → CiteSpace 计量防伪审计与学术史谱系梳理 → 开题综述论证 → GB/T 7714 引文核验 → OOXML Word 保护性修订与原生批注 → 跨屏交互设计与离线汇报演示**的完整研究链路，并内置**智能阶段路由总控（`S12: research-project-pipeline-router`）**，根据用户的自然语言诉求动态裁剪最小必要路径——例如仅需修改单句并保留 Word 批注时，只调度 `S09`，绝不机械强跑全部 12 步。

---

## 智能路由机制（AI 如何按不同研究诉求动态裁剪路径）

```mermaid
flowchart TD
    Start["用户输入研究诉求 / 打开课题目录"] --> S12["S12 research-project-pipeline-router<br/>意图解析 + 动态裁剪最小 DAG + 交接治理"]
    S12 -->|Path A: 仅修改单句 / 锁定已签字章节| S09["S09 OOXML 保护性修订与原生批注<br/>受保护章节字节级防篡改"]
    S12 -->|Path B: 仅做文献检索与题录清洗| S03["S03 多源题录转换与 PRISMA 去重<br/>支持知网 / WoS / RIS"]
    S12 -->|Path C: 纯质性学术史梳理（不做计量）| S05["S05 学术史谱系长轴与断言核查"]
    S05 --> S06["S06 问题驱动型开题综述与论证"]
    S12 -->|Path D: 完整毕设开题全链路| S01["S01 学校论文模板逆向与规范解构"]
    S01 --> S02["S02-S03 史料采录与文献题录清洗"]
    S02 --> S04["S04 CiteSpace 计量图谱防伪审计"]
    S04 -.完整闭环.-> S06
    S06 -.完整闭环.-> S08["S08 GB/T 7714 句级引文核验"]
    S08 -.完整闭环.-> S09
    S06 -.可选交付.-> S11["S10 跨屏叙事设计 / S11 离线汇报 HTML"]
```

---

## 套件模块一览（12 个专业模块）

| 阶段 | 模块名称 | 核心职责 | 适用场景与当前状态 |
| :--- | :--- | :--- | :--- |
| **S01** | [`thesis-spec-deconstructor`](skills/thesis-spec-deconstructor/SKILL.md) | **论文模板逆向与规范解构** | 拆解学校 Word 模板的样式继承、字号、边距与层级契约（✅ 可用） |
| **S02** | [`archaeological-slip-extractor`](skills/archaeological-slip-extractor/SKILL.md) | **出土文献整理本核定采录** | 一手史料/简牍记录的标准化清洗、归档与排除留痕（✅ 可用） |
| **S03** | [`bibliographic-retrieval-converter`](skills/bibliographic-retrieval-converter/SKILL.md) | **多源题录转换与 PRISMA 清洗** | 清洗转换知网 / WoS / RIS 题录并输出去重日志，绝不伪造缺失语种或字段（✅ 可用） |
| **S04** | [`bibliometric-graph-auditor`](skills/bibliometric-graph-auditor/SKILL.md) | **CiteSpace 计量图谱防伪审计** | 核验共现网络拓扑指标（Q/S 值、中介中心性等）语义准确性（✅ 可用） |
| **S05** | [`historiographical-genealogy-mapper`](skills/historiographical-genealogy-mapper/SKILL.md) | **学术史谱系长轴构建** | 梳理研究流派演进时间轴，核查史学断言的年代与证据链（✅ 可用） |
| **S06** | [`literature-review-argument-synthesizer`](skills/literature-review-argument-synthesizer/SKILL.md) | **开题综述与问题驱动论证** | 将文献矩阵综合为问题驱动型学术综述与开题论证框架（✅ 可用） |
| **S07** | [`evidence-graph-content-organizer`](skills/evidence-graph-content-organizer/SKILL.md) | **证据知识图谱结构校验** | 校验研究证据单元与双框架本体的结构一致性（🚧 待验收） |
| **S08** | [`academic-citation-verifier`](skills/academic-citation-verifier/SKILL.md) | **GB/T 7714 句级引文核验** | 清洗参考文献著录项，区分期刊 `[J]` 与电子文献 `[EB/OL]` 规则（🚧 待验收） |
| **S09** | [`ooxml-track-annotator`](skills/ooxml-track-annotator/SKILL.md) | **OOXML 保护性修订与原生批注** | 在保留原有排版与锁定章节零篡改前提下写入 Word 修订痕迹与批注（✅ 可用） |
| **S10** | [`cross-screen-narrative-designer`](skills/cross-screen-narrative-designer/SKILL.md) | **跨屏情境叙事与交互设计** | 针对展陈/数字媒体毕设进行多屏角色分配与交互规格评测（✅ 可用） |
| **S11** | [`academic-deck-html-builder`](skills/academic-deck-html-builder/SKILL.md) | **离线学术汇报 HTML 系统** | 校验离线 HTML 答辩演示包无私有路径泄漏并提供零依赖本地启动器（📋 待验收） |
| **S12** | [`research-project-pipeline-router`](skills/research-project-pipeline-router/SKILL.md) | **全流程阶段路由与交接治理（总控）** | 解析自然语言研究诉求、计算并发 DAG、执行 SHA-256 交付物契约核验（✅ 可用） |

---

## 快速安装与使用

### 1. 加载到 AI 工具（Claude Code / Codex / Antigravity / Cursor / Gemini CLI）
将本仓库放入工作区或对应工具的 skills 目录，在对话开头提示 Agent：
> 「请先阅读 `skills/research-project-pipeline-router/SKILL.md`，根据我当前的课题进度与需求，规划最小执行路径并跳过不需要的阶段。」

### 2. 本地脚本运行（macOS 与 Windows 通用）

核心调度与大多数校验脚本基于 Python 标准库开发，零重型外部依赖（macOS/Linux 用 `python3`，Windows 用 `python`）：

```bash
# 1) 自然语言请求智能规划（输出推荐 DAG、跳过项与脚手架 manifest）
python3 skills/research-project-pipeline-router/scripts/pipeline_router.py plan-request \
  --request "仅修订论文第5页年代错别字并添加Word批注，保持前面已签字章节原样保护"

# 2) 按需单独调用各阶段脚本（示例：S01 模板逆向 / S03 题录转换 / S09 保护性批注）
python3 skills/thesis-spec-deconstructor/scripts/docx_structure_extractor.py --help
python3 skills/bibliographic-retrieval-converter/scripts/convert_and_clean_records.py --help
python3 skills/ooxml-track-annotator/scripts/docx_track_annotator.py --help

# 3)（可选）内置知网本地检索配件（需 Node.js 22+ 与本机 Chrome）
node cnki.cjs doctor
node cnki.cjs search --topic "你的开题研究方向" --out "work/search"
node scripts/cnki-handoff.cjs --catalog "work/search/catalog.json" --out "work/handoff"
```

> 导出的 `work/handoff/records.ris` 可直接输入 `S03` 题录转换器；完整检索与证据交接规则见 [shared/cnki-workflow.md](shared/cnki-workflow.md)。

---

## 仓库结构

```text
thesis-proposal-research-skill/
├── README.md
├── cnki.cjs
├── skills/
│   ├── thesis-spec-deconstructor/               # S01
│   ├── archaeological-slip-extractor/           # S02
│   ├── bibliographic-retrieval-converter/       # S03
│   ├── bibliometric-graph-auditor/              # S04
│   ├── historiographical-genealogy-mapper/      # S05
│   ├── literature-review-argument-synthesizer/  # S06
│   ├── evidence-graph-content-organizer/        # S07
│   ├── academic-citation-verifier/              # S08
│   ├── ooxml-track-annotator/                   # S09
│   ├── cross-screen-narrative-designer/         # S10
│   ├── academic-deck-html-builder/              # S11
│   └── research-project-pipeline-router/        # S12 (总控入口)
├── scripts/
│   ├── cnki.cjs
│   └── cnki-handoff.cjs
├── shared/
│   └── cnki-workflow.md
└── .agents/skills/cnki-download-local/
```

---

## 核心学术与工程原则

- **目标导向动态路由**：拒绝机械绑定全部 12 步，按实际研究需求（如仅改单句、不做计量、不做 HTML、断点续做）裁剪最短路径。
- **四分法客观证据治理**：严格区分物理实盘文件（SHA-256 校验）、历史记录、本轮实测与未验收状态；缺页码或残损史料如实标注 `[待核原文]`，严禁编造。
- **受保护章节防篡改**：对导师已签字章节执行底层 OOXML 字节级比对保护，禁止语义重述或无授权改动。
- **如实标注模块状态**：在建或待验收模块（S07 / S08 / S11）均在状态表中如实标明，不夸大工程边界。

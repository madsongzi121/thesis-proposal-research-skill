# 毕设开题研究skill / Thesis Proposal Research Skill (`thesis-proposal-research-skill`)

面向毕业设计、学位论文开题与人文/数字人文研究的全流程 12 模块技能套件，内置 DAG 阶段路由、证据四分法审计、引文核验、OOXML 保护性批注与共享知网检索配件。

## 核心模块（12 阶段）

主入口与完整说明见 [SKILL.md](skills/research-project-pipeline-router/SKILL.md)：

- **S01** `thesis-spec-deconstructor`：论文模板逆向与规范解构
- **S02** `archaeological-slip-extractor`：出土文献整理本核定采录
- **S03** `bibliographic-retrieval-converter`：文献检索格式转换与清洗（支持 RIS/WoS/CNKI）
- **S04** `bibliometric-graph-auditor`：CiteSpace 计量图谱与防伪审计
- **S05** `historiographical-genealogy-mapper`：学术史谱系长轴构建
- **S06** `literature-review-argument-synthesizer`：综述学术史综合与开题论证
- **S07** `evidence-graph-content-organizer`：遗产证据图谱组织（待验收）
- **S08** `academic-citation-verifier`：GB/T 7714 句级引文核验（待验收）
- **S09** `ooxml-track-annotator`：OOXML 保护性修订与原生批注
- **S10** `cross-screen-narrative-designer`：跨屏情境叙事与交互设计
- **S11** `academic-deck-html-builder`：学术汇报离线 HTML 演示系统（待验收）
- **S12** `research-project-pipeline-router`：全流程阶段路由与交接治理总控

## 快速开始（macOS / Windows 通用）

```bash
# macOS / Linux 用 python3，Windows 用 python
python3 skills/research-project-pipeline-router/scripts/pipeline_router.py --help

# 检查内置知网检索配件（需 Node.js 22+ 与 Chrome）
node cnki.cjs doctor
```

详细知网检索与交接规范见 [shared/cnki-workflow.md](shared/cnki-workflow.md)。

# 出土文献与数字人文研究全流程可移植快速开始 (Portable Quickstart)

## 一、 背景与设计目标

### 1.1 为什么需要本可移植快速开始
在学术工程交付与分发过程中，分发包 `dist/academic_skills_bundle_20261024.zip` 仅包含 `skills/` 目录与根清单 `manifest.json`，出于体积控制、著作权保护与私有数据脱敏原则，工程根目录下的开发回归测试用例（`tests/`）不予打包。

如果用户手册或脚本直接引用宿主开发机的 `tests/` 路径（如 `tests/template-deconstruction/fixtures/...`），在其他机器或新环境中解压技能包后，用户将因缺失夹具而无法照做跑通。

本快速开始套件位于 `skills/research-project-pipeline-router/examples/quickstart/`，随技能包一同打包分发，旨在提供**零外部夹具依赖、自包含、可移植且严格符合学术真实性规范的端到端纵切实操案例**。

### 1.2 核心学术与工程规约
1. **明确合成与可公开教学数据**：所有输入数据均由轻量生成器动态构建，严格排除真实论文全文、文物高清照片、商用版权字体与开发者个人私有路径。
2. **一手原始史料与研究者标注严格隔离**：出土简牍数据中，原始出土层位、残断尺寸、未校订释文等一手客观数据与考释标签、审核状态物理隔离。
3. **真实性与防伪底线（空字段坚决不补造）**：
   - 简牍无图版时，如实留空并标记 `IMAGE_MISSING_IN_PLATES`，严禁脑补伪造图片编号；
   - 题录无参考文献时，如实公开披露，严禁编造虚假引用与假 DOI；
   - 异本预发文献严格执行 PRISMA 查重合并与留痕。
4. **当前 Python 解释器与自定位路径**：使用 `sys.executable` 驱动各 CLI，路径基于脚本自身相对定位（`Path(__file__).resolve()`），支持任意路径解压执行。
5. **同级多技能协同依赖前置检查**：若在单技能独立安装环境下运行，自动输出明确前置依赖检测与安装指引，绝不暗中依赖宿主工作区 `tests/`。

---

## 二、 套件文件清单

| 文件名 | 类型 | 职责说明 |
|:---|:---|:---|
| `generate_synthetic_data.py` | Python 脚本 | 教学用脱敏合成数据生成器（生成 DOCX 模板、简牍 JSONL、RefWorks 题录与批注配置） |
| `run_quickstart.py` | Python 脚本 | 自动化纵切执行器（串联 S01 -> S02 -> S03 -> S09 -> S11 -> S12 六阶段并输出实测证据） |
| `README.md` | 文档 | 本快速开始操作指引与规约说明 |

---

## 三、 快速上手与一键运行

### 3.1 前置条件与依赖层级说明
- **Python 版本**：Python >=3.9（严格对齐项目 `pyproject.toml` 中的 `requires-python = ">=3.9"` 规范；实机已在 Python 3.9.6 上完成验证；未安装/未实测的版本如 3.8 不声明支持）。
- **目录完整性**：已完整解压包含全部 12 大技能的 `skills/` 目录（来自 `academic_skills_bundle_20261024.zip`）。
- **必需依赖（运行端到端 6 阶段完整纵切必装）**：
  ```bash
  pip install python-docx lxml
  ```
  - `python-docx`：阶段 1 (S01: `thesis-spec-deconstructor`) 逆向提取器核心依赖，缺少时报错 `DEPENDENCY_MISSING: python-docx library is required` 并以退出码 1 失败；
  - `lxml`：阶段 4 (S09: `ooxml-track-annotator`) 原生 Word 保护性修订检查底层依赖，缺少时抛出 `ModuleNotFoundError: No module named 'lxml'` 并以退出码 1 失败。
  > [!IMPORTANT]
  > **边界与依赖真实性澄清**：虽然教学数据生成器（`generate_synthetic_data.py`）内置标准库 `zipfile` 降级构造方案（生成器单脚本可在未安装 `python-docx` 时生成合成 DOCX），但**数据生成器可降级绝不等于端到端六阶段纵切整体无需依赖**！实测在无依赖虚拟环境（`--without-pip`）中直接执行 `run_quickstart.py`，S01 与 S09 均真实报错退出，流水线总体状态判定为 `FAILED`（退出码 1）。若需跑通端到端全流程，必须预先安装 `python-docx` 与 `lxml`。
- **免额外依赖子集（仅需 Python 标准库）**：
  若在严格无第三方依赖的纯净环境中，仅支持单脚本独立运行以下免外部依赖模块：
  - 数据生成器（`generate_synthetic_data.py`，自动降级模式）
  - 阶段 2 (S02: `catalog_cleaner.py` 简牍采录台账清洗)
  - 阶段 3 (S03: `convert_and_clean_records.py` 题录格式转换与 PRISMA 查重)
  - 阶段 4 静态验收部分 (S11: `verify_html_delivery.py` 离线 HTML 纯静态扫描)
  - 阶段 5 (S12: `pipeline_router.py` 课题治理清单初始化)
- **可选依赖**：
  - `playwright`：仅用于 S11 动态无头浏览器控制台事件与真机交互截图；未安装时静态离线审查正常通过，控制台验收显式标记为 `SKIPPED` / `UNVERIFIED`，不阻断快速开始流水线。

### 3.2 一键端到端运行
进入技能所在目录，直接执行纵切脚本：
```bash
python3 skills/research-project-pipeline-router/examples/quickstart/run_quickstart.py --clean
```

执行后将自动完成：
1. 依赖与同级技能集合完整性检测；
2. 动态生成脱敏合成夹具；
3. 顺序调度各技能原生 CLI 并执行学术质检断言；
4. 输出执行结果摘要与证据账本至 `quickstart_output/quickstart_execution_summary.json`。

---

## 四、 纵切阶段逐步执行与 CLI 剖析

研究者亦可根据研究步骤，在终端逐阶段分步执行：

### 准备阶段：生成教学合成数据
```bash
python3 skills/research-project-pipeline-router/examples/quickstart/generate_synthetic_data.py \
  --output-dir my_demo/fixtures
```

### 阶段 1 (S01: 规范逆向与结构解构)
调用 `thesis-spec-deconstructor` 逆向提取学术模板规范：
```bash
python3 skills/thesis-spec-deconstructor/scripts/docx_structure_extractor.py \
  --input-docx my_demo/fixtures/synthetic_template.docx \
  --output-json my_demo/stage_outputs/spec_schema.json \
  --output-spec-md my_demo/stage_outputs/spec_framework.md \
  --document-type proposal
```
- **质检点**：提取页面四周边距（上/下/左/右）、识别大纲章节，并按契约提取元数据规范（规范占位符为 `{{STUDENT_NAME}}` / `{{SUPERVISOR_NAME}}`）；如实记录启发式规则脱敏与人工复核边界，合成样例预置占位符不冒充真实脱敏实证。

### 阶段 2 (S02: 出土文献整理本核定采录清洗)
调用 `archaeological-slip-extractor` 校验采录台账：
```bash
python3 skills/archaeological-slip-extractor/scripts/catalog_cleaner.py \
  --input my_demo/fixtures/synthetic_slips.jsonl \
  --output-clean my_demo/stage_outputs/clean_slips.jsonl \
  --output-excluded my_demo/stage_outputs/excluded_slips.jsonl \
  --report-json my_demo/stage_outputs/slip_audit_report.json \
  --is-synthetic
```
- **质检点**：剔除非简牍杂项木块（隔离至 `excluded_slips.jsonl`），保留 3 枚有效简；对缺失图版简号如实标记 `IMAGE_MISSING_IN_PLATES`，空字段绝不脑补；对机器初录未校定正文拦截引用。

### 阶段 3 (S03: 多源文献检索转换与清洗去重)
调用 `bibliographic-retrieval-converter` 处理跨库题录：
```bash
python3 skills/bibliographic-retrieval-converter/scripts/convert_and_clean_records.py \
  --input my_demo/fixtures/synthetic_records.txt \
  --output my_demo/stage_outputs/converted_records.txt \
  --input-format refworks \
  --to-format wos \
  --search-date "2026-10-24" \
  --search-query "TS=([合成教学样例])" \
  --database-name "DEMO_DATABASE" \
  --dedup-strategy title_author \
  --report-json my_demo/stage_outputs/prisma_flow_log.json
```
- **质检点**：RefWorks 转 WoS 纯文本；PRISMA 流转识别并合并网络首发同名预发本；如实披露未含引文文献，绝不伪造虚假参考文献。

### 阶段 4 (S09: OOXML 保护性逐句修订与原生批注)
调用 `ooxml-track-annotator` 对正文进行定向单句修订并注入审阅批注：
```bash
python3 skills/ooxml-track-annotator/scripts/docx_track_annotator.py annotate \
  --docx my_demo/fixtures/synthetic_template.docx \
  --output my_demo/stage_outputs/annotated_manuscript.docx \
  --config my_demo/fixtures/revisions_config.json \
  --audit-out my_demo/stage_outputs/revisions_audit.json \
  --no-render
```
- **质检点**：锁定导师已确认的第二章受保护范围，在第一章草稿段落注入原生审阅批注并修改，校验 `protected_unchanged: true`。

### 阶段 5 (S11: 离线学术汇报 HTML 演示静态验收)
调用 `academic-deck-html-builder` 审查演示系统资源合规：
```bash
python3 skills/academic-deck-html-builder/scripts/verify_html_delivery.py \
  --deck-dir skills/academic-deck-html-builder/templates/minimal_deck \
  --require-offline \
  --json-out my_demo/stage_outputs/html_audit_report.json
```
- **质检点**：纯静态扫描资源树，要求零外部 CDN、零缺失本地资产，验证离线合规性；注意纯静态扫描（`browser_verified: false`）不等同于真实浏览器控制台 0 异常验收，动态控制台验收须在有头/无头浏览器环境中执行。

### 阶段 6 (S12: 流程调度治理凭单与按需路由决策)
调用 `research-project-pipeline-router` 生成课题治理清单并校验阶段契约：
```bash
python3 skills/research-project-pipeline-router/scripts/pipeline_router.py init-manifest \
  --output my_demo/stage_outputs/s12_pipeline_manifest.json \
  --project-id "demo_quickstart_project" \
  --project-name "可移植教学快速开始纵切演示课题" \
  --profile "rapid_thesis_revision"
```
- **质检点**：生成标准课题治理清单 `manifest.json`，校验课题 Profile 与准入准出契约，保障全流程审计留痕。

---

## 五、 其他 6 个阶段按需路由指南

本纵切示例串联 6 个阶段（S01, S02, S03, S09, S11, S12）实现端到端闭环验证。其余 6 个阶段根据自然语言研究诉求由 S12 路由按需调用。

> [!NOTE] **脚本能力与 LLM 协同边界说明**：  
> 各技能中的辅助脚本核心职责为数据格式转换、参数校验与规范门禁（例如 S04 脚本校验 CiteSpace 计量图谱参数与防伪审计，而非脚本自动画图）。技能中的核心学术研究工作（如文献综述撰写、理论谱系推演、知识图谱构建与展陈叙事设计等）均由宿主 AI 根据各技能 `SKILL.md` 的规范指导交互开展，并不保证底层脚本独立自动生成全篇综述、完整理论或可视化图谱。

| 阶段标识 | 模块名称 | 适用场景与意图匹配 | 原生 CLI 示例 |
|:---|:---|:---|:---|
| **S04** | `bibliometric-graph-auditor` | 校验 CiteSpace 关键词/共被引图谱参数并核查伪造突发性与造中心度 | `python3 skills/bibliometric-graph-auditor/scripts/validate_citespace_metrics.py ...` |
| **S05** | `historiographical-genealogy-mapper` | 辅助学术史论争命题审查与单文件离线 HTML 时间轴参数校验（理论谱系由 AI 交互提炼） | `python3 skills/historiographical-genealogy-mapper/scripts/check_historiography_assertions.py ...` |
| **S06** | `literature-review-argument-synthesizer` | 论证矩阵结构校验与开题文献衔接辅助（综述正文由 AI 根据论证契约撰写） | `python3 skills/literature-review-argument-synthesizer/scripts/synthesize_review_arguments.py ...` |
| **S07** | `evidence-graph-content-organizer` | 简牍与多源出土文物实体关系抽取与本体知识图谱 Schema 规范校验 | `python3 skills/evidence-graph-content-organizer/scripts/validate_kg_schema.py ...` |
| **S08** | `academic-citation-verifier` | GB/T 7714 顺序编码制强校验与 DOI/URL 连通性网络探测 | `python3 skills/academic-citation-verifier/scripts/clean_gbt7714_references.py ...` |
| **S10** | `cross-screen-narrative-designer` | 校验数字展陈双端交互契约规范与状态机定义（展陈叙事方案由 AI 指导设计） | `python3 skills/cross-screen-narrative-designer/scripts/evaluate_interaction_specs.py ...` |

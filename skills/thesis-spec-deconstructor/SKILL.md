---
name: thesis-spec-deconstructor
description: 逆向解构开题报告、文献综述与学位论文 Word 模板的版面几何、段落样式、层级骨架与表格结构，脱敏生成结构规范契约与写作框架。
metadata:
  short-description: 学术模板逆向与排版规范解构技能
---

# 学术模板逆向与排版规范解构技能 (thesis-spec-deconstructor)

从高校或机构给定的参考论文、开题报告、文献综述 DOCX 文件中，逆向解析真实版面几何参数、样式继承链、大纲层级与表单结构，生成可供其他 AI 直接复刻排版并填充内容的标准化规范契约（JSON/Markdown）。

## 一、 真实研究流程复刻与能力边界简表

| 维度 | 内容说明 |
| :--- | :--- |
| **LLM 应实际开展的步骤** | 理解目标论文/开题模板的宏观逻辑与分章意图；识别特定院校专有结构（如承诺书、盲审隐匿页）；基于解构出的大纲骨架指导下游研究内容与创新点的高质量撰写与语义分流。 |
| **脚本实际能力** | 逆向解构 DOCX 版面几何（页边距/页面尺寸/分节）；递归穿透样式表与 docDefaults 继承链；穿透表格（`w:tc`）提取表单大纲容器；执行基础 PII 占位符替换（`{{STUDENT_NAME}}` 等）；输出标准化规范契约（JSON/Markdown）。 |
| **需要外部数据库/人工证据** | 人类研究者复核非结构化正文中潜在残留个人隐私（`requires_human_review`）；核对目标院校当年正式印发的红头学位论文与开题规范红头文件。 |
| **尚未验证效果** | 未经 LibreOffice/pdftoppm 等真实办公工具链光栅化渲染比对前，屏幕视觉像素级还原度与中西文字体替换差异尚未实测验证；正则命中不等于视觉排版真实通过。 |

## 二、 核心原则与批判性边界

1. **启发式脱敏与人工复核边界（不把样例当事实）**：
   参考文档中的作者个人信息（姓名/学号/导师/院系）、课题名称仅为排版占位符，**严禁将其复制为后续研究的既成事实**。提取器基于启发式规则识别特定元数据标签并替换为占位符（如 `{{STUDENT_NAME}}`, `{{THESIS_TITLE}}`）；元数据 `pii_sanitized` 表示启用规则处理而非已证明全文去标识。
   > [!IMPORTANT]
   > 规则正则无法保证对任意非结构化叙述文本通用 100% 脱敏，**系统明确标注人工复核要求（`requires_human_review=True`）**；公开学术文献作者与出版年份属于公开科学记录，不等同于用户个人隐私（PII），严禁篡改；严禁将普通正文与文献题录中的日期盲目替换为占位符。
2. **穿透样式继承，杜绝空值陷阱与继承环**：
   高校论文模板常通篇使用 `Normal` 样式配合直接格式（`w:rPr`），或完全依赖样式表与 `w:docDefaults` 隐式继承。**禁止把 `python-docx` 返回的 `None` 判定为“无格式”**，必须逐级向上递归解析继承链，标明 `direct` 与 `inherited` 来源；同时具备循环继承（Inheritance Cycle）防护熔断。
3. **识别表单容器章节与嵌套结构**：
   开题报告常采用大型表格（`w:tc`）封装核心章节（立题依据、研究目标、进度规划）。提取器必须穿透表格单元格提取大纲，不可仅依赖根级段落；支持单元格内嵌套子表、表底附注与跨列合并表头的稳健识别。
4. **格式提取与视觉 QA 严格区分**：
   OpenXML AST 几何尺寸提取不等同于屏幕渲染保真度。**禁止凭正则命中几个词就声称文档版式精确复刻**。未经渲染引擎光栅化比对，严禁宣称“视觉排版 100% 完全复刻”。必须附带独立的离线视觉渲染校验指引。

---

## 快速上手与依赖声明

本技能内置只读、参数化结构提取器：`scripts/docx_structure_extractor.py`。该脚本不含任何硬编码个人路径，支持环境变量（`SOFFICE_PATH`, `PDFTOPPM_PATH`）与系统 PATH 自动探测。

### 运行环境与依赖要求
- **核心脚本运行依赖**：`python-docx >= 0.8.11`, `lxml >= 4.6.0`。
- **解释器环境说明**：不同操作系统与开发环境的 Python 解释器（如 macOS CLT `/Library/Developer/CommandLineTools/usr/bin/python3` 与隔离的捆绑/系统 Python）存在 `sys.path` 与 `site-packages` 隔离差异。若使用未安装三方库的纯净 Python 会触发 `ModuleNotFoundError`，调用前须确认所需包已安装在目标解释器环境中。
- **测试框架**：支持 `pytest`；若当前 Python 解释器未安装 pytest，测试脚本内置 standalone runner，仍可直接以 `python3 test_thesis_spec_deconstructor.py` 执行全量验证。

### 提取命令示例

```bash
# 自动探测依赖并解构 DOCX，同时输出参数 JSON 与规范 Markdown 契约
python3 scripts/docx_structure_extractor.py \
  --input-docx "path/to/reference_template.docx" \
  --output-json "path/to/output_spec.json" \
  --output-spec-md "path/to/output_spec.md" \
  --document-type "proposal"
```

### 参数说明
- `--input-docx`, `-i`：待逆向解构的源 DOCX 路径（只读访问，原文件零修改）。
- `--output-json`, `-o`：结构化排版参数 JSON 交付路径。
- `--output-spec-md`, `-m`：人类与大模型易读的规范契约与通用写作框架 Markdown 路径。
- `--document-type`, `-t`：目标文档类型，可选 `auto`, `proposal` (开题报告), `review` (文献综述), `thesis` (正文)。
- `--no-strip-pii`：关闭脱敏（默认开启脱敏审计保护）。

---

## 标准执行工作流

```mermaid
flowchart TD
    A["输入参考 DOCX"] --> B["环境与依赖探测 (docx / lxml)"]
    B --> C["解析版面几何 (尺寸/页边距/分节)"]
    B --> D["穿透解析样式继承链 (Run -> pPr -> Style -> docDefaults)"]
    B --> E["扫描表格结构与表单容器"]
    B --> F["识别图表题注与引文体例"]
    C & D & E & F --> G["自动化脱敏与占位符化 (PII Sanitization)"]
    G --> H["负面与非法模板合规性审查"]
    H --> I["输出规范参数 JSON 与写作骨架 Markdown"]
    I --> J["视觉 QA 渲染校验通道 (soffice / pdftoppm)"]
```

### 步骤 1：探测与只读解析
运行 `docx_structure_extractor.py` 探测环境依赖并安全载入文档。脚本以只读模式打开，严格保持输入文件时间戳与字节哈希不变。

### 步骤 2：提取核心排版契约
- **版面几何**：纸张尺寸（宽/高，点数与厘米）、上下左右边距、装订线预留、纸张方向。
- **段落与字体**：首行缩进（字符/磅值）、行距倍数、段前段后磅值、中西文字体、字号（穿透继承值）。
- **表格几何**：表格行列数、预估列宽、边框类型，区分普通数据表与表单大纲容器。
- **题注与引文**：图题、表题格式；正文数字上标引文（`[1]`）与文末参考文献条目规范（GB/T 7714）。

### 步骤 3：启发式脱敏与写作骨架生成
提取器基于启发式规则识别特定元数据标签（作者、学号、导师、专业及课题等）并替换为 `{{...}}` 占位符。元数据字段 `pii_sanitized=true` 仅表示已启用基于特定模式的规则处理，而非已证明全文去标识（`universal_100_percent_guaranteed=false`）；输出的结构化占位骨架必须由下游 AI 结合新研究课题重新组织与重构，并经人工隐私与合规检查（`requires_human_review=true`），绝不可当作无需人工核查的既成事实直接填词。

### 步骤 4：视觉 QA 离线渲染验证
当需要验证新生成的 Word 是否与参考模板视觉对齐时，执行离线渲染校验：
```bash
# 将 DOCX 转为 PDF 并切片为 150 DPI PNG
soffice --headless --convert-to pdf generated_thesis.docx --outdir ./render_qa/
pdftoppm -png -r 150 ./render_qa/generated_thesis.pdf ./render_qa/page
```
重点审查：中西文字体替换差异、表格跨页断行、页边距与印章留白。

---

## 渐进式参考文档（按需查阅）

- [结构规范与参数契约定义 (spec_schema.md)](references/spec_schema.md)：规范 JSON 模式与 Markdown 字段详细技术定义。
- [OpenXML 样式继承与穿透解析指南 (style_inheritance_guide.md)](references/style_inheritance_guide.md)：深入剖析 Word 继承链机制与 None 陷阱原理。
- [小型虚构迁移案例 (fictional_migration_case.md)](references/fictional_migration_case.md)：演示如何将解构后的版式规范无缝迁移至全新合成课题，且不抄录参考范本的任何个人隐私与专有观点。

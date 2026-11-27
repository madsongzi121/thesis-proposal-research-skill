---
name: ooxml-track-annotator
description: OOXML原生Word保护性修订与批注技能。在受控保护非修改章节的前提下，解构底层OpenXML并精准执行跨Run句级文本替换与原生Word批注(comments.xml)注入，保全媒体资源字节与排版树，辅以无头视觉渲染验收。
metadata:
  short-description: OOXML原生Word保护性修订与批注技能
---

# OOXML 原生 Word 保护性逐句修订与批注技能 (ooxml-track-annotator)

本技能提供针对大体量（数十 MB）、高脆弱性学术论文与工程报告的底层 OpenXML 手术式逐句修订与原生 Word 批注（`comments.xml`）注入能力。通过严格的章节物理隔离与字节哈希核验机制，在受控保护非修改章节零篡改的前提下，精准执行句子级文本替换、上标引用保真、超链接注入与批注台账生成（严格对齐 PC-08 规约）。

---

## 一、 真实研究流程复刻与能力边界简表

| 维度 | 内容说明 |
| :--- | :--- |
| **LLM 应实际开展的步骤** | 依据导师审阅意见或同行评议，起草具有充分学理依据的逐句修订建议；撰写详尽的批注修改理由与上下文衔接说明；评估复杂段落的语义修改边界。 |
| **脚本实际能力** | 打开解包 DOCX 容器；识别受保护段落及 Body 顶级表格边界；固化未修改章节 XML 字节快照与 SHA-256 哈希比对防篡改；执行跨 Run 字符级句级精准替换；向 `comments.xml` 注入合规原生批注与正文三元闭合锚点；识别动态域（PAGE/REF/TOC）高危复杂结构并安全报错分流；保全多媒体二进制字节与 ZIP 格式合规性。 |
| **需要外部数据库/人工证据** | 导师或审稿人出具的正式修改批示原文；原始受控论文排版底稿。 |
| **尚未验证效果** | 底层 XML 结构合规与 ZIP 物理无坏道不等于真实排版视觉无溢出；未经无头排版工具链（LibreOffice/pdftoppm）真实渲染比对前，视觉版面零溢出尚未验证。 |

---

## 二、 核心原则与批判性边界

1. **能力与命名诚实性声明（Honest Capabilities & Naming）**：
   * **原生批注 vs 底层跟踪修订**：本技能的核心能力是**向 DOCX 容器注入原生 Word 批注（`comments.xml`）并在正文段落挂接合规批注锚点**，正文文本直接实施精准替换；**本技能不生成 `<w:ins>` / `<w:del>` 这一套 Word 内部 Track Changes 标签**。修改理由、原文与新文全部正规留存于独立批注流与修改台账中。
   * **引擎双重能力**：核心脚本 `scripts/inspect_docx_protection.py`（提供别名 `scripts/docx_track_annotator.py`）**兼具只读检查与原生批注修改双重能力**。绝非“只检查不修改”，亦非“无保护裸改”。
2. **受保护章节语义隔离与物理保真（恪守 PC-08 准则）**：
   * **严禁语义读取与生成改写**：受保护章节的安全红线是**禁止对其进行语义层面的文本解析、理解、内容生成或改写**，严禁擅自对受保护文本进行内容维度的 diff 运算或生成性干预。
   * **工程可执行的容器常识**：DOCX 本质是 ZIP 压缩容器，要处理其他章节通常需要打开 ZIP 并解包；工程上**完全允许按显式边界（如段落索引范围或大纲边界标签）进行定位以实施修改绕行，并对受保护章节（包括段落与表格）进行原始 XML 字节/哈希一致性检查**，核验零篡改。
   * **全章节结构哈希防护**：受保护章节不仅保护段落，亦同步对章节范围内的所有顶级 Body 结构（包括数据表格 `w:tbl`）固化 XML 字节快照。修改前置或后置段落时，受保护区域 100% 零漂移、零误动。
3. **高危复杂结构保护与人工分流（Complex Structure Protection & Manual Triage）**：
   * **严禁静默损坏**：Word 文档包含大量动态计算域（`w:fldSimple`、`w:fldChar`、`w:instrText` 如 PAGE/REF/TOC）、已有审阅批注锚点、书签（`w:bookmarkStart/End`）与超链接（`w:hyperlink`）。
   * **无法保全时明确报错分流**：当待修改文本跨越或重叠这些高危复杂结构、且纯文本替换无法保全底层 XML 关系完整性时，系统立即抛出 `ComplexStructureProtectionError` 阻断执行并输出明确的段落与位次信息，引导进行人工分流审阅，绝不静默抹除字段代码或留下孤儿锚点。
4. **重复句精确定向与歧义拒绝（Duplicate Sentence Disambiguation）**：
   * **同段重复句**：当待替换原句在同段落中出现多次时，必须显式传入 `occurrence`（1-based 序号，如 `occurrence=2`）进行唯一定位；若未指定则严格抛出 `ValueError` 拒绝歧义匹配。
   * **追加锚点重复句**：`append_sentence` 对重复锚点同样执行歧义检查，拒绝盲目匹配首个锚点。
   * **跨段同名句**：通过显式 `paragraph_idx` 绝对定位，修改当前段落绝不波及文档其他段落的同名句子。
5. **原生 Word 批注装配，严禁正文污染**：
   * 批注必须严格在 `word/comments.xml` 写入批注正文，在 `word/_rels/document.xml.rels` 中声明 `comments` 关系类型，在 `[Content_Types].xml` 注册 `application/vnd.openxmlformats-officedocument.wordprocessingml.comments+xml`。
   * 正文段落仅允许注入成对闭合的 `w:commentRangeStart`、`w:commentRangeEnd` 与挂接 `CommentReference` 样式的 `w:commentReference`。**严禁直接把批注修改原因或原文字符串写入正文冒充批注**。
6. **已有批注保全与 ID 防碰撞**：
   * 自动探测现有文档（含 `comments.xml` 与正文锚点）中全部既有 `w:id`，以全局最大值自增编号（$\max(\text{existing\_ids}) + 1$），新旧批注并存且各自唯一。
   * 在保存核验时，对文档内**所有批注（既有历史批注与新注入批注）执行三元锚点完备性断言**。
7. **多媒体静态资源字节一致性保全**：
   * `word/media/` 中的所有图片与拓片重打包时均以原始字节写出，另存后逐一校验 SHA-256 哈希，确保 100% 零损毁。
8. **拒绝 ZIP CRC 伪排版验收，支持容差视觉验收**：
   * `zipfile.testzip()` 仅验证压缩包物理无坏道，绝不等于排版无溢出。**合成文件底层结构通过，绝不等于真实论文视觉排版通过**。
   * 本技能支持无头办公工具链探测（LibreOffice `soffice` 与 Poppler `pdftoppm`）。若工具链完备则输出页面 PNG；若未安装则在核验报告中客观声明 `visual_verification: "VISUAL_VERIFICATION_SKIPPED_TOOL_UNAVAILABLE"`，严禁声称未渲染文件已视觉通过。
9. **另存为原则（Save As）**：
   * 强制要求输出路径与输入路径严格分离，原文件必须保持 SHA-256 绝对一致，杜绝原地静默覆盖。

---

## 契约定义

### 输入契约
1. `docx_path`: 目标 DOCX 文件绝对路径。
2. `protection_definition`:
   * 段落索引区间：如 `(63, 421)`（左闭右开）；
   * 或大纲标题文本边界：如 `heading_start="2 国内外研究现状"`, `heading_end="3 研究目的与意义"`。
3. `revisions`: 句级修改指令列表（JSON 格式）：
   * `paragraph`: 目标段落绝对索引（整数）；
   * `kind`: 修改类型（`修改` / `新增`）；
   * `old`: 待替换原文字符串（仅当 kind 为修改时必须）；
   * `anchor`: 新增句挂接的原句锚点（仅当 kind 为新增时可选）；
   * `occurrence`: 当目标文字或锚点在同段落中多次出现时的 1-based 序号（整数，可选）；
   * `new`: 替换后或新增的文字字符串；
   * `reason`: 详尽的修改依据与学术考量（将记录于 Word 原生批注正文及台账）；
   * `author`: 批注作者名称（默认为 `Codex`）。

### 输出契约
1. **带原生批注的新 DOCX 文件**：排版属性保留、上标引用已转换、媒体资源无损。
2. **逐句修订台账 JSON** (`changes_ledger.json`)：记录每条修改的 ID、段落、原句、新句与理由。
3. **安全与质量核验报告 JSON** (`audit_report.json`)：记录源文件哈希、新文件哈希、媒体哈希对照、受保护章节一致性确认、ZIP 完整性及视觉渲染状态。
4. **视觉渲染对比图**（可选）：当环境具备 LibreOffice/Poppler 时生成的 `page-*.png`。

---

## 核心脚本与 CLI 调用

本技能的核心驱动引擎位于 `scripts/inspect_docx_protection.py`（别名入口 `scripts/docx_track_annotator.py`）。

### 1. 只读检查与保护边界定位
```bash
python3 scripts/inspect_docx_protection.py inspect \
    --docx /path/to/source.docx \
    --protected-range 63:421
```
输出文档基础元数据、媒体哈希清单及各段落保护状态（受保护段落仅展示字符长度与 XML 哈希，杜绝语义解析）。

### 2. 执行受控修订与原生批注注入
```bash
python3 scripts/inspect_docx_protection.py annotate \
    --docx /path/to/source.docx \
    --output /path/to/target_annotated.docx \
    --config /path/to/revisions_config.json \
    --audit-out /path/to/audit_report.json \
    --ledger-out /path/to/changes_ledger.json
```

---

## Python API 调用示例

```python
from pathlib import Path
from inspect_docx_protection import (
    DocxTrackAnnotator,
    ProtectedSectionMutationError,
    ComplexStructureProtectionError
)

# 1. 载入文档
annotator = DocxTrackAnnotator("source.docx")

# 2. 设置受保护章节 (支持大纲标题定位或段落区间，自动锁定包含表格在内的全部Body结构)
annotator.set_protected_by_headings("2 国内外研究现状", "3 研究目的与意义")

# 3. 执行跨 Run 句级文本替换与原生批注
annotator.replace_sentence(
    paragraph_idx=62,
    old_text="本课题以手机兼具控制器与情境工具身份的跨屏游戏为设计方向。",
    new_text="本课题所讨论的跨屏交互，是由大屏呈现游戏情境、手机承接操作与反馈，两端共同组织同一游戏过程的交互方式。",
    reason="明确界定跨屏交互的设备分工，避免首次出现即陷入工具身份细节。",
    author="Codex"
)

# 4. 同段重复句定向消歧替换
annotator.replace_sentence(
    paragraph_idx=62,
    old_text="跨屏交互模型具有即时同步特征。",
    new_text="跨屏交互模型具备毫秒级状态分发能力。",
    reason="提升表述技术严谨性。",
    occurrence=2 # 精确锁定第2处出现的位置
)

# 5. 追加新句子
annotator.append_sentence(
    paragraph_idx=62,
    anchor_text="两端共同组织同一游戏过程的交互方式。",
    new_text="在此基础上，探索文化表达的交互路径[79]。",
    reason="补入理论支撑与引用。",
    author="Codex"
)

# 6. 高危复杂结构防损坏分流拦截
try:
    annotator.replace_sentence(
        paragraph_idx=70, # 假设段落内含 PAGE 域代码或书签交错
        old_text="第 12 页记载考释内容",
        new_text="第 15 页记载考释内容",
        reason="修改页码引用"
    )
except ComplexStructureProtectionError as e:
    print(f"安全阻断：触及高危复杂结构，已安全引导至人工分流: {e}")

# 7. 触发硬保护阻断测试 (若误修改第 2 章受保护内容)
try:
    annotator.replace_sentence(
        paragraph_idx=100, # 位于第 2 章受保护区间内
        old_text="前人考据表明...",
        new_text="最新观点认为...",
        reason="非法改写"
    )
except ProtectedSectionMutationError as e:
    print(f"安全阻断成功: {e}")

# 8. 安全另存并核验
audit = annotator.save(
    output_path="output_annotated.docx",
    render_visual=True
)
print("核验结果:", audit["zip_integrity"], audit["media_unchanged"], audit["visual_verification"])
```

---

## 参考文献与技术原理解析

*   [OpenXML 命名空间、书签与语义隔离原理解析](references/openxml_isolation_principles.md)
*   PC-08 规约：大体量文档免责章节物理保护与排版保全测试

# OpenXML 样式继承机制与穿透解析指南 (style_inheritance_guide.md)

在逆向解构高校或科研机构的 Word (DOCX) 模板时，最容易出现的严重缺陷就是**将 `python-docx` 返回的 `None` 误判为“无字号”或“无样式”**。本文档详细剖析底层 OpenXML 的继承原理与穿透策略。

---

## 一、为什么 `python-docx` 会返回 `None`？

在 Microsoft Word 的 OpenXML（`word/document.xml` 与 `word/styles.xml`）架构中，样式继承采用**层级级联覆盖模型（Cascading Inheritance）**。

当一个段落内的文字运行块（`w:r`）没有被作者进行“局部手工修改”时，OpenXML 的底层 XML 片段只包含纯文本：

```xml
<!-- document.xml 中的一个无直接格式的 run -->
<w:r>
  <w:t>现代软件逆向工程面临高度异构的文档格式与排版隐式约束。</w:t>
</w:r>
```

此时，运行块节点下完全没有 `<w:rPr>` 子节点。如果直接使用 `python-docx` 的高级 API 查询：
```python
font_size = run.font.size  # 返回 None!
font_name = run.font.name  # 返回 None!
```
如果开发者草率地认为 `None` 就代表“没有字号”、“没有字体”，就会在生成新文档时退化为 Word 软件的随机构建参数，导致排版严重变形。

---

## 二、完整的 OpenXML 样式解析继承链（Resolution Cascade）

为了获取真实的排版参数，`thesis-spec-deconstructor` 实现了全链路穿透解析器 `DocxStyleResolver`，其解析优先级从高到低如下：

```mermaid
flowchart TD
    R1["1. Run 直接格式 (w:r/w:rPr)<br/>优先级最高（direct）"] -->|若为空| R2["2. 段落级默认格式 (w:p/w:pPr/w:rPr)<br/>优先级次之（paragraph_default）"]
    R2 -->|若为空| R3["3. 段落指定样式 (w:style)<br/>（如 Normal、Heading 1）"]
    R3 -->|若为空| R4["4. 基样式链逐级回溯 (w:basedOn)<br/>（如 Body Text Indent 2 -> Normal）"]
    R4 -->|若为空| R5["5. 文档全局默认 (styles.xml: w:docDefaults)<br/>兜底保障（inherited:docDefaults）"]
```

### 1. 运行块直接格式（Run Direct Formatting）
位于 `w:r/w:rPr`。只有当用户在 Word 中选中文字并单独加粗、改颜色、改字号时出现。
- 提取源标记：`direct`
- `is_inherited`: `False`

### 2. 段落级运行块格式（Paragraph-level Run Properties）
位于 `w:p/w:pPr/w:rPr`。应用于该段落内所有未单独指定格式的运行块。
- 提取源标记：`paragraph_default`
- `is_inherited`: `True`

### 3. 段落样式及其基样式（Style Hierarchy）
段落通过 `w:p/w:pPr/w:pStyle` 绑定样式名称（如 `Normal`、`Body Text`）。在 `word/styles.xml` 中，样式可声明自身的 `<w:rPr>`，并通过 `<w:basedOn w:val="..."/>` 指向父样式。
- 提取源标记：`inherited:<style_name>`
- `is_inherited`: `True`

### 4. 文档全局默认（w:docDefaults）
在 `word/styles.xml` 的根节点下，存在全局默认定义：
```xml
<w:docDefaults>
  <w:rPrDefault>
    <w:rPr>
      <w:rFonts w:ascii="Times New Roman" w:eastAsia="宋体" w:hAnsi="Times New Roman" w:cs="Times New Roman"/>
      <w:sz w:val="21"/> <!-- 21 half-points = 10.5 pt = 五号字 -->
    </w:rPr>
  </w:rPrDefault>
  <w:pPrDefault>
    <w:pPr>
      <w:spacing w:line="240" w:lineRule="auto"/>
    </w:pPr>
  </w:pPrDefault>
</w:docDefaults>
```
- 提取源标记：`inherited:docDefaults`
- `is_inherited`: `True`

---

## 三、常用排版单位与数值换算规则

在解析与输出规范契约时，必须遵循以下标准换算：

1. **字号（Half-Points）**：
   - OpenXML 中 `<w:sz w:val="N"/>` 的单位是 **半磅（Half-Point, 1/144 inch）**。
   - 真实点数（pt）换算公式：$\text{pt} = \frac{N}{2}$。
   - 常见对应表：
     - `w:val="42"` $\to 21.0 \text{ pt}$（二号）
     - `w:val="36"` $\to 18.0 \text{ pt}$（小二号）
     - `w:val="32"` $\to 16.0 \text{ pt}$（三号）
     - `w:val="28"` $\to 14.0 \text{ pt}$（四号）
     - `w:val="24"` $\to 12.0 \text{ pt}$（小四号）
     - `w:val="21"` $\to 10.5 \text{ pt}$（五号，Word 默认正文字号）

2. **边距与坐标（Twips）**：
   - OpenXML 几何边距常以 **Twip（1/20 pt = 1/1440 inch）** 存储。
   - 换算公式：$1 \text{ pt} = 20 \text{ twips}$；$1 \text{ cm} \approx 567 \text{ twips}$。

3. **中西文字体分离（rFonts）**：
   - `w:ascii`：用于 ASCII 字符（西文英文字母、半角阿拉伯数字）。
   - `w:eastAsia`：用于东亚表意文字（中文简体、繁体、日韩汉字）。
   - 中国高校标准：通常要求“西文用 Times New Roman，中文用宋体/黑体”。

---

## 四、高校开题报告的“通篇 Normal”现象治理

在很多中国院校分发的开题报告模板中，模板制作人往往不创建正规的 `Heading 1`、`Heading 2` 样式，而是：
1. 通篇段落都使用 `Normal` 样式；
2. 一级标题直接按键盘加粗并设为 14pt 或 12pt；
3. 或者将全部章节塞进表格的单行单元格中。

`DocxStructureExtractor` 针对该现象专门建立了**多维度启发式大纲探测引擎**：
- 结合底层 `w:outlineLvl`；
- 结合段落长度阈值（$\le 40$ 字符）、加粗标记、字号判定；
- 结合标点符号截断（无结尾句号/分号）；
- 结合标准学术关键词（`前言`、`正文`、`总结`、`参考文献`）与数字编号（`一、`、`（一）`、`1.1`）；
- 排除纯作者姓名、指导教师、院系等元数据行。
从而即使在“零正规样式”的非标文档中，也能精准逆向出 100% 结构化的大纲骨架。

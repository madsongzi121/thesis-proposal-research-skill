# OpenXML 命名空间、书签与语义隔离原理解析

本文档系统阐明 OpenXML (ECMA-376 / ISO/IEC 29500) 底层架构、原生 Word 批注装配规范、多媒体保真机制，以及面向学术论文与工程报告的**受保护章节语义隔离与防篡改验证准则**（严格对齐 PC-08 规约）。

---

## 1. OpenXML 容器模型与工程现实

DOCX 格式的物理形态是标准的 OPC (Open Packaging Conventions) ZIP 压缩包。解包后由多个相互解耦的 XML 片段（Part）与二进制资源（如图片）构成：

```
document.docx (ZIP 容器)
├── [Content_Types].xml                  # 包内所有 Part 的 MIME 类型声明
├── _rels/
│   └── .rels                            # 顶层包级关系定义（指向 officeDocument 等）
├── docProps/
│   ├── app.xml                          # 应用程序统计元数据（页数、字数、版本）
│   └── core.xml                         # 核心 Dublin Core 元数据（作者、修改时间）
└── word/
    ├── document.xml                     # 文档正文 XML 主干（段落、表格、文字 Run）
    ├── styles.xml                       # 样式表（Normal, Heading 1, CommentReference 等）
    ├── comments.xml                     # 原生批注正文内容库
    ├── _rels/
    │   └── document.xml.rels            # 正文对批注、图片、超链接等资源的外部关联索引
    └── media/                           # 嵌入的高清图表、拓片、照片等静态资源
        ├── image1.png
        └── image2.jpeg
```

### 1.1 辩证纠正“绝对不读不打开”的伪命题

在既往的大体量（如 54MB、数百段落）报告修订任务中，曾出现将安全防护机械化为“绝对不准解压 DOCX、绝对不准打开 ZIP、绝对不准读取任何 XML 节点”的不可执行假把式：
*   **物理常识**：DOCX 是 ZIP 包，要修改任何一处正文或注入任何一条批注，就**必须打开 ZIP 容器并解析 `word/document.xml`**。
*   **真实红线**：受保护章节的真正安全隔离，是**“严禁读取其语义内容与生成改写”**。即严禁将受保护章节喂入大模型进行语义重构、改写、伪原创或逻辑重组，严禁对保护区域执行非预期的修改。
*   **允许且必须的操作**：
    1.  **底层结构定位**：依据段落绝对索引或大纲标题边界标签，在 XML 树上快速标记受保护范围；
    2.  **Opaque XML 字节与哈希快照**：在修改前提取受保护区域各段落的原始 XML 字节（`etree.tostring(p)`）并计算 SHA-256 哈希；
    3.  **零篡改断言校验**：修订完成并准备打包前，逐段比对受保护段落的 XML 字节与哈希，核验保护区 XML 字节与哈希一致（物理零变动）。

---

## 2. 原生 Word 批注（Comments）装配规范

在 DOCX 中注入合规的原生批注，必须满足 OpenXML 严格的三方联动规范。**严禁直接在正文段落中用纯文本括号拼接修改说明冒充批注**。

### 2.1 批注三方联动架构

```mermaid
graph TD
    subgraph DocXML ["word/document.xml (正文)"]
        A["w:commentRangeStart (w:id=N)"] --> B["w:r 目标文本 Run"]
        B --> C["w:commentRangeEnd (w:id=N)"]
        C --> D["w:r / w:commentReference (w:id=N)<br/>[样式: CommentReference]"]
    end

    subgraph RelXML ["word/_rels/document.xml.rels (关系)"]
        R["Relationship (Id=rIdK, Target=comments.xml,<br/>Type=.../relationships/comments)"]
    end

    subgraph CTXML ["[Content_Types].xml (内容类型)"]
        CT["Override (PartName=/word/comments.xml,<br/>ContentType=...wordprocessingml.comments+xml)"]
    end

    subgraph CommXML ["word/comments.xml (批注内容)"]
        CM["w:comment (w:id=N, author, date)<br/>w:p / w:r / w:t (修改说明、原句与新句)"]
    end

    DocXML -.->|"引用 ID=N"| CommXML
    RelXML -.->|"声明挂接"| CommXML
    CTXML -.->|"MIME 认可"| CommXML
```

### 2.2 唯一 ID 分配与防碰撞算法

若源文档已有审阅批注（例如导师或先前回合留存的批注），直接从 `0` 或 `len(changes)` 开始编号会导致既有批注被覆盖或造成 Word 解析崩溃。
*   **正规做法**：在初始化时解析已有 `word/comments.xml`，检索所有现存批注的 `w:id`：
    $$\text{next\_id} = \max(\{ \text{int}(id) \mid id \in \text{existing\_cids} \}) + 1$$
    确保新批注 ID 严格单调递增，永不碰撞。

### 2.3 闭合完整性断言

每个合法注入的批注 ID，在 `word/document.xml` 中必须满足且仅满足：
*   恰好 1 个 `w:commentRangeStart`
*   恰好 1 个 `w:commentRangeEnd`
*   恰好 1 个 `w:commentReference`
三者缺一不可，顺序必须为 `Start` $\to$ `[Runs]` $\to$ `End` $\to$ `Reference`。

---

## 3. 手术式 OOXML vs 高层 python-docx 重写

在文档工程中，不能片面将所有 `python-docx` 操作概括为“必然丢图”，而应理性分析其适用范围与架构局限：

| 评估维度 | 高级库 `python-docx` 直接重写 | 手术式 `lxml` 底层精准操作 (本技能) |
| :--- | :--- | :--- |
| **原生批注支持** | 原生 API 不支持批注写入；若强行注入需穿透 oxml | 原生建立 `comments.xml`、关系与内容类型，完整闭合 |
| **已有批注保全** | 读取并另存时，往往静默丢弃未建模的批注 Part | 完整保全既有批注，按最高 ID 增量扩充 |
| **受保护章节保真** | 重新序列化时可能重排属性、重新声明命名空间 | 逐段比对原始序列化 XML 字节，核验 SHA-256 哈希一致 |
| **跨 Run 句级定位** | 文本分散在多个 Run 时，高级替换极易破坏内部样式 | 字符级 `split_at` 算法，在精确偏移处切分 Run 并继承 `rPr` |
| **静态媒体保全** | 对标准嵌入图有效，但复杂绘图组/形状可能丢失元数据 | 直接读写原始 ZIP 字节，`word/media/` 100% 逐字节哈希一致 |
| **上标引文处理** | 需手动构建复杂 XML 元素 | 自动正则识别 `[n]`，精准打上 `vertAlign="superscript"` |

因此，面对需要**局部保护、保留既有批注、跨 Run 精准替换、上标与超链接保真**的高脆弱性学术报告，必须采用底层手术式 OOXML 方案。

---

## 4. 字符级跨 Run 分割算法 (`split_at`) 原理

在 Word 中，一句自然语言文本常常因拼写检查、输入法分段、部分加粗等原因被拆碎在多个 `<w:r>` 节点中：
```xml
<!-- 示例：一句话被切碎为 3 个 Run -->
<w:p>
    <w:r><w:t>本课题针对</w:t></w:r>
    <w:r><w:rPr><w:b/></w:rPr><w:t>出土木简</w:t></w:r>
    <w:r><w:t>开展跨屏交互设计研究[1]。</w:t></w:r>
</w:p>
```
若要替换“出土木简开展跨屏交互”，目标字符串横跨了第 2 个 Run 与第 3 个 Run。

### 4.1 算法流程

1.  **字符偏移映射**：遍历段落下所有子节点的纯文本，计算目标字符串的绝对字符起始索引 `start_char` 与结束索引 `end_char`；
2.  **双向原子切分**：
    *   调用 `split_at(paragraph, end_char)`：在结束字符处将所属 Run 切分为前部与后部，后部保留原始 `rPr`；
    *   调用 `split_at(paragraph, start_char)`：在起始字符处将所属 Run 切分为前部与后部；
3.  **选区收拢与校验**：由于两次切分已在段落子节点列表确立了物理边界，落在 `[start_char, end_char]` 之间的所有节点恰好完整拼接出待替换的原文；
4.  **无损替换与样式继承**：移除选区内的原有节点，继承首节点的样式属性（`rPr`），将新文本拆解为带上标识别的 Run 序列并插入；
5.  **原生批注锚定**：将批注的起始与结束标记精准包裹在新插入的 Run 序列两侧。

---

## 5. 多媒体保全与视觉验收准则

### 5.1 多媒体图片字节级一致性验证

文档中的高清图表（如出土木简高精拓片、理论框架图）保存在 `word/media/` 目录下。
*   在解包时记录所有媒体文件的相对路径与 SHA-256；
*   在打包另存时，原始媒体数据不做任何解码或重新压缩，以原始未修改字节写出；
*   在新生成的 DOCX 中重新解包并计算 `word/media/` 的哈希字典，断言新旧哈希完全恒等。

### 5.2 视觉排版验收准则（拒绝 CRC 伪验收）

既往流程中常有“只要 `zipfile.testzip()` 返回 None 就声称文档排版完全合格”的严重漏洞。
*   `testzip()` 仅验证 ZIP 归档文件的物理解压缩 CRC，**完全无法保证 XML 标签嵌套错误、页面分页破损、图表溢出或样式断层**；
*   **真正的视觉验收**：动态探测系统可用的无头办公渲染工具（LibreOffice `soffice` 与 Poppler `pdftoppm`），将 DOCX 光栅化为页面 PNG 序列供人工排版抽检；
*   **容差与降级机制**：若宿主环境未安装上述渲染套件，程序必须在核验报告中客观标记 `"visual_verification": "VISUAL_VERIFICATION_SKIPPED_TOOL_UNAVAILABLE"`，**严禁将未渲染的文档盲目断言为视觉合格，也不得因缺少非必需外置命令而直接崩溃中断**。

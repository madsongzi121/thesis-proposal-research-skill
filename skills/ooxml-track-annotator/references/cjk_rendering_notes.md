# 无头环境中文（CJK）文档渲染与字体隔离配置指南

本文档为 `ooxml-track-annotator` 及其关联工具链在无头（Headless）环境下执行 DOCX -> PDF -> PNG 栅格化渲染的工程操作规约与技术指南。重点解决在无 GUI、无 Root 权限、不修改宿主全局配置的前提下，实现高质量中文汉字、全角标点、精细上下标、表格及批注锚点的物理视觉呈现。

---

## 1. 核心架构与无头办公引擎渲染机理

### 1.1 依赖工具链与执行流
在自动化流水线中，DOCX 文档的视觉渲染通常采用官方提供的两阶段流水线：
```mermaid
flowchart LR
    A["DOCX 文档 (OpenXML)"] -->|LibreOfficeDev 无头转换| B["中间矢量 PDF"]
    B -->|Poppler pdftoppm 栅格化| C["高分辨率页图 (PNG)"]
```

### 1.2 无头模式下的字体发现机制（Fontconfig）
* **GUI 桌面端 vs 无头命令行端**：
  * 在 macOS 桌面端，Word 或 LibreOffice GUI 通过系统 Cocoa / CoreText 图形框架直接挂载系统字体管理器；
  * 在无头（Headless）运行模式下（如 `LibreOfficeDev --headless --convert-to pdf`），办公引擎直接链接 `libfontconfig.dylib` 与 `libcairo.dylib`，**完全依赖 Fontconfig 规则定位字体与字符映射**。
* **072 历史空白缺陷的根因**：
  * LibreOffice 内置的 `fonts.conf` 仅包含历史旧路径（如 macOS 10.x 时代的 `com_apple_MobileAsset_Font3/4`），未覆盖现代 macOS 14+（Sonoma/Sequoia）的 `com_apple_MobileAsset_Font8`；
  * 内置配置中的缓存目录指向未展开的构建机占位符 `/@.___________________OOO/var/cache/fontconfig`，导致缓存写入失败；
  * 缺失中文字体名映射规则时，Fontconfig 盲目回退到西文、希伯来文或傈僳文字体，导致 PDF 缺少中文字形轮廓，最终栅格化的 PNG 呈现大段空白或方块豆腐块（Tofu）。

---

## 2. 零侵入字体隔离配置范式（Zero Global Mutation）

为了严格遵守生产环境安全准则（禁止修改 `/etc/fonts/fonts.conf`、禁止向系统全局目录写入文件、禁止将商业受保护字体拷贝进可分发制品包），必须采用**工作区隔离 + 临时环境变量注入**范式。

### 2.1 隔离配置四要素
1. **只读字体发现**：仅在配置文件中声明宿主既有字体的只读物理路径，不执行文件拷贝；
2. **工作区隔离缓存**：将 `<cachedir>` 指向工作区内部或临时目录（如 `tests/.../fontconfig/cache`），避免权限报错；
3. **精准别名映射**：通过 `<match target="pattern">` 将 Word 常用中文字体（宋体、黑体、楷体、仿宋等）强行绑定到宿主真实存在的 CJK 字体；
4. **瞬态环境变量**：仅在启动渲染子进程时传入 `FONTCONFIG_FILE`，随进程退出而销毁。

### 2.2 宿主机 CJK 字体发现表
#### (1) macOS 体系只读路径
* 苹方（PingFang SC）：`/System/Library/AssetsV2/com_apple_MobileAsset_Font8/*.asset/AssetData/PingFang.ttc`
* 华文宋体 / 简宋：`/System/Library/AssetsV2/com_apple_MobileAsset_Font8/*.asset/AssetData/SimSong.ttc`
* 楷体（Kaiti SC）：`/System/Library/AssetsV2/com_apple_MobileAsset_Font8/*.asset/AssetData/Kaiti.ttc`
* 华文黑体 / 细黑：`/System/Library/AssetsV2/com_apple_MobileAsset_Font8/*.asset/AssetData/STHEITI.ttf`
* 华文仿宋：`/System/Library/AssetsV2/com_apple_MobileAsset_Font8/*.asset/AssetData/STFANGSO.ttf`
* 系统宋体：`/System/Library/Fonts/Supplemental/Songti.ttc`
* 冬青黑体：`/System/Library/Fonts/Hiragino Sans GB.ttc`
* 用户 / 共享字体：`/Library/Fonts`、`~/Library/Fonts`（如 Source Han Sans CN、思源宋体）

#### (2) Linux 容器体系只读路径
* 常见路径：`/usr/share/fonts/opentype/noto/`、`/usr/share/fonts/truetype/wqy/`
* 优先绑定：`Noto Sans CJK SC`、`Noto Serif CJK SC`、`WenQuanYi Micro Hei`

---

## 3. 隔离配置文件模板 (`fonts.conf`)

在测试或运行时目录下生成独立的 `fonts.conf`：

```xml
<?xml version="1.0"?>
<!DOCTYPE fontconfig SYSTEM "urn:fontconfig:fonts.dtd">
<fontconfig>
    <description>Antigravity Isolated CJK Font Configuration</description>

    <!-- 宿主机只读字体扫描路径 -->
    <dir>/System/Library/Fonts</dir>
    <dir>/System/Library/Fonts/Supplemental</dir>
    <dir>/System/Library/AssetsV2/com_apple_MobileAsset_Font8</dir>
    <dir>/Library/Fonts</dir>
    <dir>~/Library/Fonts</dir>

    <!-- 严格限制在工作区内的独立缓存目录 -->
    <cachedir>/path/to/workspace/fontconfig/cache</cachedir>

    <!-- 常见中文文档字体映射至宿主 CJK 实体字体 -->
    <match target="pattern">
        <test name="family"><string>SimSun</string></test>
        <edit name="family" mode="assign" binding="strong"><string>Songti SC</string></edit>
    </match>
    <match target="pattern">
        <test name="family"><string>宋体</string></test>
        <edit name="family" mode="assign" binding="strong"><string>Songti SC</string></edit>
    </match>
    <match target="pattern">
        <test name="family"><string>SimHei</string></test>
        <edit name="family" mode="assign" binding="strong"><string>PingFang SC</string></edit>
    </match>
    <match target="pattern">
        <test name="family"><string>黑体</string></test>
        <edit name="family" mode="assign" binding="strong"><string>PingFang SC</string></edit>
    </match>
    <match target="pattern">
        <test name="family"><string>KaiTi</string></test>
        <edit name="family" mode="assign" binding="strong"><string>Kaiti SC</string></edit>
    </match>
    <match target="pattern">
        <test name="family"><string>楷体</string></test>
        <edit name="family" mode="assign" binding="strong"><string>Kaiti SC</string></edit>
    </match>
    <match target="pattern">
        <test name="family"><string>FangSong</string></test>
        <edit name="family" mode="assign" binding="strong"><string>STFangsong</string></edit>
    </match>
    <match target="pattern">
        <test name="family"><string>仿宋</string></test>
        <edit name="family" mode="assign" binding="strong"><string>STFangsong</string></edit>
    </match>

    <!-- 通用族回退优选规则 -->
    <alias>
        <family>sans-serif</family>
        <prefer>
            <family>PingFang SC</family>
            <family>Hiragino Sans GB</family>
            <family>STHeiti</family>
        </prefer>
    </alias>
    <alias>
        <family>serif</family>
        <prefer>
            <family>Songti SC</family>
            <family>SimSong</family>
            <family>STSong</family>
        </prefer>
    </alias>
</fontconfig>
```

---

## 4. 标准执行命令与流程控制

### 4.1 步骤 1：构建隔离缓存
使用 Bundled Poppler 的 `fc-cache` 工具预热隔离缓存：
```bash
FONTCONFIG_FILE=/path/to/workspace/fontconfig/fonts.conf \
/path/to/runtime/dependencies/native/poppler/poppler/bin/fc-cache -s
```
*验证方式*：
```bash
FONTCONFIG_FILE=/path/to/workspace/fontconfig/fonts.conf \
/path/to/runtime/dependencies/native/poppler/poppler/bin/fc-match "SimSun"
# 预期输出：Songti.ttc: "Songti SC" "Regular"
```

### 4.2 步骤 2：调用 `render_docx.py` 执行渲染
直接将 `FONTCONFIG_FILE` 注入 Python 进程，`render_docx.py` 在派生 LibreOffice 与 pdftoppm 子进程时会自动继承该环境变量：
```bash
FONTCONFIG_FILE=/path/to/workspace/fontconfig/fonts.conf \
/path/to/runtime/dependencies/python/bin/python3 \
  /path/to/skills/documents/render_docx.py \
  input_document.docx \
  --output_dir output_renders \
  --verbose --emit_pdf
```

---

## 5. 多维度视觉验收清单（Visual QA Checklist）

| 检查维度 | 核心检验项 | 判定标准 | 辅助确证手段 |
|---|---|---|---|
| **标题排版** | 一级大纲与二级大纲汉字 | 字体粗细鲜明（如 PingFang Semibold）、居左对齐、无方块乱码 | `pdffonts` 嵌入检查 + 图片高倍裁切 |
| **正文与标点** | 常用汉字与全角标点 | 汉字笔画清晰饱满，书名号《》、双引号“”等排版标点位置正常 | 墨迹密度计算 / OCR 字符识别 |
| **精细上下标** | 化学式与参考文献引用 | $H_2O$ 中 `2` 准确下沉，引文 $[1]$、$[18-20]$ 准确上浮，字号等比缩小 | 局部高分辨率切片比对 |
| **结构化表格** | 表头背景与单元格汉字 | 表头背景色正常渲染，各单元格汉字居中/靠左对齐，边框完整无错位 | 单元格局部图像裁切 |
| **原生批注锚点** | `commentRangeStart/End` 绑定文字 | 批注锚定文字清晰可见（如黄色高亮区域）；OpenXML 底层结构闭合合规 | XML 结构验证 + 锚点区域裁切 |

---

## 6. 原生 Word 批注（Comments）无头视觉行为说明

* **现象说明**：在无头 LibreOffice 导出的 PDF 与 PNG 中，正文批注锚点文字正常呈现，但**右侧边栏不会出现桌面版 Word 形式的展开式批注气泡（Comment Balloons）**。
* **技术根因**：
  1. OpenXML 标准中批注属于独立标记图层（`word/comments.xml`）；
  2. LibreOffice 的无头 PDF 导出滤镜（`writer_pdf_Export`）默认以“打印主文档流”为目标，不扩展页面边距生成交互式审阅气泡；
* **评估原则**：
  * **不应因此判定为渲染失败**；
  * 正文批注锚点存在、XML 校验合规、且中文字体渲染清晰即构成完整的工程闭环验收。

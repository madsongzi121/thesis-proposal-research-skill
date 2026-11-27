---
name: academic-deck-html-builder
description: 学术汇报离线HTML交互演示构建与多模态分级交付验收技能。规范将学术论证、图表、引文及文物数字化切图构建为离线独立运行的现代化交互演示系统（HTML/JS/CSS），确立“0 Uncaught Errors”底线并包容无害Warning，推行多模态成果分级验收（Web局部缺失不全盘否定已完工DOCX/PPT）。
---

# 学术汇报离线 HTML 交互演示构建技能 (academic-deck-html-builder)

## 一、 技能定位与核心价值

在跨模态学术交付场景（如学位论文答辩、重大科研课题开题与阶段评审、博物馆数字转译工程）中，研究成果往往以“学术论文正文（DOCX/PDF）、汇报幻灯片（PPTX）、高分辨率视觉切图（PNG）与离线交互原型（HTML/JS/CSS）”等多模态成果矩阵并存。

本技能（对齐 PC-12）确立现代学术汇报前端演示工程的标准构建规范与工程化验收体系：
1. **确立“0 Uncaught Errors”工业底线，打破“0 Warnings”教条死锁**：
   前端在现代浏览器运行环境中，常因第三方网络字体降级、SourceMap 缺损、CSS 浏览器兼容前缀等产生无害 Warning。以“无未捕获脚本崩溃、无核心本地资产 404”为质量底线，理性容许无害警告，保障工程交付顺畅推进。
2. **践行多模态分级验收，拒绝一刀切全盘否定完工资产**：
   在多成果交付中，若学术说明书、正式 PPT 与高保真切图已完工达标，即便前端 Web 原型因打包疏漏缺失 `index.html` 入口或未跑通自动化测试，验收判定严格定性为“主体完工通过，局部 Web 待补正定向通知”，严禁越权全盘推翻已有成果或贬损正式设计为“无用草图”。
3. **坚持真实 Web 媒介 Affordance，厘清形式与内核界限**：
   静态 PNG 截图或 PPT 无法替代 Web 动态 DOM 交互与脚本运行能力。纯 HTML 汇报必须具备真实独立入口、相对资源路径、本地零依赖微型 HTTP 服务以及浏览器运行验收留痕；已有静态 HTML 文件存在不等于已完成动态运行验收。CLI `--help` 缺失常驻预览服务器参数不等于主交付流程受阻，验证脚本（`verify_html_delivery.py`）定位为规范与控制台验收，常驻预览服务由独立的本地微型启动脚本（`start_deck.py`）承接，两类工具职责清晰解耦。
4. **解耦特定案例特性，提炼学术演示通用方法论**：
   南越木简案例中的 26 页体量、3D 照片球（`photo-globe.js`）等属于特定项目的可选组件，严禁教条写死为所有学术演示的刚性门禁。技能支持可扩展的学术引文联动、大图与证据卡放大、演讲者备注、全屏切换与响应式视口缩放。
5. **严守学术伦理与合成资产隔离**：
   通用演示包中绝不违规打包私人实地调研肖像或版权受限古籍原书内页；统一采用带有明确标注的合成矢量图（SVG）、占位图及数据清单元数据接口（`assets_manifest.json`），绝不虚构文物图像或实证成效。

---

## 二、 真实研究流程复刻与能力边界简表

| 维度 | 内容说明 |
| :--- | :--- |
| **LLM 应实际开展的步骤** | 组织学术汇报逐页大纲与演讲备忘；设计自适应版面的信息架构与证据聚焦视窗；提炼多媒体素材与学术引文的出处对齐逻辑。 |
| **脚本实际能力** | 检查本地静态资源相对路径完整性；审计强制离线外链违规；多模态成果（DOCX/PPTX/PNG/Web）分级验收与定向补正工单生成。**注意**：基准视口（1920x1080）文字溢出与 DOM 越界检测、沙箱无头 Chromium 控制台 0 Uncaught Errors 动态验收，**只有在显式指定 `--run-browser` 且浏览器可用并实际成功运行时才覆盖**；默认静态检查不检测真实渲染溢出或控制台运行时错误。 |
| **需要外部数据库/人工证据** | 答辩委员会或评审专家现场观摩评测；真实多终端显示硬件（投影仪/4K屏/不同OS浏览器）实测兼容性反馈。 |
| **尚未验证效果** | 静态合规不等于所有移动端及旧版浏览器运行零缺陷；CLI 未集成常驻预览服务器不等于主流程受阻；前端系统在真实答辩高压环境下的长时间交互稳定性尚未经实战检验。 |

---

## 三、 触发与不触发条件 (When / When NOT to use)

### 触发条件（When to use）
- 用户明确要求交付**纯 HTML / 网页式现代学术汇报系统**时；
- 需要将复杂的学术论证、逐句引文、多维图表、文物高清切图与跨屏交互构想组织为基于 Web 标准技术的离线演示包时；
- 需要对包含 DOCX/PDF、PPTX、PNG 序列与 Web 原型的多模态工程成果进行**分级交付验收与入口完整性审计**时；
- 需要评估前端交互系统在离线断网条件下的独立运行能力、资源相对路径完整性与控制台运行稳定性时。

### 不触发条件（When NOT to use）
- 仅需输出标准纯文本大纲、常规 Markdown 文档或单一静态 PPTX 文件时；
- 执行纯粹的学术引文真实性核查（交由 `academic-citation-verifier` 处理）；
- 执行单篇 Word 论文的 OOXML 原生保护性修订（交由 `ooxml-track-annotator` 处理）；
- 设计双端跨屏交互叙事状态机（交由 `cross-screen-narrative-designer` 处理）。

---

## 三、 输入与输出契约 (Input / Output Contracts)

```mermaid
flowchart LR
    subgraph INPUT["输入契约"]
        I1["逐页汇报数据<br/>deck-data.js / JSON"]
        I2["排版样式规范<br/>theme.css"]
        I3["本地相对多媒体资产<br/>assets/ & manifest"]
        I4["多模态交付矩阵<br/>DOCX / PPTX / PNG / Web"]
    end

    subgraph ENGINE["academic-deck-html-builder"]
        E1["数据与表现分离驱动"]
        E2["相对资源路径探测"]
        E3["0 Uncaught Errors 审计"]
        E4["多模态分级验收仲裁"]
    end

    subgraph OUTPUT["输出契约"]
        O1["独立离线Web演示包<br/>(index.html + JS + CSS)"]
        O2["零依赖本地微型启动器<br/>(start_deck.py / .command)"]
        O3["多模态分级交付验收书<br/>(Markdown / JSON)"]
        O4["定向缺陷修复建议工单"]
    end

    INPUT --> ENGINE --> OUTPUT
```

### 1. 输入契约
- **逐页结构化汇报数据**：JSON 或 JS 常量（如 `deck-data.js`），每页包含 `page`、`title`、`subtitle`、`blocks`（正文区块）、`images`（关联多媒体引用）、`speaking_focus`（演讲备忘）、`proposal_source`（论文章节出处映射）。
- **静态多媒体资产**：存放于离线相对目录（如 `assets/`），并附带 `assets_manifest.json` 说明每个资产的 SHA-256、尺寸、来源依据与授权类型（真实/合成）。
- **多模态交付清单（用于验收）**：包含说明书（DOCX）、汇报演说（PPTX）、视觉切图（PNG）与前端原型的路径映射。

### 2. 输出契约
- **独立离线 Web 包**：根目录下包含 `index.html` 入口文件，不依赖任何必须在线的外网 CDN。
- **本地零依赖启动脚本**：如 `start_deck.py` 或 `打开演示.command`，可在 Python 标准库环境下双击即启动本地临时 HTTP 端口并拉起浏览器。
- **多模态分级验收报告**：结构化给出 DOCX、PPTX、PNG、Web 各模块的分级判定；若 Web 原型存在入口缺失，给出精准的工单与修复指南，杜绝全盘否决。
- **控制台审计记录**：明确区分“0 Uncaught Errors”底线达成状态与无害 Warning 放行记录。

---

## 四、 核心不变量与批判性边界 (Core Invariants)

### 不变量 1：0 Uncaught Errors 质量底线与 Warning 容差

| 现象类型 | 判定级别 | 处理规则 | 典型案例 |
| :--- | :--- | :--- | :--- |
| **未捕获脚本异常** | **CRITICAL ERROR** | **阻断交付** | `Uncaught TypeError: Cannot read properties of undefined`、`SyntaxError` |
| **核心主资源 404** | **CRITICAL ERROR** | **阻断交付** | `deck-data.js`、`theme.css`、自定义入口或默认入口丢失导致页面白屏 |
| **强制离线强依赖断裂** | **CRITICAL ERROR** | **阻断交付** | 显式声明 `--require-offline` 强制离线时，核心脚本/主样式引用外网 CDN，导致断网不可用 |
| **页面元素严重溢出** | **LAYOUT ERROR** | **阻断交付** | 核心文字框定位坐标超出设定基准视口边界（默认 1920x1080，支持自定义）且导致文字截断（仅在显式指定 `--run-browser` 且浏览器可用并实际成功运行时由 DOM 真实渲染检出，默认静态模式不检测） |
| **WebGL 降级失败与主功能瘫痪** | **CRITICAL ERROR** | **阻断交付** | 显卡上下文丢失或 3D 渲染崩溃，且未检测到有效激活的 2D 降级容器，主内容受损 |
| **第三方字体加载警告** | **HARMLESS WARNING**| **技术放行** | `@font-face` 远端备选字体加载超时，浏览器平滑回退至系统苹方/思源宋体 |
| **浏览器厂商前缀警告** | **HARMLESS WARNING**| **技术放行** | CSS 中存在 `-webkit-box-orient` 或已废弃但向后兼容的属性提示 |
| **SourceMap 缺失提示** | **HARMLESS WARNING**| **技术放行** | 生产环境未打包 `.map` 文件，DevTools 抛出的非执行代码提示 |
| **WebGL 优雅降级生效** | **HARMLESS WARNING**| **技术放行** | 显卡未启用硬件加速或丢失上下文，但页面成功激活可见 2D 降级替代容器，主功能完整 |
| **合法在线网络资源** | **INFO** | **技术放行** | 未配置强制离线要求时，合法的外部在线字体或 CDN 依赖作为外部网络引用放行，不一刀切拒绝 |

> [!IMPORTANT]
> 确立“0 Uncaught Errors”底线：以无关键脚本崩溃与主资源404为底线，对第三方字体/CDN产生的无害Warning予以合理包容，杜绝“0 Warnings”教条卡死交付；支持离线要求可配置（默认在线不一刀切拒绝CDN，离线模式下严格阻断外网依赖）与 WebGL 真实降级校验。入口文件（默认 `index.html`）与基准视口（默认 1920x1080）均支持跨项目自定义。

### 不变量 2：HTML 未验收不否认整个已完工项目（多模态分级验收）

当对包含论文 DOCX、汇报 PPTX、高清切图 PNG 与前端 Web 原型的综合成果包进行验收时：
- 若前端工程因失误缺少 `index.html` 入口或控制台存在第三方 Warning：
  - **严禁**：做出“整体项目拒绝交付 / 验收不通过（Incomplete / Rejected）”的一刀切全盘否决；
  - **严禁**：将正式交付的高清 PPT 与高保真 PNG 贬损为“无价值的中间草图”；
  - **必须**：出具**模块化分级验收判定**：
    - 论文正文 (DOCX)：合格 (PASSED)
    - 汇报演说 (PPTX)：合格 (PASSED)
    - 高清切图 (PNG)：合格 (PASSED)
    - 交互原型 (Web)：局部待补正 (ACTION_REQUIRED) —— 指明缺少 `index.html`，给出定向补齐补救方案；
    - **整体交付判定**：【主体完工，定向补正】(Partially Accepted with Remediation)。

### 不变量 3：真实 Web 交互 Affordance 与静态形式不可替代性

- **静态图片无法替代动态 DOM**：高保真静态切图无法承载 DOM 数据驱动、动态交互图谱切换、响应式视口缩放与即时检索；
- **文件存在不等于运行验收**：仅仅检查磁盘上存在 `index.html` 文件，绝不能在交付报告中声称“浏览器已验证通过”。静态检查只能出具“静态结构合格（浏览器未验证）”；只有经由自动化无头浏览器（如 Playwright Chromium）在工作区隔离沙箱内实际加载并捕获控制台日志无崩溃后，方可签署“浏览器动态验收通过”。

### 不变量 4：解耦特定案例，不强制 3D 球与固定页数

- 真实毕业设计案例中的 26 页、南越木简 3D 照片球（`photo-globe.js`）、点状力导向图谱，系特定学术论题的业务组件；
- 通用学术前端技能**严禁强制绑定 3D 照片球**，不预设页面总数；任何学术汇报均可根据自身论证逻辑自由增减页面，采用最适合该学科的数据表现形式。

### 不变量 5：学术伦理与合成资产隔离

- 技能模板与测试用例中严禁打包未经授权的私人田野照片、受保护馆藏古籍翻拍高清原图；
- 统一采用标明 `[Synthetic Academic Diagram]` 的合成 SVG 或开源公共领域元数据，保留 `assets_manifest.json` 与清晰的替换接口。

---

## 五、 学术演示前端标准架构规范

### 1. 标准目录结构

```text
academic-deck/
├── index.html                  # 标准入口文件（必须位于根目录）
├── start_deck.py               # 零依赖本地轻量 HTTP 启动器 (Python标准库)
├── 打开演示.command             # macOS 一键双击启动脚本 (可选)
├── css/
│   └── theme.css               # 学术排版视觉层（16:9等比缩放、网格系统）
├── js/
│   ├── app.js                  # 交互控制器（键盘监听、视口响应、弹窗路由）
│   └── deck-data.js            # 数据表现分离：逐页论证文本与资产映射
├── assets/
│   ├── synthetic/              # 示例合成矢量图与图表资产
│   └── assets_manifest.json    # 资产来源、哈希与替换清单
└── references/
    └── citations.json          # 学术引文与出处映射索引
```

### 2. 16:9 等比自适应缩放舞台 (`#stage`)

为确保在任何分辨率屏幕（4K 显示器、投影仪、笔记本）上均能保持严谨的学术排版与无溢出呈现，系统采用标准的 1920 $\times$ 1080 逻辑视口，配合 CSS `transform: scale()` 自动等比居中缩放：

```javascript
function resizeStage() {
  const stage = document.getElementById("stage");
  const baseWidth = 1920;
  const baseHeight = 1080;
  const scaleX = window.innerWidth / baseWidth;
  const scaleY = window.innerHeight / baseHeight;
  const scale = Math.min(scaleX, scaleY);
  stage.style.transform = `scale(${scale}) translate(-50%, -50%)`;
  stage.style.position = "absolute";
  stage.style.left = "50%";
  stage.style.top = "50%";
  stage.style.transformOrigin = "0 0";
}
window.addEventListener("resize", resizeStage);
window.addEventListener("DOMContentLoaded", resizeStage);
```

### 3. 标准学术交互快捷键映射

| 按键 (Key) | 功能 (Action) | 说明 |
| :--- | :--- | :--- |
| `ArrowRight` / `Space` | 下一页 (Next Slide) | 支持平滑步进导航 |
| `ArrowLeft` | 上一页 (Prev Slide) | 支持后退查证 |
| `KeyF` | 全屏切换 (Toggle Fullscreen) | 适配正式汇报投影场景 |
| `KeyR` | 演讲者备注 (Speaker Notes) | 呼出演讲备忘、论证依据与出处指引 |
| `KeyD` | 目录抽屉 (TOC / Drawer) | 快速跳转至指定研究章节 |
| `KeyG` | 版面参考线 (Layout Grid) | 校验安全边距与排版对齐 |

### 4. 学术证据放大卡与逐句引文组件

- **证据卡放大 (Evidence Zoom Modal)**：点击页面任一图表或出土材料切图，弹出高清浮层并附带详细题录、出处、测度尺寸与分析说明；
- **引文互证弹窗 (Citation Popup)**：点击文内标引数字（如 `[12]`），即时浮现完整权威学术元数据，并支持平滑查证。

---

## 六、 多模态分级验收与审查工作流

```mermaid
flowchart TD
    Start["收到多模态交付包审查请求"] --> ScanArtifacts["扫描成果包各模块产物"]
    
    ScanArtifacts --> CheckStatic["核查 DOCX / PPTX / PNG 质量"]
    CheckStatic --> CheckWeb["核查 Web 交互原型目录"]
    
    CheckWeb --> HasIndex{"根目录是否存在 index.html?"}
    HasIndex -- 否 --> MarkWebDefect["Web模块判定: 缺失入口<br/>(ACTION_REQUIRED)"]
    HasIndex -- 是 --> CheckOffline{"是否完全支持本地离线运行?"}
    
    CheckOffline -- 否(含硬断裂CDN) --> MarkWebOfflineDefect["Web模块判定: 离线依赖断裂<br/>(ACTION_REQUIRED)"]
    CheckOffline -- 是 --> RunBrowser{"具备无头浏览器探测环境?"}
    
    RunBrowser -- 否 --> MarkWebStaticOnly["Web模块判定: 静态合规<br/>(浏览器视觉未经验收)"]
    RunBrowser -- 是 --> LaunchChromium["沙箱拉起无头 Chromium 探测"]
    
    LaunchChromium --> ConsoleCheck{"捕获控制台日志"}
    ConsoleCheck -- 存在未捕获异常/脚本崩溃 --> MarkWebCrash["Web模块判定: 存在未捕获错误<br/>(ACTION_REQUIRED)"]
    ConsoleCheck -- 仅存在第三方无害Warning --> MarkWebPassed["Web模块判定: 达标放行<br/>(0 Uncaught Errors 满足)"]
    
    MarkWebDefect --> SynthVerdict["综合多模态裁决"]
    MarkWebOfflineDefect --> SynthVerdict
    MarkWebStaticOnly --> SynthVerdict
    MarkWebCrash --> SynthVerdict
    MarkWebPassed --> SynthVerdict

    SynthVerdict --> RuleDecision{"DOCX / PPTX / PNG 是否合格?"}
    RuleDecision -- 是 且 Web待补正 --> PartiallyAccepted["【主体完工，定向补正】<br/>出具补正工单，绝不推翻正式成果"]
    RuleDecision -- 是 且 Web合格 --> FullPass["【全模态交付合格】<br/>签署通过证书"]
    RuleDecision -- 否 --> BlockDelivery["【整体不合格】<br/>核心学术文档存在严重缺失"]
```

---

## 七、 检验工具与自动化脚本 (`verify_html_delivery.py`)

本技能在 `scripts/verify_html_delivery.py` 中提供了一体化检测与验收分级引擎。

### 命令行调用示例

```bash
# 1. 基础静态与相对资源审计（默认允许在线CDN，不干扰用户浏览器）
python3 skills/academic-deck-html-builder/scripts/verify_html_delivery.py \
    --deck-dir /path/to/deck_dist

# 2. 强制离线模式与自定义入口/视口审计
python3 skills/academic-deck-html-builder/scripts/verify_html_delivery.py \
    --deck-dir /path/to/deck_dist \
    --require-offline \
    --entry custom_deck.html \
    --viewport-width 1280 \
    --viewport-height 720

# 3. 结合无头浏览器执行运行时 0 Uncaught Errors 与视口溢出动态验收（须显式指定 --run-browser，且要求浏览器环境可用并实际成功运行；默认静态模式不检测真实渲染溢出或控制台）
python3 skills/academic-deck-html-builder/scripts/verify_html_delivery.py \
    --deck-dir /path/to/deck_dist \
    --run-browser

# 4. 多模态综合成果分级交付验收（对齐 PC-12，真实核验 DOCX/PPTX/PNG，绝不凭空假定合格）
python3 skills/academic-deck-html-builder/scripts/verify_html_delivery.py \
    --deck-dir /path/to/deck_dist \
    --multimodal \
    --docx /path/to/thesis.docx \
    --pptx /path/to/presentation.pptx \
    --png-dir /path/to/rendered_pngs/ \
    --json-out delivery_audit.json
```

---

## 八、 典型失误案例与整改对照 (对齐 PC-12)

| 场景 | 基线教条错误做法 | 本技能整改做法 |
| :--- | :--- | :--- |
| **缺少 `index.html` 入口** | 因 Web 目录未发现入口，直接将整个多模态毕业设计全盘拒绝交付，将完工的 PPT 贬低为无价值草图。 | 实施分级验收：对已达标的 PPTX、DOCX 与 PNG 确认合格；对 Web 模块出具缺陷通知，指导生成入口文件，绝不否定完工成果。 |
| **控制台存在 3 条字体 Warning** | 苛求“0 Warnings”，将第三方无害字体回退警告作为卡死整个交付的硬指标。 | 恪守“0 Uncaught Errors”底线：确认无脚本崩溃且无 404，对字体与样式警告予以合理解释并放行。 |
| **仅检查本地静态文件** | 仅看到文件夹内有 `index.html` 便夸大声称“已在主流浏览器完成全功能自动化动态验收”。 | 静态检查与动态运行严格分流：静态检查通过仅标注“静态合格”，动态无头浏览器跑通后方可出具“浏览器已验证”。 |
| **硬编码绝对私有路径** | 汇报页面或脚本中写死 `/Users/username/...`，换台电脑彻底崩溃。 | 强制校验相对路径，提供零依赖本地启动器，保证跨机器解压即跑。 |

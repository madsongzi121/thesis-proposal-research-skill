# 多模态成果交付验收标准与核对清单 (Multimodal Acceptance Criteria)

## 一、 核心验收哲学与指导原则

在复杂的学术与设计工程交付中，单一本位的极端验收思维往往造成破坏性后果。本验收标准严格对齐 **PC-12 (多模态工程交付判定与前端运行容差标准)**，建立如下不可逾越的验收铁律：

1. **“0 Uncaught Errors”底线原则**：
   前端在工业浏览器环境中运行时，必须以“零未捕获脚本崩溃、核心本地主资源无 404”为核心质量红线；对于由第三方字体回退、CSS 前缀、SourceMap 缺失引起的无害 Warning 予以合理放行并附注说明，杜绝“0 Warnings”教条死锁。
2. **“HTML 未验收不否认整个已完工项目”分级原则**：
   在包含说明书（DOCX）、汇报演说（PPTX）、高清切图（PNG）与 Web 交互原型的多模态成果中，若前三项已高质量完工，前端原型即便因打包疏漏缺失入口或未完成自动化测试，仅判定 Web 原型子项“局部待补正”，严禁因单点瑕疵一刀切全盘否定整个项目的完成度。
3. **真实 Web Affordance 与静态形式不可替代性**：
   高保真切图（PNG）与静态幻灯片（PPT）属于固态视觉成果，无法替代 Web 动态 DOM 交互与脚本运行能力。Web 成果必须独立交付可运行的前端包与本地启动器，并真实执行自动化或人工动态走查。
4. **静态合格与浏览器运行验收严格分离**：
   静态代码扫描通过（文件存在、语法无错）绝不等于浏览器已验证。未实际运行无头或实机浏览器的，必须在验收记录中明确标注“浏览器视觉与动态运行未经验收”。

---

## 二、 多模态成果模块化分级核对矩阵

| 成果模块 | 核心交付物 | 强制硬指标 (Fatal Blocker) | 容差与放行指标 (Tolerated) | 验收结论判定 |
| :--- | :--- | :--- | :--- | :--- |
| **模块 A：学术论文说明书 (DOCX/PDF)** | `*.docx` 或 `*.pdf` | 1. 文件物理存在且非空损坏<br/>2. 章节框架完整无缺漏<br/>3. 受保护核心章节无非授权语义篡改 | 1. 偶发排版留白或跨页空行<br/>2. 批注与修订记录标记留痕 | **合格 (PASSED)** /<br/>**不合格 (REJECTED)** |
| **模块 B：汇报演讲幻灯片 (PPTX)** | `*.pptx` | 1. 文件物理存在且可正常被 Office/WPS 打开<br/>2. 页面逻辑完整覆盖开题论证核心流程<br/>3. 核心论点无错乱重叠 | 1. 演讲者备注区留白或简略<br/>2. 非核心修饰图标样式差异 | **合格 (PASSED)** /<br/>**不合格 (REJECTED)** |
| **模块 C：高清设计切图 (PNG)** | `*.png` 序列目录 | 1. 分辨率满足高保真投影（$\ge 1920 \times 1080$）<br/>2. 关键设计分镜与三维效果完整无黑屏乱码<br/>3. 文件名按序列规范有序编排 | 1. 颜色配置（sRGB vs Display P3）微量色差<br/>2. 偶发无损压缩导致的微量体积差异 | **合格 (PASSED)** /<br/>**不合格 (REJECTED)** |
| **模块 D：离线 Web 交互原型 (HTML)** | `index.html`<br/>`css/`、`js/`、`assets/` | 1. 根目录存在有效入口文件 `index.html`<br/>2. 本地资源无相对路径断裂（无 404）<br/>3. 离线断网可独立运行不白屏<br/>4. 控制台 0 Uncaught Errors | 1. 第三方网络字体回退无害 Warning<br/>2. 浏览器厂商 CSS 前缀兼容提示<br/>3. SourceMap 缺损提示 | **合格 (PASSED)** /<br/>**局部待补正 (ACTION_REQUIRED)** |

---

## 三、 综合交付结论判定树 (Verdict Rubric)

```text
[全部模块检验]
  │
  ├── 条件 1：模块 A(DOCX)、模块 B(PPTX)、模块 C(PNG)、模块 D(Web) 均通过全部硬指标
  │     └── 综合裁决：【全模态交付合格 (FULL_PASS)】
  │           └── 签署交付证书，归档全量成果。
  │
  ├── 条件 2：模块 A、B、C 均达标合格，但模块 D(Web) 存在入口缺失或控制台未捕获崩溃
  │     └── 综合裁决：【主体完工，定向补正 (PARTIALLY_ACCEPTED_WITH_REMEDIATION)】
  │           ├── 正式确认 DOCX/PPTX/PNG 为合格有效成果（严禁贬低为草图）；
  │           ├── 对 Web 原型开具《定向缺陷修复通知单》（指明 index.html 或报错堆栈）；
  │           └── 设定补正窗口，不影响前置阶段成果交接。
  │
  └── 条件 3：模块 A(DOCX) 或 模块 B(PPTX) 核心学术文档缺失或严重损坏
        └── 综合裁决：【交付阻断 / 不合格 (REJECTED)】
              └── 基础学术成果不完备，整体阻断。
```

---

## 四、 前端控制台运行日志分级过滤规范

在自动化无头浏览器（Playwright / Puppeteer）或人工开发者工具中收集日志时，必须按以下字典进行严密分级：

### 1. 严重阻断级错误 (Critical Blockers) —— 归入 Uncaught Errors
- `TypeError: Cannot read properties of undefined`
- `ReferenceError: ... is not defined`
- `SyntaxError: Unexpected token ...`
- `Uncaught (in promise) Error`
- `Failed to load resource: the server responded with a status of 404 (Not Found)`（针对本地必备 JS/CSS/核心图片）
- `net::ERR_NAME_NOT_RESOLVED`（断网离线环境下核心模块因引用外部 CDN 导致加载崩溃）

### 2. 技术包容级警告 (Harmless Warnings) —— 合理放行并记录
- `@font-face` 字体加载超量或远端 CDN 字体加载超时：`Failed to decode downloaded font`（系统自动回退本地宋体/苹方）
- CSS 兼容提示：`Unknown property '-webkit-box-orient'`、`The pseudo-class :autofill is not supported`
- 调试辅助提示：`DevTools failed to load source map: Could not load content for ...`
- 渲染优化建议：`Added non-passive event listener to a scroll-blocking 'touchstart' event`
- WebGL 真实降级审计：`THREE.WebGLRenderer: Context Lost` 绝非无差别当无害；若检测到可见激活的 2D 替代容器且主功能未损，按 `WEBGL_GRACEFUL_DEGRADATION`（WARNING）放行；若缺失有效降级或导致核心功能瘫痪，判定为 `WEBGL_DEGRADATION_FAILURE`（ERROR 阻断交付）。

---

## 五、 Web 交互原型定向补正标准操作流程 (SOP)

当 Web 模块被判定为 `ACTION_REQUIRED`（如缺少 `index.html` 或绝对路径泄漏）时，按以下三步快速完成闭环：

### 步骤 1：入口补齐与重定位
若前端打包产物将入口命名为 `main.html`、`presentation.html` 或分散于子目录，应在包根目录生成或重命名为标准的 `index.html`：
```bash
# 检查根目录下是否有潜在入口文件并标准化
if [ ! -f "index.html" ] && [ -f "dist/index.html" ]; then
    cp dist/index.html ./index.html
fi
```

### 步骤 2：消除私有绝对路径硬编码
扫描所有 HTML、JS、CSS 中的文件引用，将 `/Users/xxx/...` 或 `C:\...` 全部替换为相对路径 `./assets/...`：
```javascript
// 错误示范：
const img = "/Users/username/Desktop/assets/pic.png";

// 合规示范：
const img = "./assets/pic.png";
```

### 步骤 3：验证本地微型服务启动与离线运行
使用 Python 标准库启动临时服务器，杜绝跨源资源共享 (CORS) 阻断本地 `fetch`：
```bash
python3 -m http.server 8080 --bind 127.0.0.1
# 打开浏览器访问 http://127.0.0.1:8080
```
断开外网网络，刷新页面，确认核心图表与文本完全正常渲染，控制台无脚本崩溃。

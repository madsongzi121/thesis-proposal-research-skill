---
name: cnki-download-local
description: Use when asked to search CNKI (知网) for papers or bibliographic records on any topic, locate specific Chinese academic publications, or download explicitly selected CNKI full text using the user's existing access.
---

# 知网本地检索

这是可在 Mac 和 Windows 本地调用的知网网页工作流。用 Node.js 22+ 执行本技能目录下的 `scripts/cli.cjs`。从包根目录运行时，可使用简写 `node cnki.cjs`。先运行 `doctor` 检查 Chrome；只查题录不需要 Python。

## 查论文

1. 从用户的话提取主题和已有条件。用户已给精确检索词时，尊重该范围。用户只给宽泛主题时，按该主题选少量必要的中文常用说法、同义词、子方向或英文术语，作为单独的 `--keyword`。不加入预设学科词；没有必要不扩词。
2. 只查题录、只问有哪些论文，或没明确要求下载全文时，执行 `search`。用 `--from` / `--to` 表达用户给的年份范围（在采集后过滤）。CLI 不直接按语种过滤；可按题录的可见证据筛查，无法确认的语种说明不确定。将每组检索输出到一个新目录；因验证码或登录暂停时，用原参数与原目录续跑。
3. 从 `catalog.json` 和 `catalog.md` 汇报题名、作者、来源、年份与知网链接。用用户的问题判断相关性；命中词只是线索，不能证明内容贴合。需要列核心期刊时，依据有年份的可靠目录核验，缺少证据标为未核实。报告部分结果时，说明暂停状态和已查范围；不把网页的默认命中、采集上限或题录数据当成系统综述或全文证据。

例如：

```text
node cnki.cjs search --topic "海上风电" --keyword "海上风力发电" --from 2021 --out "cnki-results/wind"
```

## 只在用户明确要求全文时下载

先有题录，再从其中选出与目标相符的知网文献编号。若只有题名，则先检索题名，核对作者、来源或年份；同名、低置信度或缺少编号时不猜。全文命令必须显式指定一个或多个 `--id`：

```text
node cnki.cjs download --catalog "cnki-results/wind/catalog.json" --id "库代码:文献编号" --out "cnki-results/wind"
```

以题录中的真实编号替换示例；多篇重复 `--id`。

- `doctor` 显示缺少 PDF 依赖时，已有 Python 3.9+ 的本机可运行 `setup-pdf` 安装包专用依赖。需要登录时，可用 `open` 打开专用 Chrome，让使用者自行登录或连接有授权的机构网络。
- 下载后读 `download-report.json`，分开汇报保存原件、转换成功、无权限和待人工操作。原件放在 `raw/`，PDF 放在 `pdf/`。原生 CAJ/HN 保留原件，标为 `unsupported_format`。
- 碰到登录、验证码或下载归属不明时，先看状态提示。人工完成后可重跑同一命令；不得绕过验证、购买、或冒用会话。不要因为题录能看就声称全文可得。

## 在主论文流程中使用

三套入口共用本配件。检索/可选下载后，按 [共享交接说明](../../../shared/cnki-workflow.md) 生成 handoff.json、literature.json 和 records.ris，再回主流程。已有足够文献或只排版时无需在线检索。

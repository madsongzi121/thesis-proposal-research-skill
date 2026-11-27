---
name: bibliographic-retrieval-converter
description: 跨学术数据库（CNKI、Web of Science、RIS）检索策略规范化、检索留痕管理、题录格式双向转换、参考文献(CR)真实性保留与数据清洗去重技能。
metadata:
  short-description: 文献检索导出、格式转换与清洗去重技能
---

## 知网共享配件接入（2026-11-27）

在线知网数据获取调用共享配件，本模块继续离线清洗与转换。records.ris 以 input-format ris 导入，handoff.json 与原题录旁置保留；原生关键词与 CR 缺失不补造。

先读 [统一调用与证据交接说明](../../../shared/cnki-workflow.md)，按用户实际请求决定检索、全文或直接分析已有文献。



# 文献检索导出、格式转换与清洗去重技能 (bibliographic-retrieval-converter)

跨学术商业数据库（CNKI 中国知网、Web of Science 核心合集、Scopus 等）与文献管理软件（RefWorks、EndNote、Zotero / RIS）提供规范化的题录接入、格式双向转换、关键词字形清洗、参考文献（CR）引文网络保真、版本去重合并以及轻量化 PRISMA 纳排流程留痕。

## 一、 真实研究流程复刻与能力边界简表

| 维度 | 内容说明 |
| :--- | :--- |
| **LLM 应实际开展的步骤** | 结合研究课题提炼并调整多维布尔逻辑检索式；评估跨学科检索结果主题相关度；撰写 PRISMA 检索策略说明与学术史纳排理由。 |
| **脚本实际能力** | 跨数据库格式双向转换（CNKI RefWorks / WoS / RIS）；Unicode NFKC 清洗与引号书名号剥离；作者姓名自然语序保真；参考文献（CR）引文网络保真与兼容占位符公开披露；跨年份异本合并与重名查重分流。 |
| **需要外部数据库/人工证据** | 商业数据库（CNKI / WoS / Scopus）真实在线检索导出文件及精确到日的截止检索快照；人工核对复杂重名学者的学科归属。 |
| **尚未验证效果** | 商业数据库未公开的动态索引更新算法、撤稿与元数据回溯勘误对历史快照的长期漂移影响尚未实证验证；格式转换通过不等于检索策略已涵盖所有相关领域。 |

## 二、 核心原则与批判性边界

1. **实有统计，严禁注水凑量（恪守 PC-01 准则）**：
   学术综述样本量由严格的纳排标准与学术主题自然确定，**实际检出多少、清洗合格多少就分析多少**。严禁为了迎合用户口头或非专业的凑整目标（如“凑满 2000 篇供图谱分析”），擅自从宽泛背景库中随机抽样充数（如硬塞 1500 篇跨学科噪声）。若需背景对照，必须建立完全独立的对比语料库，绝不混合池化。
2. **商业数据库动态更新容差声明（恪守 PC-03 准则）**：
   商业学术数据库具备延迟收录、元数据回溯勘误、撤稿及算法更新的客观特征。**所有检索与清洗结果必须强制记录精确到日的截止时间戳（YYYY-MM-DD）**，明确声明商业数据库动态波动的客观事实，不许诺“未来任何时间在线检索皆可 100% 精确复现完全相同的条目数与排序”，复现性严格基于导出的静态元数据指纹快照。
3. **原生关键词与研究者分类严格隔离（对齐关键词源流审计）**：
   严格区分“原生作者关键词（Author Keywords, K1/DE）”与“研究者主题分类标引（Researcher Thematic Coding）”。**严禁在未作显式披露的前提下，向原生 DE/K1 字段隐蔽注入外部扩充词或题名实体词**，严禁将空关键词文献兜底填造虚假学科词导致 `missing_DE` 伪装呈现为 0。缺失原生关键词的记录如实记录缺词计数（`records_missing_native_keywords`），保持数据可信度。
4. **参考文献（CR）真实性保真与转换占位符公开披露**：
   源题录自带的引文网络（如 WoS 中的 CR 字段）必须 100% 逐行保留；对无 CR 的文献如实标记 `has_cr: False`，严禁通过外部猜测凭空编造引文网络。在将知网 RefWorks 转换为 WoS/CiteSpace 纯文本格式时，系统填充的 `NR 0` 与 `TC 0` **必须在元数据快照中显式声明为软件兼容性占位符**，严禁将占位符伪装为“学界真实零引用”。
5. **作者姓名自然语序保真**：
   解析与转换中文、藏文及其他少数民族作者姓名时，严格保持原有的自然语序，**绝不粗暴按西文规则倒置为“姓, 名”**（如保持“朱丽”、“殷显春”、“格桑朗杰”，杜绝“丽, 朱”或“朗杰, 格桑”）。
6. **格式映射有损声明与损失/拒绝报告（不可宣称全字段双向无损）**：
   跨学术数据库（RefWorks / WoS / RIS）题录转换本质属于格式特定适配与有损映射（如国内统一刊号 CN 在 WoS 中无标准字段而丢弃，WoS 作者全名 AF 在 RefWorks 中合入 A1 等）。**严禁将有损映射宣称为“全字段双向无损”**。转换必须在元数据快照中生成 `conversion_loss_and_fidelity_report` 与 `rejection_or_loss_report`，全面公开字段裁剪、兼容占位符、空词统计与查重决策。
7. **重名跨年去重防误伤与相同题目不同版本合并**：
   查重引擎对相同题名与第一作者文献进行精细化考量：若年份相邻（$\le 1$ 年）或缺年份且符合首发/正刊特征，识别为异本合并，优先保留高丰富度正刊版本并留痕；若发表年份跨度 $> 1$ 年且无相同 DOI，坚决拒绝合并（记录至 `cross_year_dedup_rejections`），杜绝同名作者（重名）跨年代文献误吞并或重要修订再版本被无痕消除。若题名与第一作者相近但双方具备非空且不同的规范 DOI 等强标识冲突，系统仅排查题录技术标识冲突并不做史学异本考据或断言真伪，坚决拒绝自动合并覆盖并全数保留转人工核查（记录至 `doi_collision_rejections`）。

---

## 快速上手与命令调用

本技能内置只读、完全参数化的清洗与转换核心引擎：`scripts/convert_and_clean_records.py`。该脚本不含任何个人绝对路径，支持跨平台命令行调用。

### 常用命令示例

```bash
# 1. 将知网导出的 RefWorks 纯文本转换为 CiteSpace 兼容的 WoS 格式，并输出元数据快照
python3 scripts/convert_and_clean_records.py \
  --input "path/to/cnki_refworks.txt" \
  --output "path/to/converted_wos.txt" \
  --input-format refworks \
  --to-format wos \
  --search-date "2026-10-15" \
  --search-query "TS=(cultural heritage AND digital*)" \
  --database-name "CNKI" \
  --report-json "path/to/metadata_snapshot.json"

# 2. 将 Web of Science 原始导出文本转换为标准 RIS 格式，执行严格查重
python3 scripts/convert_and_clean_records.py \
  --input "path/to/download_wos_01.txt" "path/to/download_wos_02.txt" \
  --output "path/to/export.ris" \
  --input-format wos \
  --to-format ris \
  --dedup-strategy strict \
  --search-date "2026-10-15" \
  --report-json "path/to/wos_snapshot.json"

# 3. 将 RIS 题录转换为 RefWorks 格式，合并异本
python3 scripts/convert_and_clean_records.py \
  --input "path/to/input.ris" \
  --output "path/to/output_refworks.txt" \
  --input-format ris \
  --to-format refworks \
  --report-json "path/to/ris_snapshot.json"
```

### 参数说明
- `--input`, `-i`：输入题录文件路径（支持传入多个文件进行批量聚合导入）。
- `--output`, `-o`：清洗转换后的标准化题录导出路径。
- `--input-format`, `-f`：输入格式，支持 `auto` (自动识别), `refworks`, `wos`, `ris`。
- `--to-format`, `-t`：目标转换格式，支持 `wos` (CiteSpace兼容文本), `refworks`, `ris`。
- `--report-json`, `-r`：PRISMA 筛选流转与元数据审计快照 JSON 交付路径。
- `--search-date`：检索执行截止日期（格式 `YYYY-MM-DD`，强制精确到日，防范商业数据库时间漂移）。
- `--search-query`：执行的检索式表达式（记入审计快照，增强复现性）。
- `--database-name`：商业数据库名称（如 `CNKI`, `Web of Science`, `Scopus`）。
- `--dedup-strategy`：查重策略，支持 `title_author` (题名+一作), `ut_doi` (唯一入藏号/DOI), `strict` (两者结合)。

---

## 标准执行工作流

```mermaid
flowchart TD
    A["多源原始导出 (RefWorks / WoS / RIS)"] --> B["环境与输入校验 (字符集探测 / 格式自动识别)"]
    B --> C["题录中间模型解析 (BibliographicRecord)"]
    C --> D["汉字与少数民族姓名保真 (防止西文姓名倒置)"]
    C --> E["关键词规范化 (NFKC / 引号书名号剥离 / 分号统一)"]
    E --> F["原生关键词与分类扩充严格隔离<br/>(如实记录缺词，不注水伪造)"]
    C --> G["参考文献(CR)与被引真实性校验<br/>(保留CR网络，不伪造引文)"]
    D & F & G --> H["版本合并与查重去重 (UT/DOI / 题名+第一作者)"]
    H --> I["输出去重剔除留痕日志 (Deduplication Audit Log)"]
    H --> J["序列化为目标格式 (RefWorks / WoS / RIS)"]
    J --> K["生成元数据快照与 PRISMA 账本 (Metadata Snapshot JSON)"]
    K --> L["交付下游计量图谱或学术史技能 (S04 / S05)"]
```

### 步骤 1：格式探测与只读解析
解析器以只读模式载入源题录，通过特征字段（`FN Clarivate` / `RT Journal Article` / `TY  - JOUR`）自动识别输入标准，适配 UTF-8、UTF-8 with BOM 及 GB18030 等常见学术库编码，绝不破坏输入文件。

### 步骤 2：字段归一化与数据防伪过滤
- **关键词字形清洗**：统一 Unicode NFKC，剥离外层包裹的双引号、单引号与《》书名号，确保知识图谱节点整洁；
- **概念保护**：严禁合并内涵相近但理论有别的术语（如“二重证据法”与“四重证据法”必须分立）；
- **真实记录缺失**：缺失关键词或缺失摘要的记录，如实标记计数，严禁凭空注入默认兜底词或题名实体词。

### 步骤 3：多维度版本去重与异本合并
针对学术期刊中常见的“网络首发版”、“二次文摘版”及“正式出版版”，按“题名+第一作者+年份”或“DOI/UT”识别同篇异本，优先保留卷期页码完整、含摘要及作者关键词的正刊版，将排除版本记入 `deduplication_audit_log`。

### 步骤 4：目标格式序列化与占位符披露
输出符合 CiteSpace 或通用文献管理软件解析标准的纯文本文件。对于由 RefWorks 转换为 WoS 格式时必须补充的 `NR 0` 和 `TC 0`，自动在快照 JSON 中披露其“软件兼容占位符”属性，确保学术真实性。

### 步骤 5：PRISMA 阶段账本生成
在元数据快照中结构化归档“检索粗检数 $\rightarrow$ 查重数 $\rightarrow$ 纳排初筛数 $\rightarrow$ 最终入库数”，并附带精确到日的截止时间戳和商业数据库更新容差声明，为后续章节写作提供可核验依据。

---

## 渐进式参考文档（按需查阅）

- [PRISMA 文献流转规范与多源题录字段映射规则手册 (prisma_and_mapping_rules.md)](references/prisma_and_mapping_rules.md)：详尽的字段映射全表、PRISMA 适用边界、占位符披露准则与防注水规范。

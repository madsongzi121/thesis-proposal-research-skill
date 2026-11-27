---
name: archaeological-slip-extractor
description: 出土文献（简牍、帛书、金石铭文等）整理本与考古报告核定采录技能。规范逐件采录台账、分号简、图版对齐、残断待缀合标记、非实体杂项客观排除与机器初录防伪门禁。
metadata:
  short-description: 出土文献与简牍整理本核定采录技能
---

# 出土文献与简牍整理本核定采录技能 (archaeological-slip-extractor)

本技能专为出土文献（简牍、帛书、陶文、封泥、金石铭文等）整理本、图录与考古发掘报告提供结构化的多源核定采录与数据治理能力。通过将零散的释文、发掘登记表与图版深度对齐，建立包含唯一实体编码、层位、尺寸、形制、图版索引、释文考订及排除项的结构化台账。

---

## 一、定位与触发原则

### 1. 触发条件 (When to use)
* 面对考古发掘报告、正式整理本扫描件（PDF）、图录，需要将零散的释文、出土登记表与图版逐件对齐并数字化采录时。
* 需要对简牍发掘台账进行清洗、去重、排除非简杂项（如木块、木片、木棍等），确立出土文献实存实体基线时。
* 需要建立双轨页码映射（整理本印刷页与 PDF 物理页）、图版状态标引（图版缺失、多面图、红外正光对读）与残断缀合标记时。
* 需要对 OCR 机器初录文本施加学术防伪门禁，防止未经人工校勘的初录正文直接晋升为学术定论时。

### 2. 不触发条件 (When NOT to use)
* 处理普通无实体文物的二手学术论文时（应由 `bibliographic-retrieval-converter` 负责）。
* 进行高层理论概念抽象、论点论证提炼时（应由 `literature-review-argument-synthesizer` 负责）。
* 进行学术知识图谱与机制映射时（应由 `evidence-graph-content-organizer` 负责）。
* **自动化古文字释读**：本技能严守材料工程边界，**不宣称也不具备自动完成古文字释读与学术断代定论的能力**。

---

## 二、 真实研究流程复刻与能力边界简表

| 维度 | 内容说明 |
| :--- | :--- |
| **LLM 应实际开展的步骤** | 协助对勘学术异读注记与考释释文；解析考古发掘报告中复杂的层位描述与出土情境；辅助比对各家学者的考订异解争议。 |
| **脚本实际能力** | 出土发掘登记表与图版逐件对齐；整理本旧编号排除项分流（非简木块/木片）；双轨页码偏移量自动校验；图版缺失标打（`IMAGE_MISSING_IN_PLATES`）；残简否定语分流与残断拼接标记；导出结构化 JSONL 台账。 |
| **需要外部数据库/人工证据** | 考古发掘报告正式出版物扫描件/高清图版；文博机构实物原件与断茬微痕对勘；出土文献与古文字学界权威专家考释论文与研讨定论。 |
| **尚未验证效果** | 自动化脚本无法替代专家古文字释读；静态规则/词频与测试 fixture 不能证实史学真值；墨迹漫漶处的红外影像考释定论未经验证。 |

---

## 三、 核心原则与批判性边界

1. **实体总数参数化与案例统计口径严格核实（杜绝编造与无据合计）**：
   * 出土文献实体总数由实际登记表行数与排除规则**参数化决定**，严禁将特定项目的具体数值（如“136枚”）写死为跨项目通用规则。
   * **最大编号不等于出土总数**：整理本中的最大编号往往包含发掘流水号、后续清洗排除项或历史跳号（如南越木简最大编号为 158，但排除了 15 个木块后实存木简和碎片为 136 枚）。
   * **旧编号缺口不重编号**：历史发掘编号的空缺应作为客观留痕保留，严禁擅自重新连续顺番，避免与原始出土记录产生对应断裂。
   * **136条、48审核与90不确定的版本口径核定**：在南越木简基准案例中，整理本在排除 15 个木块后确立 136 枚木简与碎片（登记表恰为 136 行），此为该特定项目来源的局部事实，严禁称作“法定136”或普适铁律；释文审核状态口径为：已校定 48 枚（`PAGE_CHECKED: 48`），待二审 15 枚（`needs_second_check: 15`），初录草稿 73 枚（`OCR_DRAFT: 73`），未完成校订者合计 88 枚（48 + 88 = 136）。**严禁将 48 与所谓“90不确定”直接合计（48 + 90 = 138 违背 136 整理口径）**；若仅为算法或教学演示数据，必须显式标注为合成数据（`is_synthetic = True`），绝不混淆真实考古定论。
2. **图版缺失不等于文物不存在（标打 `IMAGE_MISSING_IN_PLATES`）**：
   * 当整理本图版集未收录某简照片或图版缺印时，**必须且只能标打 `IMAGE_MISSING_IN_PLATES`，且明确标记 `has_image = False`**。
   * **严禁脑补伪造图片**，严禁借用邻近简图版拼凑，亦严禁因无图版而妄断实物不存在（实物客观记载于登记表与发掘报告中）。
3. **残断待缀合客观记录（否定语与未经证实严禁作可拼接）**：
   * 严密区分“非实体排除杂项（`NON_SLIP_EXCLUDED`）”、“无图简（`IMAGE_MISSING_IN_PLATES`）”、“残断待缀合（`FRAGMENT_PENDING_JOIN`）”、“不可拼接（`FRAGMENT_UNCONJOINABLE`）”与“未经证实（`FRAGMENT_UNVERIFIED`）”。
   * **否定语与未证实保护**：凡保存状况中含有“不可拼接”、“不能拼接”、“无法拼接”、“不可进行拼接”、“不可缀合”等显式否定语者，统一打标 `FRAGMENT_UNCONJOINABLE`；凡含有“未经证实”、“未证实”、“存疑未证实”、“尚难证实”等修饰者，统一打标 `FRAGMENT_UNVERIFIED`，**绝对严禁将带有否定或未证实语境的残简误判为可拼接（FRAGMENT_PENDING_JOIN）**。
   * 仅针对多段残断、确凿记录可拼接者，如实标打 `FRAGMENT_PENDING_JOIN`。
4. **分号简独立成行**：
   * 原书登记表中独立成行的分号简（如 `021-1` 与 `021-2`），在实体表中必须各自作为独立实体行录入，主键互不冲突，并通过 `base_id` 和 `is_sub_id` 显式保留其母号关联，严禁随意合并。
5. **审核状态多层分离与学术防伪门禁（防伪铁律）**：
   * 严格分离**材料数据审核状态 (`material_review_status`)** 与 **释文校订审核状态 (`text_review_status`)**：
     - 材料数据已核对登记表（`material_review_status = PAGE_CHECKED`），并不代表释文已定论。
     - **OCR 机器初录正文绝不自动变成已校定正文**。凡释文审核处于草稿状态（`MACHINE_DRAFT` / `OCR_DRAFT`）者，系统**强制锁定 `use_for_historical_claims = False`**，严防未经校勘的初录正文直接晋升为学术定论。
6. **双轨页码映射一致性**：
   * 整理本扫描件普遍存在印刷页码与 PDF 物理页码的固定偏移量（如封面、前言、目录占 20 页）。系统校验并维护双轨页码，避免翻查原文时发生页码定位漂移。

---

## 三、采录台账五维字段规范

| 维度分类 | 字段名 (Field) | 类型 | 规范值域 / 约束说明 | 示例 |
|---|---|---|---|---|
| **标识符与实体状态** | `slip_id` | string | 主键唯一，纯数字默认补零至 3 位，分号简保留后缀 | `001`, `021-1` |
| | `source_id` | string | 外键，关联整理本来源题录 | `SRC:S001` |
| | `catalogue_status` | string | `TABLE_PRESENT`（实存木简）/ `NON_SLIP_EXCLUDED`（排除项）/ `FRAGMENT_ONLY` | `TABLE_PRESENT` |
| | `is_sub_id` | boolean | 是否为分号简 | `true` / `false` |
| | `base_id` | string | 母简号（纯数字三位补零） | `021` |
| **考古语境与本体参数** | `find_layer` | string | 出土层位（井内堆积层、遗址文化层等） | `⑧`, `⑪` |
| | `size_cm` | string | 尺寸（长×宽×厚，单位厘米），残长需注明 | `24.5×1.9+0.1`, `16.2（残长）×1.9+0.1` |
| | `character_count` | string/int | 墨书字数（含重文、合文说明） | `11`, `约12` |
| | `preservation` | string | 保存状况原始描述（分段、残损、漫漶程度） | `7段，可拼接，简身多处缺损` |
| | `fragment_status` | string | `COMPLETE` / `FRAGMENT_PENDING_JOIN` / `FRAGMENT_UNCONJOINABLE` | `FRAGMENT_PENDING_JOIN` |
| **图版图像定位与状态** | `plate_no` | string | 原书图版编号，缺失填 `IMAGE_MISSING_IN_PLATES` | `圖版二〇`, `IMAGE_MISSING_IN_PLATES` |
| | `image_status` | string | `PRESENT` / `IMAGE_MISSING_IN_PLATES` / `MULTI_SURFACE` | `IMAGE_MISSING_IN_PLATES` |
| | `has_image` | boolean | 是否存在有效摄影/拓片图像 | `true` / `false` |
| | `plate_print_page` | integer | 图版印刷页码 | `120` |
| | `plate_pdf_page` | integer | 图版 PDF 物理页码 | `140` |
| **释文与考释** | `reading_text` | string | 释文候选正文（存疑字保留口/□及考订括号） | `除大樹围口口口口口口不` |
| | `incipit` | string | 简首字 / 首句索引 | `除大樹围` |
| | `scholarly_notes` | string | 整理者或后续考释学者注记 | `围，或读为园...` |
| | `variant_readings` | array | 多源异读考订版本列表 | `[{"source": "简报", "text": "..."}]` |
| **来源页码与审核状态** | `text_print_page` | integer | 文字释文编印刷页码 | `49` |
| | `text_pdf_page` | integer | 文字释文编 PDF 物理页码 | `69` |
| | `table_print_page` | integer | 简牍登记表印刷页码 | `93` |
| | `table_pdf_page` | integer | 简牍登记表 PDF 物理页码 | `113` |
| | `material_review_status`| string | 材料数据审核状态（`PAGE_CHECKED` / `MACHINE_DRAFT`） | `PAGE_CHECKED` |
| | `text_review_status` | string | 释文校勘审核状态（`PAGE_CHECKED` / `OCR_DRAFT`） | `OCR_DRAFT` |
| | `use_for_historical_claims` | boolean | 是否准许作为学术定论引用（门禁控制） | `false` |

---

## 四、工具与快速上手

技能内置只读、完全参数化的清洗与校验核心脚本：
`skills/archaeological-slip-extractor/scripts/catalog_cleaner.py`

### 命令行调用示例

```bash
# 1. 基础校验与清洗：分离 15 个非木简排除项，标打图版缺失，核验双轨页码偏移 (+20)
python3 skills/archaeological-slip-extractor/scripts/catalog_cleaner.py \
  --input "path/to/raw_slips.csv" \
  --output-clean "path/to/clean_slips.csv" \
  --output-excluded "path/to/excluded_items.jsonl" \
  --report-json "path/to/catalog_audit_report.json" \
  --exclude-ids "002,014,020,022,036,048,054,057,073,086,108,111,114,118,119" \
  --missing-plate-ids "034,035,093" \
  --page-offset 20 \
  --expected-total 136 \
  --strict

# 2. 转换并导出为图谱兼容的 JSONL 格式
python3 skills/archaeological-slip-extractor/scripts/catalog_cleaner.py \
  --input "path/to/raw_catalog.json" \
  --output-clean "path/to/clean_slips.jsonl" \
  --output-excluded "path/to/excluded_slips.jsonl" \
  --report-json "path/to/report.json"
```

---

## 五、剩余人工复核项与当前工具不支持处

为维护学术严谨性，以下事项明确列为**当前工具不支持，必须由专业研究者进行人工复核**：

1. **古文字形体释读与考释定论**：
   * 工具仅保存并隔离 OCR 机器初录正文与异读列表；针对残笔、合文、异体字、假借字及缺损字符（`□`），工具**不替代专家考释**，禁止未经人工逐字核对直接发布为出版级释文。
2. **红外线透视字形与原图对勘**：
   * 工具仅记录图版编号与红外图版标注；墨迹漫漶处的红外字形判读与肉眼对勘，需人工在整理本图版页核对。
3. **物理拼合与实物缀合**：
   * 工具仅依据登记表描述标注 `FRAGMENT_PENDING_JOIN`；实物断茬拼接与茬口吻合度的实质核定，须以考古报告原图或博物馆实物对勘为准。
4. **版权与实物图像再利用**：
   * 本技能与数据台账仅用于科研索引与学术对勘；整理本正式图版与馆藏文物高清图像公开发布与商用，须另行获得文博机构与出版社授权。

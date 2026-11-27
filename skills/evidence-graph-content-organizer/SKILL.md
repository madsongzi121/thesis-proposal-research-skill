---
name: evidence-graph-content-organizer
description: 遗产证据图谱与历史内容组织技能。将出土实物、考古报告与多源文献组织为结构化证据图谱，解耦游戏机制映射（对齐 PC-09），严守纯文字定性分级与后台考据认识论。
metadata:
  short-description: 遗产证据图谱与历史内容组织技能
---

# 遗产证据图谱与历史内容组织技能 (evidence-graph-content-organizer)

本技能专为文化遗产研究、数字人文工程及展陈交互系统设计，提供将出土文物实物（简牍、器物、金石碑刻）、考古发掘报告、传世经典文献与多方考释论著组织为高保真、可追溯**证据知识图谱（Evidence Knowledge Graph）**的全链路规范。

本技能严格解耦游戏机制映射（对齐 PC-09 批判性准则），确立“后台考据认识论”与“多层审核防伪”机制，保障学术严肃性与数字转译的严密边界。

---

## 一、定位与触发原则

### 1. 触发条件 (When to use)
* 需要将复杂的出土文物资料、考古简报地层、学术异解进行结构化梳理，构建知识单元（KU）、原子主张（CLAIM）与多源文献出处链时。
* 需要对出土文献的材料数据与释文数据施加分层审核，防止机器 OCR 草稿或未核释文被下游系统误作为学术定论展示时。
* 需要对发掘初期的旧编号排除项（如清洗后排出的非木简杂项）建立客观台账，避免污染文物总数基线时。
* 用户明确提出需要将历史知识图谱转译为交互原型、展陈导览或探究式游戏，需要生成机制映射插件时。

### 2. 不触发条件 (When NOT to use)
* **纯抽象理论文献综述**：无具体出土实物或考古地层，仅讨论学科高层理论（应由 `literature-review-argument-synthesizer` 负责）。
* **基础出土文献编目与整理本采录**：初期的发掘台账清理与图版切图（应由 `archaeological-slip-extractor` 负责）。
* **未经用户要求的机制映射强套**：当用户仅需要历史资料整理与证据图谱时，**严禁强制启动机制映射（LM-GM）**。
* **自动化古文字释读断代**：不以自动化结构合法性替代历史学家的真实学术考证。

---

## 二、 真实研究流程复刻与能力边界简表

| 维度 | 内容说明 |
| :--- | :--- |
| **LLM 应实际开展的步骤** | 深度提炼史料证据的原子主张（CLAIM）与双向推论边界（`can_support` / `cannot_infer`）；客观并列存疑学术异解（DISPUTED）；组织高阶知识单元（KU）；辅助生成交互叙事转译草案。 |
| **脚本实际能力** | 校验图谱模式（Schema）合法性；排查悬空边与悬空来源；将数据表引用物化为显式拓扑图边；隔离未授权机制映射（`enable_game_mapping: false`）；强制拦截未核释文以定论展示；排查主观编造的浮点置信度。 |
| **需要外部数据库/人工证据** | 历史文献考据原典与古籍版本；考古发掘报告出土地层原档；古文字与文博领域人类专家终审学术背书（`HUMAN_DOMAIN_EXPERT_REQUIRED`）。 |
| **尚未验证效果** | `STRUCTURE_VALID` 仅代表模式自洽与引用闭环，不等于历史事实获得终极确证或学术争议已获消解；探究式展陈机制映射与观众心智模型的真实交互匹配度尚未经验实证。 |

---

## 三、 核心原则与批判性边界

1. **史学考据是后台认识论，绝非前台闯关游戏（案例策略与设计解耦）**：
   * 王国维“二重证据法”（源自1925年清华学校国学研究院讲义《古史新证·总论》：“吾辈生于今日，幸于纸上之材料外，更得地下之新材料... 一曰纸上之材料，二曰地下之新材料”）指导后台研究者比对出土物与文献记载的矛盾、发现历史记录的偏差。
   * **案例防异化红线**：在南越木简等学术与文献整理案例中，考据属于认知方法，严禁未经用户授权擅自做成让普通观众拿着手机在大屏前找茬对勘的闯关游戏。
   * **设计项目合法适用性**：默认关闭游戏映射（`enable_game_mapping: false`）是案例策略，防止对历史文献的轻浮娱乐化；但对于经授权的数字展陈交互、严肃历史科普游戏、探究式学习等设计项目，允许合法通过参数配置开启机制映射（`enable_game_mapping: true`），前提是机制层必须与历史证据层严格解耦、标注未验证状态且不得反向污染史学事实。
2. **纯文字定性证据分级，重点避免泛化禁令**：
   * 严禁在图谱或数据表中主观编造缺乏来源与语义定义的假浮点置信度（如无实测依据的 `confidence: 0.95`, `score: 88`）。
   * **合法数值例外**：禁止“伪造置信度”绝不等于全库禁止任何 `score` / `confidence` / `credibility` / `weight` 键。以下数值属性均属合法有效数据，校验器予以放行：
     1. 真实物理/化学测量（如木简器物实物重量 `weight: 14.5g`、尺寸、碳十四测年测定概率分布 `probability: 0.954` 与误差范围 `uncertainty: 30`）；
     2. 规范的专家评定量表（具备明确量规 `scale_rubric` / `rubric` 并附带文献出处或评定者署名）；
     3. 软件与图谱力导向布局拓扑权重（如可视化布局参数 `weight: 2.5`）；
     4. 具备引擎出处的算法工程元数据（如标明 OCR 识别引擎与机器草稿元数据）。
   * 证据强度基准采用文字定性档位（如直载、推定、存疑、证据不足），各项目可根据自身学科范式参数化配置自定义词表，严禁脚本写死固定值域。
3. **机制映射解耦且标注未验证 (PC-09)**：
   * 机制映射（LM-GM）仅作为可选扩展插件（配置 `enable_game_mapping: false` 默认关闭）。
   * 只有在用户显式要求时才生成机制映射，且生成条目必须显式标注 `design_status: DESIGN_PROPOSAL_NOT_VALIDATED`。
   * 剧情设定或探究任务含虚构成分时，必须标注 `DESIGN_FICTION` 并附带 `fiction_marker`，严禁充当史实证据支撑（`supports` 边拦截）。
4. **存疑异解并列呈现，STRUCTURE_VALID 与真伪独立**：
   * 当整理本、简报与考释论文存在分歧时（如“笞／答”、“秦子／泰子”），必须以 `DISPUTED` 存疑主张并列呈现，严禁由单一模型或编者私自拍定。
   * **拓扑与真伪解耦**：图谱中建立了边连接仅代表两者存在学术关联或出处链，不代表历史事实已达成绝对共识。图谱通过校验（`STRUCTURE_VALID` / `status == "PASS"`）仅代表数据模式自洽与引用闭环，与历史事实的客观真伪完全独立，绝不冒充历史论证的真理共识。
5. **字段引用不自动等于真实图边**：
   * 数据表中的 `slip_ids` 或 `support_ids` 字段引用是内部指针，图谱编译器必须显式物化为图边。严禁仅凭字段引用就宣称图谱已具备拓扑关系。
6. **审核状态分层防伪与带警示存疑展示**：
   * 区别实物材料核对与文字释文核对。例如在南越木简案例中，`material_review_status`（材料数据已核）绝对不等于释文已核；判断释文能否作为定论呈现必须严格读取 `text_review_status`。
   * **可展示带警示存疑材料与“作定论”严格区分**：未通过释文核验的机器识别草稿（`OCR_DRAFT`），若带有显式警示免责声明且未作定论（`preview_with_warning: true`, `is_conclusive: false`, `caution_disclaimer: "..."`），允许作为过程透明的学术草稿在展陈或下游系统中预览，记录于 `cautionary_previews` 台账；但严禁在无警示声明的情况下以 `serving` 定论形式输出冒充已核史实。
7. **不制造不存在图片使图漂亮**：
   * 原书图版未收录照片者必须标打 `IMAGE_MISSING_IN_PLATES`，严禁编造虚假图片路径。缺图是历史客观事实，不是工程缺陷。
8. **结构合法不等于论证真实，领域专家背书严禁降格**：
   * 工具只校验结构自洽与来源闭环；古文字通假、官职沿革等深层语义考证，工具显式标打 `REQUIRES_HUMAN_OR_AI_EXPERT_REVIEW` 并输出至独立台账。
   * **专家背书红线**：普通通用 AI 仅可作为辅助初读、文本线索检索或草稿初筛工具，绝对不能将通用 AI 的回答等同于人类古文字与历史学领域专家的权威学术背书。权威定论必须保留人类专家核验通道（`expert_tier: "HUMAN_DOMAIN_EXPERT_REQUIRED"`）。

---

## 三、输入与输出契约

### 1. 输入契约 (Input Contract)
* **实体基础表**：
  * `sources.jsonl`：文献来源题录（带出版年、ISBN/DOI、版权状态与本地路径）。
  * `slips.jsonl`：出土文物实物台账（三位简号、层位、尺寸、形制、图版号及 `text_review_status`）。
  * `readings.jsonl`：释文版本与异读考订（标识 `<slip_id>-<TAG>`，明确标示整理本、简报或论文出处）。
  * `excluded_old_numbers.jsonl`：清洗排除的非简旧编号清单（`EXCL:###`）。
* **考证主张与单元表**：
  * `claims.jsonl`：结构化原子主张（含 `claim_identity`, `verification_level`, `serving_status`, `direct_wording`, `can_support`, `cannot_infer`）。
  * `knowledge_units.jsonl`：知识单元聚合条目（含 `knowledge_id`, `short_claim`, `source_ids`, `slip_ids`, `excluded_ids`, `epistemic_status`）。
* **配置参数**：
  * `enable_game_mapping`（布尔值，默认 `False`）。
  * 可选项目定制 schema 配置（字段名映射、定性词表映射）。

### 2. 输出契约 (Output Contract)
* **结构化证据图谱 (`graph.v1.json`)**：
  * 强类型节点集：`SLIP:*`, `SRC:*`, `READING:*`, `CLAIM:*`, `KU:*`, `EXCL:*`（及可选 `LM:*`, `GM:*`, `TASK:*`）。
  * 显式有向边集：`registered_in`, `has_reading`, `interpreted_as`, `supports`, `contests`（及可选 `requires_LM`, `realized_by_GM`, `part_of_task`）。
* **多端分流交接数据包**：
  * **学术综述交接包**：全量已核事实主张、并列异解账本、完整学术引文链。
  * **展陈展示交接包**：严格限定 `serving_status == serving` 且 `text_review_status` 合格节点，草稿释文强制带免责角标。
  * **机制设计交接包**：带 `DESIGN_PROPOSAL_NOT_VALIDATED` 的机制映射表与认知任务卡。
* **图谱质量与一致性报告 (`validation_report.json`)**：
  * 覆盖率统计、有效证据计数、发现缺陷列表与待人工/AI核验语义台账。

---

## 四、执行工作流 (Standard Workflow)

```mermaid
flowchart TD
    Step1["步骤 1: 确定数据基线与排除表<br/>(核定出土总数，隔离非简旧编号 EXCL:###)"]
    Step2["步骤 2: 提炼原子主张与双向推论边界<br/>(确定 direct_wording, can_support, cannot_infer)"]
    Step3["步骤 3: 知识单元聚类与显式图边物化<br/>(并列 DISPUTED 存疑异解，杜绝单纯字段引用)"]
    Step4{"步骤 4: 是否用户显式要求游戏化？"}
    Step4_No["保持机制映射关闭 (默认)<br/>输出纯粹历史证据图谱"]
    Step4_Yes["生成可选机制插件<br/>强制标注 DESIGN_PROPOSAL_NOT_VALIDATED"]
    Step5["步骤 5: 执行模式一致性与展示资格硬校验<br/>(运行 scripts/validate_kg_schema.py)"]
    Step6["步骤 6: 语义核验交接与多端分流导出<br/>(交付学术综述、展陈大屏、交互设计)"]

    Step1 --> Step2 --> Step3 --> Step4
    Step4 -- "否 (默认)" --> Step4_No --> Step5
    Step4 -- "是 (显式开启)" --> Step4_Yes --> Step5
    Step5 --> Step6
```

### 步骤 1：确定数据基线与排除表
1. 核验出土实物基线总数（由实际登记表行数决定，不被最大发掘编号迷惑）。
2. 将发掘初期存在但清洗后剔除的杂项编号（如木块、木片）独立登记为 `EXCL:###`，记录在 `excluded_old_numbers.jsonl` 中。
3. 知识单元引用排除项时，必须填入 `excluded_ids`，**严禁填入 `slip_ids`**。

### 步骤 2：提炼结构化原子主张
1. 对每处核心史料提炼 `CLAIM:C###`。
2. 明确主张身份（`claim_identity`）：`DIRECT_RECORD` / `EDITOR_INTERPRETATION` / `SCHOLARLY_INFERENCE` / `DISPUTED` / `INSUFFICIENT`。
3. 严格界定双向边界：
   * `can_support`：本史料确凿能证明到哪一步。
   * `cannot_infer`：本史料推导不出什么，防止过度引申（如“发现枣树名签不能推出宫苑年产量”）。
4. 分列 `supporting_ids`（独立旁证）与 `same_origin_ids`（同源转引），两者交集必须为空。

### 步骤 3：知识单元聚类与显式边物化
1. 围绕核心历史问题组织 `KU:K###`。
2. 当学界对某一字词或史实存在不同解读时，并列引用多条主张，将 KU 的 `epistemic_status` 设为 `DISPUTED`，不搞一言堂。
3. 在图谱编译过程中，将数据表内的引用关系在 `edges` 数组中物化为显式边（如 `KU -> SLIP` 建立 `interpreted_as` 或 `supports` 边）。

### 步骤 4：机制映射可选控制与隔离
1. 检查配置项 `enable_game_mapping`。
2. 若为 `False`（默认），不生成任何 `LM:*`, `GM:*`, `TASK:*` 节点；若输入中意外包含机制条目，校验器将报错拦截（`FORCED_GAMIFICATION_PROHIBITED`）。
3. 若用户显式开启机制映射，生成的条目必须：
   * 具备真实认知目标与玩家动作；
   * 标注 `design_status: DESIGN_PROPOSAL_NOT_VALIDATED`；
   * 引用角色必须为 `ref_role: DERIVATION`，严禁充当史学事实支撑。

### 步骤 5：执行图谱一致性与展示资格校验
运行通用校验工具 `validate_kg_schema.py`，排查以下硬性故障：
* 悬空边（`DANGLING_EDGE_NODE`）与悬空来源（`DANGLING_SOURCE`）；
* 未处理的冲突主张（`CONFLICTING_CLAIM_UNHANDLED`）；
* 假图片与丢失图片（`MISSING_IMAGE_ASSET`）；
* 未核释文冒充事实展示（`UNREVIEWED_TEXT_SERVING_VIOLATION`）；
* 设计虚构冒充史实（`DESIGN_FICTION_MASQUERADE`）；
* 仅有字段引用而缺少图边（`FIELD_REF_WITHOUT_GRAPH_EDGE`）；
* 排除旧编号混入木简清单（`EXCLUDED_ID_LEAK`）；
* 违规出现的数值型置信度（`NUMERIC_CONFIDENCE_FORBIDDEN`）。

### 步骤 6：语义核验交接与多端分流输出
1. 校验器对超出机器判断范围的古文字异读、相对层位断代争议输出 `REQUIRES_HUMAN_OR_AI_EXPERT_REVIEW` 留痕账本。
2. 根据下游需求分别导出学术综述包、展陈大屏包与机制设计包。

---

## 五、校验工具调用指南 (Tool Reference)

工具脚本位于 `scripts/validate_kg_schema.py`。

### 1. 命令行调用
```bash
# 模式 A: 校验编译后的图谱 JSON (默认机制映射关闭)
python3 scripts/validate_kg_schema.py \
  --graph-json path/to/graph.v1.json \
  --output path/to/report.json

# 模式 B: 校验分表 JSONL 目录并验证图像素材物理存在
python3 scripts/validate_kg_schema.py \
  --tables-dir path/to/tables/ \
  --assets-dir path/to/public/slips/ \
  --output path/to/report.json

# 模式 C: 显式开启机制映射检查
python3 scripts/validate_kg_schema.py \
  --graph-json path/to/graph.v1.json \
  --enable-game-mapping
```

### 2. Python 模块调用
```python
from scripts.validate_kg_schema import EvidenceGraphValidator

validator = EvidenceGraphValidator(
    config={"enable_game_mapping": False},
    assets_base_dir="/path/to/assets"
)
report = validator.validate_dataset(data)

if report["status"] == "PASS":
    print(f"结构校验通过 (STRUCTURE_VALID)！合规证据节点数: {report['structurally_compliant_evidence_count']}")
    print(f"认识论提示: {report['epistemic_disclaimer']}")
else:
    print(f"校验未通过，发现问题数: {report['findings_count']}")
    for v in report["violations"]:
        print(f"[{v['code']}] {v['message']}")
```

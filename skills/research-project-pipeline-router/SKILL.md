---
name: research-project-pipeline-router
description: 研究项目全流程阶段调度与交接治理技能。串联人文学科与数字人文12大核心专业模块，提供基于目标Profile与自然语言诉求的轻量阶段路由、阶段准入与交付契约校验、多模块并发与自适应调度、证据四分法审计及分级容差放行治理。
metadata:
  short-description: 研究项目全流程阶段调度与交接治理技能
---

## 知网共享配件接入（2026-11-27）

S03 在线知网检索与可选全文获取委托共享配件。handoff.json 随交接保存，S03 处理派生 RIS。S04/S05/S06 不把题录或 CR 缺失伪装成完整全文证据。

先读 [统一调用与证据交接说明](../../shared/cnki-workflow.md)，按用户实际请求决定检索、全文或直接分析已有文献。



# 毕设开题研究skill / Thesis Proposal Research Skill (`thesis-proposal-research-skill` · S12 路由总控 `research-project-pipeline-router`)

## 一、 技能定位与核心价值

本技能是串联人文学科考据、文献计量、学术史谱系、综述论证、跨屏交互叙事与工程文档交付等 11 大专业技能的**总流程路由与阶段交接契约管理器 (Master Pipeline Router & Handoff Governor)**。

通过目标导向的 DAG 调度与契约校验，本技能解决复杂学术工程中的“阶段断层”、“数据失真”、“虚假全自动”与“教条化卡死”等治理痛点。坚决摒弃生硬的 Merkle 链与僵化单一的状态机，推行**务实的分级容差放行与证据真实性治理**。

> [!IMPORTANT]
> **真实工程可用性与非大模型运行器声明**：
> 1. **客观求实原则**：在全流程 12 大标准化模块中，前序部分模块仍在建设中，**缺失及建设中模块如实标为“待验收”，严禁杜撰或伪造为已完工**。详见后文逐阶段模块状态表。
> 2. **规划建议定性**：本技能为阶段路由与交接治理规划建议器，仅负责计算 DAG 依赖、核查门禁与验证交付物契约；**本系统不具备且严禁谎称能够自动调度或直接运行外部大模型或真实子智能体**。各阶段学术创新与实际执行由研究人员或相应专业脚本协同完成。
> 3. **测试实验模型与生产引擎界限**：Cycle4 的 `ExtendedRoutingConflictArbitrator` 与 Cycle5 的 `NegativeScenarioResilienceEngineCycle5` 均定义在测试文件内部，属于实验测试夹具与消歧演练模型，其测试通过不能等同于生产调度器已全量实现，报告中严禁将测试模型通过宣称为生产引擎已修复，亦不宣称实验数据全部为人类用户实测。

---

## 二、 真实研究流程复刻与能力边界简表

| 维度 | 内容说明 |
| :--- | :--- |
| **LLM 应实际开展的步骤** | 深入理解人类研究者的个性化目标 Profile（如“只修改一句”、“不做HTML”）；解析自然语言模糊诉求；灵活规划按需裁剪的定制化阶段任务链（绝不机械强制 12 阶段流水线）；处理非结构化学术交接争议。 |
| **脚本实际能力** | 计算 12 大标准化技能模块的 DAG 拓扑依赖；校验阶段输入输出交付物文件与哈希契约；执行分级容差放行仲裁；输出结构化路由决策（JSON）与交接凭单（Markdown）。 |
| **需要外部数据库/人工证据** | 人类研究者的明确研究意图与真实文件系统工件；目标环境的物理路径与实际依赖。 |
| **尚未验证效果** | 测试线中的扩展仲裁引擎属于测试文件内实验固件，不代表生产调度器已具备全自主大模型运行时代理能力；全流程在真实人类学术团队中的长期协同效率尚未经验验证。 |

---

## 三、 12大模块全链路协同与可用性状态表

本工作流涵盖 5 大演进阶段共 12 个模块，各模块通过标准文件接口解耦传递：

```mermaid
flowchart TD
    subgraph P1["Stage 1: 规范逆向与结构契约"]
        S01["S01: thesis-spec-deconstructor<br/>[AVAILABLE] 模板逆向与规范解构"]
    end

    subgraph P2["Stage 2: 一手史料采录与知识图谱"]
        S02["S02: archaeological-slip-extractor<br/>[AVAILABLE] 出土文献整理本核定采录"]
        S07["S07: evidence-graph-content-organizer<br/>[IN_PROGRESS 待验收] 遗产证据图谱"]
        S02 --> S07
    end

    subgraph P3["Stage 3: 多源文献检索、计量与学术史论证"]
        S03["S03: bibliographic-retrieval-converter<br/>[AVAILABLE] 文献检索格式转换与清洗"]
        S04["S04: bibliometric-graph-auditor<br/>[AVAILABLE] 计量图谱生成与防伪审计"]
        S05["S05: historiographical-genealogy-mapper<br/>[AVAILABLE] 学术史谱系长轴构建"]
        S06["S06: literature-review-argument-synthesizer<br/>[AVAILABLE] 综述学术史综合与开题论证"]
        
        S03 --> S04 & S05
        S04 & S05 --> S06
    end

    subgraph P4["Stage 4: 跨屏叙事与交互转译 (可选分支)"]
        S10["S10: cross-screen-narrative-designer<br/>[AVAILABLE] 跨屏情境工具设计"]
        S07 -.->|"有展陈/交互需求时"| S10
    end

    subgraph P5["Stage 5: 论文工程修订与多模态交付"]
        S08["S08: academic-citation-verifier<br/>[IN_PROGRESS 待验收] 句级引文核验"]
        S09["S09: ooxml-track-annotator<br/>[AVAILABLE] OOXML保护性修订与批注"]
        S11["S11: academic-deck-html-builder<br/>[PLANNED 待验收] 学术汇报离线HTML系统"]
        S12["S12: research-project-pipeline-router<br/>[AVAILABLE] 全流程阶段路由与交接治理 (总控)"]
        
        S01 --> S06 & S09
        S06 --> S08 --> S09
        S06 --> S11
        S10 -.-> S11
    end

    S12 -.-> P1 & P2 & P3 & P4 & P5
```

### 逐阶段模块可用性、依赖与真实脚本接口速查

| 阶段 | 模块标识符 | 真实核心脚本 | 当前可用性 | 标准交付物 | 兼容别名映射 |
|:---|:---|:---|:---|:---|:---|
| **S01** | [thesis-spec-deconstructor](../thesis-spec-deconstructor/SKILL.md) | `docx_structure_extractor.py` | **AVAILABLE** | `spec_schema.json`, `spec_framework.md` | `output_spec.json`, `output_spec.md` |
| **S02** | [archaeological-slip-extractor](../archaeological-slip-extractor/SKILL.md) | `catalog_cleaner.py` | **AVAILABLE** | `clean_slips.jsonl`, `excluded_slips.jsonl` | `slips_catalog.jsonl`, `mirrors_catalog.jsonl` |
| **S03** | [bibliographic-retrieval-converter](../bibliographic-retrieval-converter/SKILL.md) | `convert_and_clean_records.py` | **AVAILABLE** | `converted_records.txt`, `prisma_flow_log.json` | `converted_wos.txt`, `metadata_snapshot.json` |
| **S04** | [bibliometric-graph-auditor](../bibliometric-graph-auditor/SKILL.md) | `validate_citespace_metrics.py` | **AVAILABLE** | `network_graph.png`, `metric_audit_report.md` | `audit_report.json`, `cooccurrence_matrix.csv` |
| **S05** | [historiographical-genealogy-mapper](../historiographical-genealogy-mapper/SKILL.md) | `check_historiography_assertions.py` | **AVAILABLE** | `stratified_timeline.html`, `genealogy_critique.md` | `timeline.html`, `assertion_audit_report.md` |
| **S06** | [literature-review-argument-synthesizer](../literature-review-argument-synthesizer/SKILL.md) | `synthesize_review_arguments.py` | **AVAILABLE** | `synthesized_review.md`, `argument_matrix.json` | `review_outline.md`, `review_audit_report.json` |
| **S07** | `evidence-graph-content-organizer` | `validate_kg_schema.py` | **IN_PROGRESS (待验收)** | `knowledge_units.jsonl`, `evidence_ledger.json` | `report.json`, `kg_validation_report.json` |
| **S08** | `academic-citation-verifier` | `clean_gbt7714_references.py` | **IN_PROGRESS (待验收)** | `citation_verification.json`, `corrigenda.md` | `audit_result.json`, `url_connectivity_log.json` |
| **S09** | [ooxml-track-annotator](../ooxml-track-annotator/SKILL.md) | `docx_track_annotator.py` | **AVAILABLE** | `annotated_manuscript.docx`, `revisions_audit.json` | `revisions_audit`, 原生批注台账 JSON |
| **S10** | [cross-screen-narrative-designer](../cross-screen-narrative-designer/SKILL.md) | `evaluate_interaction_specs.py` | **AVAILABLE** | `dual_screen_architecture.md`, `storyboard_spec.md` | `tool_state_machine.json`, `contract.json` |
| **S11** | `academic-deck-html-builder` | `verify_html_delivery.py` | **PLANNED (待验收)** | `index.html`, `start_presentation.sh` | `start_deck.py`, `multimodal_audit_report.json` |
| **S12** | `research-project-pipeline-router` | `pipeline_router.py` | **AVAILABLE** | `routing_decision.json`, `handoff_audit_report.md` | 路由决策 JSON, 分级放行凭单 |

---

## 三、 12 种典型研究请求智能路由策略 (Request-driven Routing)

系统内置 `UserRequestAnalyzer`，支持解析 12 种典型自然语言诉求，拒绝机械绑定 12 步流水线：

```mermaid
flowchart TD
    Req["人类用户研究诉求输入"] --> Analyzer{"意图解析与原型识别"}

    Analyzer -->|"只一句修改"| R01["S09: 定向单句修订与批注<br/>(跳过前置排版逆向与文献计量)"]
    Analyzer -->|"历史脉络不做设计"| R02["S01→S03→S05→S06→S08→S09<br/>(跳过S10跨屏与S11演示)"]
    Analyzer -->|"不做HTML"| R03["多模态文档与PPT交付<br/>(裁剪S11，缺HTML不报错)"]
    Analyzer -->|"原章保护"| R04["S09 受保护章节锁定<br/>(Opaque哈希比对，禁止语义改写)"]
    Analyzer -->|"仅摘要"| R05["S06/S08 摘要级质性论证<br/>(豁免全文强制准入，留痕四分法)"]
    Analyzer -->|"已有课题续做"| R06["断点哈希校验与接续执行<br/>(跳过已验收模块，定位断点推进)"]
    Analyzer -->|"单独文献检索"| R07["S03 独立文献检索转换与去重<br/>(单点解耦任务)"]
    Analyzer -->|"不要量表"| R08["纯质性学术史梳理<br/>(跳过S04，S06自适应直连S05)"]
    Analyzer -->|"来源不足留白"| R09["缺页码与残损史料诚实待核<br/>(标注[待核原文]，合规放行)"]
    Analyzer -->|"权限验证码人工回接"| R10["受控网络会话暂停与CLI恢复<br/>(原断点无缝接续，防WAF封禁)"]
    Analyzer -->|"期刊与网页参考不同"| R11["GB/T 7714 [J] vs [EB/OL]<br/>(网页无页码合规放行)"]
    Analyzer -->|"完整毕业设计"| R12["Stage 1 至 Stage 5 全量12模块<br/>(DAG并行分组与级联演进)"]
```

### 12 种典型请求特征与跳过项客观归因表

1. **只一句修改 (REQ-01)**：单句微调或错别字修正，仅调度 S09 保护性批注，跳过 S01-S08 与 S10-S12，不阻断低风险轻量级工作。
2. **历史脉络不做设计 (REQ-02)**：专注学术史演进长轴与流派考辨，跳过 S10 跨屏交互与 S11 演示系统，关闭案例机制（无 LM-GM 游戏对勘）。
3. **不做HTML (REQ-03)**：用户明确要求提交 DOCX/PPTX/PNG 文档切图成果，裁剪 S11，交付物核验时不检查 `index.html`。
4. **原章保护 (REQ-04)**：导师已签字章节（如开题综述）必须锁定，调度 S09 执行底层 Opaque 字节一致性核验，严禁语义解析与重写。
5. **仅摘要 (REQ-05)**：商业数据库仅有题录和文摘，合规降级为摘要级质性论证，准入检查时豁免 `fulltext_pdf` 物理文件强制存在性。
6. **已有课题续做 (REQ-06)**：读取既有 manifest 记录，校验物理文件存在与 SHA-256，精确定位未完成的第一阶段接续执行，避免重复计算。
7. **单独文献检索 (REQ-07)**：仅执行题录格式转换与 PRISMA 查重，调度 S03 独立就绪，无前置依赖。
8. **不要量表 (REQ-08)**：纯质性人文学科研究，裁剪 S04 计量图谱，S06 自适应调整依赖为仅直连 S05，豁免计量审计报告输入。
9. **来源不足留白 (REQ-09)**：史料残损或文献缺页码如实标注 `[待核原文]` 或网络首发，作为诚实留白予以合规放行，严禁大模型编造假数据。
10. **权限验证码人工回接 (REQ-10)**：反爬验证码与统一身份认证拦截时在原会话暂存断点，通过 `resume-session` CLI 命令人工回接恢复，设置最大重试上限（<= 3 次）。
11. **期刊与网页参考不同 (REQ-11)**：识别 GB/T 7714 载体类型，电子文献 `[EB/OL]` 以 URL 与引用日期为核心，不得误判为缺失起止页码。
12. **完整毕业设计 (REQ-12)**：重大全生命周期课题，计算并发执行组（`[S01, S02, S03]`），全阶段级联演进与交付治理。

---

## 四、 核心原则与批判性边界 (Core Invariants)

1. **目标导向动态路由，按需组合（拒绝全量绑定）**：
   - 并非所有课题都必须跑满全部 12 个模块；
   - 支持根据 Profile 或自然语言请求动态剪裁最小必要 DAG；
   - 允许独立模块并发执行；上游受阻时优先推进无依赖分支。
2. **工作空间安全守护边界 (Workspace Security Guard)**：
   - **唯一可写根**：所有修改必须严格限制在当前工作空间内，严禁向外部只读源项目或上级目录写入；
   - **源项目只读不等于目录不准读**：分析外部参考材料时，读取权限被完全放行，严禁因过度防御将只读理解为“全目录不可读”；
   - **机密凭据绝对禁读**：严禁读取 `.env`、SSH 密钥、网关 state 或云端凭据；
   - **受保护章节保全**：允许读取底层 ZIP/XML 进行 Opaque 比对，严禁对其进行语义重述或未经批准的篡改。
3. **务实分级放行，非机械化一刀切 (PC-12 准则)**：
   - **HTML 未验收不否认整个已完工项目**：当多模态主体资产（DOCX、PPTX、PNG）达标，仅缺前端静态入口 `index.html` 时，签发 `PARTIAL_ACCEPTED`，主体放行，Web 模块标记 `PARTIAL_PENDING` 并附定向补正指引；
   - **控制台容差硬底线**：以 **0 Uncaught Errors** 为验收底线；对第三方字体、CSS 前缀等无害 Warning 予以技术放行，拒绝脱离工程现实的苛求。
4. **引文真实性与著录防伪审计 (PC-11 准则)**：
   - 严禁将 DOI 误填入起止页码项（触发 `DOI_AS_PAGE_VIOLATION`）；
   - 传统期刊缺页必须显式标注 `[待核原文]`；电子文献 `[EB/OL]` 依规范豁免页码要求；
   - 网络探测遇到 HTTP 403/429 标记为 WAF 拦截并保留元数据，坚决不误判为假文献或建议删除。
5. **四分法客观证据分流 (PC-02 准则)**：
   - `[1] 事实内容 (FACT_CONTENT)`：物理路径存在、字节 > 0、SHA-256 匹配；
   - `[2] 历史运行记录 (HISTORICAL_RECORD)`：引述历史报告，注明时间修饰，不冒充现场实测；
   - `[3] 本轮实测 (LIVE_TEST)`：当前会话现场命令执行与断言通过；
   - `[4] 未验收 (UNACCEPTED)`：局部待补齐或待人工复核项；
   - 严禁个人真实邮箱明文入库；严禁以小样本抽检（如 50 篇）直接推论总体 100%（杜绝虚假统计外推）。

---

## 五、 快速上手与 CLI 调用指南

核心调度引擎位于：`scripts/pipeline_router.py`，采用 Python 原生标准库开发，无外部依赖。

### 常用命令一览

```bash
# 1. 自然语言研究请求智能规划（解析意图、推荐DAG、输出跳过项与脚手架Manifest）
python3 scripts/pipeline_router.py plan-request \
  --request "论文正文第5页建窑兔毫盏年代错别字微调，要求带批注修订，不要跑整套流程"

# 2. 依据课题 manifest.json 解析 DAG，计算就绪阶段与并发执行计划
python3 scripts/pipeline_router.py route \
  --manifest "path/to/pipeline_manifest.json"

# 3. 阶段准入核查（检查前序依赖、必需输入文件、权限隔离与网络断点）
python3 scripts/pipeline_router.py check-admission \
  --manifest "path/to/pipeline_manifest.json" \
  --stage "S06"

# 4. 交付物契约与分级放行核验（检查文件物理落盘、SHA-256、引文/保护区不变量）
python3 scripts/pipeline_router.py check-handoff \
  --manifest "path/to/pipeline_manifest.json" \
  --stage "S09"

# 5. 会话人工回接恢复（处理验证码/校园网认证后一键恢复挂起会话）
python3 scripts/pipeline_router.py resume-session \
  --manifest "path/to/pipeline_manifest.json" \
  --stage "S03" \
  --note "人工已在真实浏览器完成图形验证码识别"

# 6. 证据账本四分法合规与脱敏审计
python3 scripts/pipeline_router.py audit-evidence \
  --evidence-file "path/to/evidence_ledger.json"

# 7. 为全新研究课题生成脚手架清单 (Manifest)
python3 scripts/pipeline_router.py init-manifest \
  --output "path/to/new_manifest.json" \
  --project-id "tang_song_tea_culture_2026" \
  --project-name "唐宋茶道茶具演进与跨模态数字展陈" \
  --profile "empirical_history"
```

### 8. 可移植快速开始与教学合成数据纵切示例 (Portable Quickstart)

为解决分发包仅含 `skills/` 而脱离开发机 `tests/` 夹具的问题，本技能提供了自包含的脱敏教学数据生成器与跨阶段纵切实操示例：
- **快速开始完整实操说明**：[examples/quickstart/README.md](examples/quickstart/README.md)
- **教学合成数据生成器**：`python3 examples/quickstart/generate_synthetic_data.py --output-dir fixtures`
- **一键端到端纵切执行**：`python3 examples/quickstart/run_quickstart.py --clean`

---

## 六、 阶段交接契约与详细规范文档索引

详细的各阶段交付物接口定义、前后阶段数据传递契约、以及具体字段格式核对清单，请参阅：
- [handoff_spec.md](references/handoff_spec.md)：包含 12 阶段完整交付物定义、容差规则、12 种请求处理指引与分级放行判定表。
- [examples/quickstart/README.md](examples/quickstart/README.md)：可移植快速开始使用说明、明确合成教学数据规范与纵切执行指南。

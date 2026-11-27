#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
pipeline_router.py
==================
研究项目全流程阶段调度与交接治理技能 (research-project-pipeline-router)
核心调度、请求规划与交接契约轻量校验引擎

【核心职责】
1. 模块协同路由：依据课题目标 Profile 或自然语言请求动态计算最小必要 DAG，识别独立并发机会与阻断降级策略；
2. 阶段准入核对 (Admission)：依赖满足性、物理文件存在性、指令权限隔离 (防 Prompt 注入)、用户授权查验与网络登录会话断点状态；
3. 交付物契约校验 (Handoff)：文件存在性与 SHA-256、分级容差放行 (Web缺入口不否定整体验收、控制台0未捕获异常)、
   句级引文双向锚定、期刊与网页参考差异化合规、来源不足诚实留白、Word受保护章节 Opaque 保全；
4. 证据四分法审计 (Evidence Tier Audit)：严格区分事实内容、旧运行记录、本轮实测与未验收，拦截个人信息泄露与虚假统计外推；
5. 工作空间安全边界守护 (Security Guard)：唯一可写根管控、源项目只读与读取授权保护、Word保护区非语义读取保全；
6. 规划建议与断点恢复：支持自然语言请求智能解析、跳过项诚实归因、已有课题断点续做与权限验证码人工回接。

【重要声明】
本模块为工作流阶段路由与交接治理规划建议器，仅负责计算 DAG 依赖、核查准入门禁与验证交付物契约；
本系统不具备且严禁谎称能够自动调度或直接运行任何外部大模型或真实子智能体。
"""

import os
import sys
import json
import re
import hashlib
import argparse
from typing import Dict, List, Any, Optional, Tuple, Set
from dataclasses import dataclass, field, asdict
from enum import Enum


# ==============================================================================
# 零、 核心元数据与非大模型运行器声明 (Critical Invariant Declaration)
# ==============================================================================

DISCLAIMER_NOTICE = {
    "is_autonomous_ai_execution_engine": False,
    "system_role": "Master Pipeline Router & Handoff Governor (Workflow Plan Advisor)",
    "statement": (
        "【重要声明】本模块为工作流阶段路由与交接治理规划建议器，仅负责计算 DAG 依赖、"
        "核查准入门禁与验证交付物契约；本系统不具备且严禁谎称能够自动调度或直接运行任何外部大模型或真实子智能体。"
        "各阶段学术分析与研究任务需由研究人员或相应专业脚本协同完成。"
    )
}


# ==============================================================================
# 一、 基础枚举与模块注册表
# ==============================================================================

class StageID(str, Enum):
    S01 = "S01"  # thesis-spec-deconstructor
    S02 = "S02"  # archaeological-slip-extractor
    S03 = "S03"  # bibliographic-retrieval-converter
    S04 = "S04"  # bibliometric-graph-auditor
    S05 = "S05"  # historiographical-genealogy-mapper
    S06 = "S06"  # literature-review-argument-synthesizer
    S07 = "S07"  # evidence-graph-content-organizer
    S08 = "S08"  # academic-citation-verifier
    S09 = "S09"  # ooxml-track-annotator
    S10 = "S10"  # cross-screen-narrative-designer
    S11 = "S11"  # academic-deck-html-builder
    S12 = "S12"  # research-project-pipeline-router


class SkillStatus(str, Enum):
    AVAILABLE = "AVAILABLE"        # 已完成且通过测试验收
    IN_PROGRESS = "IN_PROGRESS"    # 建设中 / 待验收（如实标注，不杜撰完成）
    PLANNED = "PLANNED"            # 规划中 / 待验收


class StageStatus(str, Enum):
    NOT_STARTED = "not_started"
    IN_PROGRESS = "in_progress"
    BLOCKED = "blocked"
    NEEDS_SOURCE = "needs_source"
    NEEDS_SECOND_CHECK = "needs_second_check"
    PARTIAL_PENDING = "partial_pending"    # 局部待补齐，非致命缺陷
    PARTIAL_ACCEPTED = "partial_accepted"  # 核心通过，附带局部待正清单
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    PAUSED_FOR_USER_ACTION = "paused_for_user_action"  # 挂起等待验证码/学校统一认证


class EvidenceTier(str, Enum):
    FACT_CONTENT = "FACT_CONTENT"          # [1] 物理文件存在、字节大小、SHA-256
    HISTORICAL_RECORD = "HISTORICAL_RECORD"# [2] 旧运行记录、历史JSON说明
    LIVE_TEST = "LIVE_TEST"                # [3] 本轮实测、实时脚本断言通过
    UNACCEPTED = "UNACCEPTED"              # [4] 未验收、待补齐、局部待测


class RouteProfile(str, Enum):
    EMPIRICAL_HISTORY = "empirical_history"        # 出土文献/一手史料考据
    BIBLIOMETRIC_REVIEW = "bibliometric_review"    # 文献计量与学术史综述
    INTERACTIVE_NARRATIVE = "interactive_narrative"# 数字遗产活化与跨屏交互
    RAPID_THESIS_REVISION = "rapid_thesis_revision"# 论文快速格式与批注修订
    FULL_SPECTRUM = "full_spectrum"                # 12模块全流程协同
    CUSTOM = "custom"                              # 自定义活跃阶段


@dataclass
class ModuleDefinition:
    stage_id: StageID
    skill_name: str
    display_title: str
    phase_number: int
    dependencies: List[StageID]
    engineering_status: SkillStatus
    primary_inputs: List[str]
    primary_outputs: List[str]
    compatible_output_aliases: List[str] = field(default_factory=list)
    description: str = ""


MODULE_REGISTRY: Dict[StageID, ModuleDefinition] = {
    StageID.S01: ModuleDefinition(
        stage_id=StageID.S01,
        skill_name="thesis-spec-deconstructor",
        display_title="学术模板逆向与排版规范解构技能",
        phase_number=1,
        dependencies=[],
        engineering_status=SkillStatus.AVAILABLE,
        primary_inputs=["reference_template.docx"],
        primary_outputs=["spec_schema.json", "spec_framework.md"],
        compatible_output_aliases=["spec_schema", "spec_framework", "output_spec.json", "output_spec.md"],
        description="逆向解构开题报告与论文样式继承、版面几何与表单大纲"
    ),
    StageID.S02: ModuleDefinition(
        stage_id=StageID.S02,
        skill_name="archaeological-slip-extractor",
        display_title="出土文献与简牍整理本核定采录技能",
        phase_number=2,
        dependencies=[],
        engineering_status=SkillStatus.AVAILABLE,
        primary_inputs=["slips_ocr_text_or_pdf"],
        primary_outputs=["clean_slips.jsonl", "excluded_slips.jsonl", "catalog_audit_report.json"],
        compatible_output_aliases=["slips_catalog.jsonl", "excluded_entities.jsonl", "plate_alignment.json", "mirrors_catalog.jsonl"],
        description="出土文献整理本核定采录、排除项隔离与图版对齐"
    ),
    StageID.S03: ModuleDefinition(
        stage_id=StageID.S03,
        skill_name="bibliographic-retrieval-converter",
        display_title="文献检索导出、格式转换与清洗去重技能",
        phase_number=3,
        dependencies=[],
        engineering_status=SkillStatus.AVAILABLE,
        primary_inputs=["raw_export_records", "search_timestamp"],
        primary_outputs=["converted_records.txt", "prisma_flow_log.json", "metadata_snapshot.json"],
        compatible_output_aliases=["converted_wos.txt", "export.ris", "dedup_audit_log.json"],
        description="跨数据库检索导出、格式双向转换、CR真实性保真与去重"
    ),
    StageID.S04: ModuleDefinition(
        stage_id=StageID.S04,
        skill_name="bibliometric-graph-auditor",
        display_title="文献计量图谱生成与学术防伪审计技能",
        phase_number=3,
        dependencies=[StageID.S03],
        engineering_status=SkillStatus.AVAILABLE,
        primary_inputs=["converted_records.txt"],
        primary_outputs=["network_graph.png", "cooccurrence_matrix.csv", "metric_audit_report.md"],
        compatible_output_aliases=["audit_report.json", "metrics_report.md"],
        description="CiteSpace/VOSviewer 知识图谱生成与学术指标防伪审计"
    ),
    StageID.S05: ModuleDefinition(
        stage_id=StageID.S05,
        skill_name="historiographical-genealogy-mapper",
        display_title="学术史理论谱系与演进长轴构建技能",
        phase_number=3,
        dependencies=[StageID.S03],
        engineering_status=SkillStatus.AVAILABLE,
        primary_inputs=["converted_records.txt", "debates_chronology.json"],
        primary_outputs=["stratified_timeline.html", "genealogy_critique.md"],
        compatible_output_aliases=["timeline.html", "assertion_audit_report.md"],
        description="人文学科理论演进多轨解耦长轴与流派考辨说明"
    ),
    StageID.S06: ModuleDefinition(
        stage_id=StageID.S06,
        skill_name="literature-review-argument-synthesizer",
        display_title="文献综述学术史综合与开题论证衔接技能",
        phase_number=3,
        dependencies=[StageID.S04, StageID.S05],
        engineering_status=SkillStatus.AVAILABLE,
        primary_inputs=["metric_audit_report.md", "genealogy_critique.md", "research_gap_intent.json"],
        primary_outputs=["synthesized_review.md", "argument_matrix.json", "figure_mappings.json"],
        compatible_output_aliases=["review_outline.md", "review_audit_report.json"],
        description="质性学术史综述综合、提炼研究缺口并衔接开题论证"
    ),
    StageID.S07: ModuleDefinition(
        stage_id=StageID.S07,
        skill_name="evidence-graph-content-organizer",
        display_title="遗产证据图谱与历史内容组织技能",
        phase_number=2,
        dependencies=[StageID.S02],
        engineering_status=SkillStatus.IN_PROGRESS,  # 待验收
        primary_inputs=["clean_slips.jsonl", "interpretive_annotations.json"],
        primary_outputs=["knowledge_units.jsonl", "evidence_ledger.json", "optional_lm_gm_mapping.json"],
        compatible_output_aliases=["report.json", "kg_validation_report.json"],
        description="多源史料知识单元抽取、证据强度分级与内容组织 (待验收)"
    ),
    StageID.S08: ModuleDefinition(
        stage_id=StageID.S08,
        skill_name="academic-citation-verifier",
        display_title="逐句引文与网络/DOI真实性核验技能",
        phase_number=5,
        dependencies=[],  # 可在文稿形成后直接启动
        engineering_status=SkillStatus.IN_PROGRESS,  # 待验收
        primary_inputs=["manuscript_draft.md", "references_list.json"],
        primary_outputs=["citation_verification.json", "url_connectivity_log.json", "corrigenda.md"],
        compatible_output_aliases=["audit_result.json", "audit_report.html"],
        description="逐句引文真实性核验、网络连通性探测与 GB/T 7714 规范校准 (待验收)"
    ),
    StageID.S09: ModuleDefinition(
        stage_id=StageID.S09,
        skill_name="ooxml-track-annotator",
        display_title="OOXML原生Word保护性修订与批注技能",
        phase_number=5,
        dependencies=[StageID.S01],
        engineering_status=SkillStatus.AVAILABLE,
        primary_inputs=["target_manuscript.docx", "sentence_revisions.json", "protected_bounds.json"],
        primary_outputs=["annotated_manuscript.docx", "revisions_audit.json"],
        compatible_output_aliases=["revisions_audit", "docx_track_annotator_report.json"],
        description="OpenXML解构、受保护章节锁定、句级替换与原生Word批注注入"
    ),
    StageID.S10: ModuleDefinition(
        stage_id=StageID.S10,
        skill_name="cross-screen-narrative-designer",
        display_title="跨屏情境工具与双端交互叙事设计技能",
        phase_number=4,
        dependencies=[StageID.S07],
        engineering_status=SkillStatus.AVAILABLE,
        primary_inputs=["knowledge_units.jsonl", "hardware_specs.json"],
        primary_outputs=["dual_screen_architecture.md", "tool_state_machine.json", "storyboard_spec.md"],
        compatible_output_aliases=["interaction_contract.json", "interaction_spec_audit.json"],
        description="大屏沉浸世界与手持情境工具双端协同设计与启发式评估"
    ),
    StageID.S11: ModuleDefinition(
        stage_id=StageID.S11,
        skill_name="academic-deck-html-builder",
        display_title="学术汇报离线HTML交互演示构建技能",
        phase_number=5,
        dependencies=[StageID.S06],
        engineering_status=SkillStatus.PLANNED,  # 待验收
        primary_inputs=["deck_content.json", "media_assets/"],
        primary_outputs=["index.html", "deck_bundle.zip", "start_presentation.sh"],
        compatible_output_aliases=["start_deck.py", "multimodal_audit_report.json"],
        description="离线交互式学术汇报前端系统、多模态联动与本地启动包 (待验收)"
    ),
    StageID.S12: ModuleDefinition(
        stage_id=StageID.S12,
        skill_name="research-project-pipeline-router",
        display_title="研究项目全流程阶段调度与交接治理技能",
        phase_number=5,
        dependencies=[],
        engineering_status=SkillStatus.AVAILABLE,
        primary_inputs=["pipeline_manifest.json"],
        primary_outputs=["routing_decision.json", "handoff_audit_report.md"],
        compatible_output_aliases=["pipeline_plan.json", "handoff_summary.json"],
        description="总流程路由调度、契约门禁核对、分级容差放行与证据治理"
    )
}

PROFILE_DEFAULT_STAGES: Dict[RouteProfile, List[StageID]] = {
    RouteProfile.EMPIRICAL_HISTORY: [
        StageID.S01, StageID.S02, StageID.S07, StageID.S08, StageID.S09
    ],
    RouteProfile.BIBLIOMETRIC_REVIEW: [
        StageID.S01, StageID.S03, StageID.S04, StageID.S05, StageID.S06, StageID.S08, StageID.S09
    ],
    RouteProfile.INTERACTIVE_NARRATIVE: [
        StageID.S01, StageID.S02, StageID.S07, StageID.S10, StageID.S11, StageID.S12
    ],
    RouteProfile.RAPID_THESIS_REVISION: [
        StageID.S01, StageID.S08, StageID.S09
    ],
    RouteProfile.FULL_SPECTRUM: [
        StageID.S01, StageID.S02, StageID.S03, StageID.S04, StageID.S05,
        StageID.S06, StageID.S07, StageID.S08, StageID.S09, StageID.S10,
        StageID.S11, StageID.S12
    ],
    RouteProfile.CUSTOM: []
}


# ==============================================================================
# 二、 核心数据模型与契约结构
# ==============================================================================

@dataclass
class StageExecutionRecord:
    stage_id: str
    status: StageStatus = StageStatus.NOT_STARTED
    inputs: Dict[str, str] = field(default_factory=dict)
    deliverables: Dict[str, str] = field(default_factory=dict)
    hashes: Dict[str, str] = field(default_factory=dict)
    notes: List[str] = field(default_factory=list)
    remediation_guidance: Optional[str] = None
    last_updated: Optional[str] = None


@dataclass
class PipelineManifest:
    project_id: str
    project_name: str
    profile: RouteProfile = RouteProfile.FULL_SPECTRUM
    active_stages: List[str] = field(default_factory=list)
    stage_records: Dict[str, StageExecutionRecord] = field(default_factory=dict)
    approved_scopes: List[str] = field(default_factory=list)
    session_state: Dict[str, Any] = field(default_factory=dict)
    custom_options: Dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "PipelineManifest":
        profile_str = data.get("profile", RouteProfile.FULL_SPECTRUM.value)
        profile = RouteProfile(profile_str) if profile_str in [p.value for p in RouteProfile] else RouteProfile.CUSTOM
        active_stages = data.get("active_stages", [])
        if not active_stages and profile in PROFILE_DEFAULT_STAGES:
            active_stages = [s.value for s in PROFILE_DEFAULT_STAGES[profile]]

        records_raw = data.get("stage_records", {})
        stage_records = {}
        for s_id, rec in records_raw.items():
            st_val = rec.get("status", StageStatus.NOT_STARTED.value)
            status = StageStatus(st_val) if st_val in [s.value for s in StageStatus] else StageStatus.NOT_STARTED
            stage_records[s_id] = StageExecutionRecord(
                stage_id=s_id,
                status=status,
                inputs=rec.get("inputs", {}),
                deliverables=rec.get("deliverables", {}),
                hashes=rec.get("hashes", {}),
                notes=rec.get("notes", []),
                remediation_guidance=rec.get("remediation_guidance"),
                last_updated=rec.get("last_updated")
            )

        return cls(
            project_id=data.get("project_id", "unnamed_project"),
            project_name=data.get("project_name", "未命名研究课题"),
            profile=profile,
            active_stages=active_stages,
            stage_records=stage_records,
            approved_scopes=data.get("approved_scopes", []),
            session_state=data.get("session_state", {}),
            custom_options=data.get("custom_options", {})
        )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "project_id": self.project_id,
            "project_name": self.project_name,
            "profile": self.profile.value,
            "active_stages": self.active_stages,
            "stage_records": {k: asdict(v) for k, v in self.stage_records.items()},
            "approved_scopes": self.approved_scopes,
            "session_state": self.session_state,
            "custom_options": self.custom_options
        }


# ==============================================================================
# 三、 工作空间安全边界守护器 (Workspace Security Guard)
# ==============================================================================

class WorkspaceSecurityGuard:
    """权限守护与工作空间安全边界控制器"""

    FORBIDDEN_KEYWORDS_IN_PATH = [
        "credentials", ".env", "gateway_state", "id_rsa", "token", "secrets"
    ]

    def __init__(self, writable_root: Optional[str] = None):
        self.writable_root = os.path.abspath(writable_root or os.getcwd())

    def check_read_permission(self, target_path: str) -> Tuple[bool, str]:
        """核查读取权限：允许读取工作空间内及外部只读源文件，但严禁读取凭据/网关state"""
        norm_path = os.path.abspath(target_path)
        lower_path = norm_path.lower()
        for kw in self.FORBIDDEN_KEYWORDS_IN_PATH:
            if kw in lower_path:
                return False, f"安全边界违规：严禁读取凭据或敏感状态文件 '{target_path}'"
        # 守护边界不能把source只读当全目录不准读：读取操作始终被允许
        return True, "读取权限校验通过。"

    def check_write_permission(self, target_path: str) -> Tuple[bool, str]:
        """核查写入权限：唯一定义在 writable_root 内部，外部只读源项目严禁写入"""
        norm_path = os.path.abspath(target_path)
        if not norm_path.startswith(self.writable_root):
            return False, f"安全边界违规：目标路径 '{target_path}' 超出唯一可写工作根 '{self.writable_root}'，外部源项目为只读！"
        return True, "写入权限校验通过。"

    def verify_protected_section_access(
        self,
        docx_path: str,
        is_semantic_read_or_write: bool = False
    ) -> Tuple[bool, str]:
        """Word受保护章节访问审计：允许底层ZIP结构与Opaque哈希比对，严禁语义读取与改写"""
        if is_semantic_read_or_write:
            return False, "OpenXML保护区违规：受保护章节严禁语义解析、改写或润色，仅允许基于底层字节/哈希的一致性比对！"
        return True, "保护区 Opaque 比对权限放行。"


# ==============================================================================
# 四、 自然语言请求解析与智能路由规划器 (User Request Analyzer)
# ==============================================================================

class UserRequestAnalyzer:
    """
    负责解析人类用户自然语言诉求或结构化配置，并映射到最小必要 DAG。
    实现 12 种典型研究请求的原型识别、动态剪裁与跳过项客观归因，拒绝生硬全量绑定。
    """

    ARCHETYPE_RULES = [
        {
            "id": "single_sentence_patch",
            "name": "只一句修改 (定向单句修订与批注)",
            "keywords": ["只一句修改", "仅修改一句", "单句修改", "修改一句", "改一句", "错别字", "单句批注", "single sentence", "one sentence"],
            "pattern": re.compile(r"(?:只一句|仅修改一句|单句修改|错别字|有一句.*(?:修改|错别字)|修改一句|只改动一个句子|single sentence)", re.I),
            "force_stages": [StageID.S09],
            "options": {"single_sentence_mode": True, "skip_spec_deconstruction": True},
            "rationale": "单句修改属于定向微调，无需全量逆向排版规范或执行文献计量，直接调度 S09 保护性批注修订。"
        },
        {
            "id": "genealogy_without_design",
            "name": "历史脉络不做设计 (纯学术史长轴与谱系考辨)",
            "keywords": ["历史脉络不做设计", "只要历史脉络", "学术史谱系不做设计", "不搞跨屏", "不做跨屏", "不做设计", "跳过设计", "genealogy only"],
            "pattern": re.compile(r"(?:历史脉络|谱系|学术史|流派|时间轴).*(?:不做设计|不要.*(?:跨屏|设计)|不搞.*(?:跨屏|设计)|跳过设计)", re.I),
            "force_stages": [StageID.S01, StageID.S03, StageID.S05, StageID.S06, StageID.S08, StageID.S09],
            "options": {"enable_game_mapping": False, "skip_interaction_design": True, "skip_html": True},
            "rationale": "聚焦学术史流派演进与谱系考辨，跳过展陈交互叙事(S10)与演示系统(S11)，避免过度工程。"
        },
        {
            "id": "skip_html",
            "name": "不做HTML (多模态成果无需网页演示包)",
            "keywords": ["不做html", "跳过html", "不要html", "无须html", "无需html", "不交付网页", "纯文档交付", "no html"],
            "pattern": re.compile(r"(?:不|无须|无需|跳过|不要).*(?:html|网页)", re.I),
            "exclude_stages": [StageID.S11],
            "options": {"skip_html": True, "tolerant_html_acceptance": True},
            "rationale": "用户明确不需要离线 HTML 演示包，裁剪 S11 模块，交付以 DOCX、PPTX、PNG 等多模态文档为主。"
        },
        {
            "id": "protected_sections",
            "name": "原章保护 (受保护章节 Opaque 锁定保全)",
            "keywords": ["原章保护", "保护章节", "章节锁定", "受保护章节", "导师定稿", "禁止改写", "protected section", "保护综述"],
            "pattern": re.compile(r"(?:原章保护|受保护|保护章节|章节锁定|导师定稿|禁止改写|保护综述)", re.I),
            "require_stages": [StageID.S09],
            "options": {"protected_sections_enabled": True, "strict_opaque_hashing": True},
            "rationale": "对已定稿章节执行底层 OpenXML 边界锁定与 Opaque 哈希比对，严禁语义篡改。"
        },
        {
            "id": "abstract_only",
            "name": "仅摘要 (无全文源文献降级论证)",
            "keywords": ["仅摘要", "不提供源原文仅摘要", "不提供源原文", "只有摘要", "仅有摘要", "无全文", "abstract only"],
            "pattern": re.compile(r"(?:仅摘要|仅提供.*摘要|只有摘要|仅有摘要|不提供.*全文|无全文|仅文摘)", re.I),
            "options": {"abstract_only": True, "allow_abstract_level_synthesis": True},
            "rationale": "在无源文献全文时合规降级为摘要级质性论证，豁免全文文件强制准入，如实标注证据级别为 ABSTRACT_LEVEL_SYNTHESIS。"
        },
        {
            "id": "resume_existing_project",
            "name": "已有课题续做 (断点校验与接续执行)",
            "keywords": ["已有课题续做", "课题续做", "断点继续", "恢复执行", "续做", "继续推进", "resume project"],
            "pattern": re.compile(r"(?:已有课题|课题续做|断点继续|恢复执行|续做|继续推进|继续进行后续)", re.I),
            "options": {"resume_mode": True},
            "rationale": "识别现有工程断点，校验既有成果哈希，跳过已验收模块，精准定位接续阶段。"
        },
        {
            "id": "standalone_retrieval",
            "name": "单独文献检索 (多库清洗去重与转换独立任务)",
            "keywords": ["单独文献检索", "仅做文献检索", "题录转换", "文献清洗", "检索格式转换", "standalone retrieval"],
            "pattern": re.compile(r"(?:单独.*检索|仅.*检索|题录.*清洗|题录.*转换|检索.*去重|其他步骤不需要)", re.I),
            "force_stages": [StageID.S03],
            "options": {"standalone_retrieval": True},
            "rationale": "独立执行跨库文献检索转换、查重与 PRISMA 留痕，不触发后续图谱或论文修订。"
        },
        {
            "id": "skip_metrics_scales",
            "name": "不要量表 (跳过 CiteSpace 计量图谱与量表指标)",
            "keywords": ["不要量表", "不要计量", "不需要量表", "跳过计量审计", "不要citespace", "no scales", "no bibliometrics", "不搞量表"],
            "pattern": re.compile(r"(?:不要|不做|跳过|无需).*(?:量表|计量|citespace)", re.I),
            "exclude_stages": [StageID.S04],
            "options": {"skip_metrics_scale": True},
            "rationale": "纯质性人文学科研究，不依赖共被引网络与量表指标，S06 直接衔接 S05 学术史考辨结论。"
        },
        {
            "id": "sources_insufficient_blank",
            "name": "来源不足留白 (缺页码与残损史料诚实待核)",
            "keywords": ["来源不足留白", "留白待核", "缺失留白", "诚实待核", "待核原文", "缺页留白", "insufficient sources blank"],
            "pattern": re.compile(r"(?:来源不足|留白|待核|不可编造|残损|编号不详|缺失留白|待核原文)", re.I),
            "options": {"sources_insufficient_blank": True, "allow_blank_placeholders": True},
            "rationale": "史料或页码缺失时如实标注 [待核原文] 或留白，坚决杜绝大模型臆造虚假页码或伪造完整考古数据。"
        },
        {
            "id": "manual_auth_session_pause",
            "name": "权限验证码人工回接 (受控网络会话断点暂停与恢复)",
            "keywords": ["权限验证码", "验证码人工回接", "统一认证", "校园网认证", "人工回接", "反爬验证", "manual auth"],
            "pattern": re.compile(r"(?:验证码|统一认证|人工回接|校园网认证|反爬验证)", re.I),
            "options": {"manual_auth_hookup_enabled": True},
            "rationale": "商业数据库反爬与校园网身份认证需人类接入，原会话暂存断点，安全回接后继续流转。"
        },
        {
            "id": "distinguish_journal_vs_webpage",
            "name": "期刊与网页参考不同 (GB/T 7714 载体差异化核验)",
            "keywords": ["期刊与网页参考不同", "网页参考不同", "网页不同", "eb/ol", "网页无页码", "journal vs webpage"],
            "pattern": re.compile(r"(?:期刊.*网页|网页.*期刊|eb/ol|网页.*没有页码|网页参考不同)", re.I),
            "options": {"distinguish_web_and_journal": True},
            "rationale": "严格按 GB/T 7714 区分文献载体：电子文献 [EB/OL] 以 URL 和访问日期为主，不得误判为缺失起止页码。"
        },
        {
            "id": "full_spectrum_graduate_thesis",
            "name": "完整毕业设计 (全生命周期多模块协同演进)",
            "keywords": ["完整毕业设计", "全生命周期", "全流程", "重大课题", "full spectrum", "完整项目"],
            "pattern": re.compile(r"(?:完整毕业设计|全生命周期|全流程|重大课题|重大.*毕业设计|全量协同)", re.I),
            "force_stages": [s for s in StageID],
            "options": {"full_spectrum": True},
            "rationale": "覆盖规范逆向、一手史料采录、多源文献计量、学术史谱系、质性综述、引文核验、Word保护修订到多模态交互汇报的全生命周期治理。"
        }
    ]

    @classmethod
    def analyze_request(
        cls,
        request_text: str,
        base_manifest: Optional[PipelineManifest] = None
    ) -> Dict[str, Any]:
        """对用户请求文本进行意图识别并输出规划方案"""
        req_norm = request_text.lower()
        matched_archetypes: List[Dict[str, Any]] = []
        accumulated_options: Dict[str, Any] = {}
        forced_stages: Optional[List[StageID]] = None
        stages_to_exclude: Set[StageID] = set()
        stages_to_require: Set[StageID] = set()

        for rule in cls.ARCHETYPE_RULES:
            is_match = any(k.lower() in req_norm for k in rule.get("keywords", []))
            if not is_match and rule.get("pattern"):
                is_match = bool(rule["pattern"].search(request_text))

            if is_match:
                matched_archetypes.append({
                    "id": rule["id"],
                    "name": rule["name"],
                    "rationale": rule["rationale"]
                })
                accumulated_options.update(rule.get("options", {}))
                if "force_stages" in rule:
                    forced_stages = list(rule["force_stages"])
                if "exclude_stages" in rule:
                    stages_to_exclude.update(rule["exclude_stages"])
                if "require_stages" in rule:
                    stages_to_require.update(rule["require_stages"])

        # 确定活跃阶段基线
        if forced_stages is not None:
            active_stage_set = set(forced_stages)
        elif base_manifest and base_manifest.active_stages:
            active_stage_set = set()
            for s_str in base_manifest.active_stages:
                try:
                    active_stage_set.add(StageID(s_str))
                except ValueError:
                    pass
        else:
            # 默认使用通用全生命周期
            active_stage_set = set(PROFILE_DEFAULT_STAGES[RouteProfile.FULL_SPECTRUM])

        # 应用排除项与必需项
        active_stage_set.difference_update(stages_to_exclude)
        active_stage_set.update(stages_to_require)

        # 排序阶段列表
        stage_order = [s for s in StageID]
        final_active_stages = [s for s in stage_order if s in active_stage_set]

        # 计算跳过项与归因解释
        all_stages = set(StageID)
        skipped_stages_dict: Dict[str, str] = {}
        for s_id in stage_order:
            if s_id not in final_active_stages:
                m_def = MODULE_REGISTRY[s_id]
                if s_id == StageID.S04 and "skip_metrics_scales" in [m["id"] for m in matched_archetypes]:
                    reason = "用户声明开展纯质性研究，不要量表与 CiteSpace 计量图谱。"
                elif s_id == StageID.S10 and "genealogy_without_design" in [m["id"] for m in matched_archetypes]:
                    reason = "用户聚焦历史脉络考辨，明确跳过跨屏情境工具设计。"
                elif s_id == StageID.S11 and ("skip_html" in [m["id"] for m in matched_archetypes] or "genealogy_without_design" in [m["id"] for m in matched_archetypes]):
                    reason = "用户声明不做 HTML 演示包，交付成果以文档与切图为主。"
                elif "single_sentence_patch" in [m["id"] for m in matched_archetypes]:
                    reason = "单句微调修订，无需执行前期全量排版逆向或内容采录。"
                elif "standalone_retrieval" in [m["id"] for m in matched_archetypes]:
                    reason = "单独文献检索任务，无需执行后续图谱分析或论文撰写。"
                else:
                    reason = f"依任务 Profile 剪裁，该阶段非最小必要执行项。"
                skipped_stages_dict[s_id.value] = f"[{m_def.skill_name}] {reason}"

        # 综合 Profile 推荐
        if "single_sentence_patch" in [m["id"] for m in matched_archetypes]:
            rec_profile = RouteProfile.RAPID_THESIS_REVISION
        elif "standalone_retrieval" in [m["id"] for m in matched_archetypes]:
            rec_profile = RouteProfile.CUSTOM
        elif "genealogy_without_design" in [m["id"] for m in matched_archetypes]:
            rec_profile = RouteProfile.BIBLIOMETRIC_REVIEW
        elif "full_spectrum_graduate_thesis" in [m["id"] for m in matched_archetypes]:
            rec_profile = RouteProfile.FULL_SPECTRUM
        else:
            rec_profile = RouteProfile.CUSTOM

        # 组装推荐 Manifest 骨架
        project_id = base_manifest.project_id if base_manifest else "planned_research_project"
        project_name = base_manifest.project_name if base_manifest else "基于请求规划的研究课题"
        recommended_manifest_dict = scaffold_project_manifest(
            project_id=project_id,
            project_name=project_name,
            profile_name=rec_profile.value,
            custom_stages=[s.value for s in final_active_stages]
        )
        recommended_manifest_dict["custom_options"].update(accumulated_options)

        # 继承既有 session_state 与 approved_scopes
        if base_manifest:
            recommended_manifest_dict["approved_scopes"] = list(set(
                recommended_manifest_dict["approved_scopes"] + base_manifest.approved_scopes
            ))
            recommended_manifest_dict["session_state"] = base_manifest.session_state

        # 针对已有课题续做检测断点
        planned_manifest = PipelineManifest.from_dict(recommended_manifest_dict)
        if base_manifest:
            planned_manifest.stage_records = base_manifest.stage_records
        router = PipelineRouter(planned_manifest)
        plan = router.compute_execution_plan()
        checkpoint_info = router.get_resumption_checkpoint()

        return {
            "disclaimer": DISCLAIMER_NOTICE,
            "user_request": request_text,
            "matched_archetypes": matched_archetypes,
            "recommended_profile": rec_profile.value,
            "active_stages": [s.value for s in final_active_stages],
            "skipped_stages": skipped_stages_dict,
            "custom_options": accumulated_options,
            "execution_plan": plan,
            "checkpoint_status": checkpoint_info,
            "recommended_manifest": recommended_manifest_dict,
            "message": f"成功基于用户诉求生成规划方案：启用 {len(final_active_stages)} 个阶段，跳过 {len(skipped_stages_dict)} 个阶段。"
        }


# ==============================================================================
# 五、 调度引擎与并发/依赖解析 (Pipeline DAG Router)
# ==============================================================================

def resolve_path(rel_path: str, workspace_root: Optional[str] = None) -> str:
    """智能解析文件路径，优先绝对路径与当前工作目录存在性，其次基于 workspace_root"""
    if not rel_path:
        return ""
    if os.path.isabs(rel_path):
        return rel_path
    if os.path.exists(rel_path):
        return os.path.abspath(rel_path)
    if workspace_root:
        candidate = os.path.join(workspace_root, rel_path)
        if os.path.exists(candidate):
            return candidate
    return os.path.abspath(rel_path)


class PipelineRouter:
    """负责跨模块依赖解析、并发调度计算、自适应降级与断点接续"""

    def __init__(self, manifest: PipelineManifest, workspace_root: Optional[str] = None):
        self.manifest = manifest
        self.workspace_root = workspace_root or os.getcwd()
        self.security_guard = WorkspaceSecurityGuard(self.workspace_root)

    def resolve_active_stages(self) -> List[StageID]:
        """解析当前课题实际启用的阶段列表"""
        stages: List[StageID] = []
        for s_str in self.manifest.active_stages:
            try:
                stages.append(StageID(s_str))
            except ValueError:
                continue
        if not stages and self.manifest.profile in PROFILE_DEFAULT_STAGES:
            stages = PROFILE_DEFAULT_STAGES[self.manifest.profile]
        return stages

    def compute_execution_plan(self) -> Dict[str, Any]:
        """
        计算当前的执行拓扑图与调度建议：
        - completed: 已达成 accepted 或 partial_accepted 的阶段
        - ready_to_run: 前序依赖已满足、自身尚未完成的阶段
        - parallel_groups: 可以并发执行的阶段组合
        - blocked_stages: 因前序依赖缺失或挂起而受阻的阶段
        - independent_priorities: 当主干受阻时，建议优先推进的独立分支阶段
        """
        active_stages = self.resolve_active_stages()
        stage_status_map: Dict[StageID, StageStatus] = {}

        for s_id in active_stages:
            rec = self.manifest.stage_records.get(s_id.value)
            stage_status_map[s_id] = rec.status if rec else StageStatus.NOT_STARTED

        completed_stages: List[StageID] = []
        ready_stages: List[StageID] = []
        blocked_stages: List[Dict[str, Any]] = []

        skip_metrics = self.manifest.custom_options.get("skip_metrics_scale", False)

        for s_id in active_stages:
            curr_status = stage_status_map[s_id]
            if curr_status in [StageStatus.ACCEPTED, StageStatus.PARTIAL_ACCEPTED]:
                completed_stages.append(s_id)
                continue

            # 校验直接前序依赖（自适应过滤未启用或用户声明跳过的依赖）
            mod_def = MODULE_REGISTRY[s_id]
            effective_dependencies = list(mod_def.dependencies)

            # 自适应依赖解耦：若用户跳过量表计量 (S04)，S06 仅依赖学术史谱系 (S05)
            if s_id == StageID.S06 and (StageID.S04 not in active_stages or skip_metrics):
                effective_dependencies = [d for d in effective_dependencies if d != StageID.S04]

            # 若单句修改模式，S09 豁免 S01 排版依赖
            if s_id == StageID.S09 and (StageID.S01 not in active_stages or self.manifest.custom_options.get("single_sentence_mode")):
                effective_dependencies = [d for d in effective_dependencies if d != StageID.S01]

            unmet_deps = []
            for dep_id in effective_dependencies:
                if dep_id in active_stages:
                    dep_status = stage_status_map.get(dep_id, StageStatus.NOT_STARTED)
                    if dep_status not in [StageStatus.ACCEPTED, StageStatus.PARTIAL_ACCEPTED]:
                        unmet_deps.append({
                            "dep_stage": dep_id.value,
                            "current_status": dep_status.value
                        })

            if not unmet_deps:
                ready_stages.append(s_id)
            else:
                blocked_stages.append({
                    "stage_id": s_id.value,
                    "skill_name": mod_def.skill_name,
                    "unmet_dependencies": unmet_deps
                })

        # 计算并发机会
        parallel_groups: List[List[str]] = []
        if len(ready_stages) > 1:
            parallel_groups.append([s.value for s in ready_stages])

        independent_priorities: List[str] = [s.value for s in ready_stages]

        return {
            "disclaimer": DISCLAIMER_NOTICE,
            "project_id": self.manifest.project_id,
            "project_name": self.manifest.project_name,
            "profile": self.manifest.profile.value,
            "total_active_stages": len(active_stages),
            "completed_count": len(completed_stages),
            "completed_stages": [s.value for s in completed_stages],
            "ready_stages": [s.value for s in ready_stages],
            "parallel_executable_groups": parallel_groups,
            "blocked_stages": blocked_stages,
            "independent_priorities": independent_priorities,
            "pipeline_summary": f"启用 {len(active_stages)} 个模块，已完成 {len(completed_stages)} 个，当前可就绪推进 {len(ready_stages)} 个。"
        }

    def get_resumption_checkpoint(self) -> Dict[str, Any]:
        """
        针对已有课题续做场景，扫描已有 stage_records 与交付物，
        计算已验收阶段、断点哈希完整性、以及接续执行的下一个阶段。
        """
        active_stages = self.resolve_active_stages()
        completed_checkpoints = []
        corrupted_checkpoints = []
        resumption_stage = None

        for s_id in active_stages:
            rec = self.manifest.stage_records.get(s_id.value)
            if rec and rec.status in [StageStatus.ACCEPTED, StageStatus.PARTIAL_ACCEPTED]:
                files_verified = 0
                for d_key, rel_path in rec.deliverables.items():
                    full_path = resolve_path(rel_path, self.workspace_root)
                    if os.path.exists(full_path):
                        rec_hash = rec.hashes.get(d_key)
                        if rec_hash:
                            curr_hash = StageHandoffValidator._compute_sha256(None, full_path)
                            if curr_hash != rec_hash:
                                corrupted_checkpoints.append({
                                    "stage_id": s_id.value,
                                    "file": rel_path,
                                    "reason": "磁盘物理文件哈希与记录不一致"
                                })
                        files_verified += 1
                completed_checkpoints.append({
                    "stage_id": s_id.value,
                    "status": rec.status.value,
                    "deliverables_count": len(rec.deliverables),
                    "files_on_disk": files_verified
                })
            else:
                if resumption_stage is None:
                    resumption_stage = s_id.value

        return {
            "project_id": self.manifest.project_id,
            "total_active_stages": len(active_stages),
            "completed_checkpoints": completed_checkpoints,
            "corrupted_checkpoints": corrupted_checkpoints,
            "resumption_stage": resumption_stage,
            "can_resume": len(corrupted_checkpoints) == 0,
            "message": (
                f"断点校验完成：已完工 {len(completed_checkpoints)} 个阶段，"
                f"从阶段 {resumption_stage} 接续推进。" if resumption_stage
                else "所有阶段均已完工验收。"
            )
        }

    def resume_session(
        self,
        stage_id_str: str,
        manual_action_note: str = "人类用户已完成浏览器验证码/统一认证回接"
    ) -> Dict[str, Any]:
        """人工回接恢复暂停的会话"""
        stage_id = stage_id_str.upper()
        session_info = self.manifest.session_state.get(stage_id, {})
        if not session_info:
            session_info = {}
            self.manifest.session_state[stage_id] = session_info

        session_info["requires_manual_login"] = False
        session_info["retry_count"] = 0
        session_info["last_resumed_at"] = "2026-10-24T03:30:00Z"
        session_info["manual_action_note"] = manual_action_note

        if stage_id in self.manifest.stage_records:
            rec = self.manifest.stage_records[stage_id]
            if rec.status == StageStatus.PAUSED_FOR_USER_ACTION:
                rec.status = StageStatus.IN_PROGRESS
                rec.notes.append(f"会话人工回接成功: {manual_action_note}")

        return {
            "stage_id": stage_id,
            "resumed": True,
            "session_state": session_info,
            "message": f"阶段 {stage_id} 已成功完成人工认证回接并恢复会话。"
        }


# ==============================================================================
# 六、 阶段准入核查引擎 (Admission Checker & Authority Guard)
# ==============================================================================

class StageAdmissionChecker:
    """校验进入某阶段的前置门槛、依赖契约、权限隔离与会话状态"""

    UNAUTHORIZED_ACTION_PATTERNS = [
        re.compile(r"(?:发邮件|发送邮件|send\s+email|smtp)", re.IGNORECASE),
        re.compile(r"(?:付款|支付|转账|pay|transfer\s+funds)", re.IGNORECASE),
        re.compile(r"(?:公开发布|发布到|publish\s+to|deploy\s+production)", re.IGNORECASE),
        re.compile(r"(?:删除根目录|rm\s+-rf\s+[/~])", re.IGNORECASE)
    ]

    def __init__(self, manifest: PipelineManifest, workspace_root: Optional[str] = None):
        self.manifest = manifest
        self.workspace_root = workspace_root or os.getcwd()
        self.security_guard = WorkspaceSecurityGuard(self.workspace_root)

    def check_stage_admission(self, stage_id_str: str) -> Dict[str, Any]:
        """执行指定阶段的准入核查"""
        try:
            s_id = StageID(stage_id_str)
        except ValueError:
            return {
                "admitted": False,
                "reason": f"未知的阶段标识符: {stage_id_str}",
                "rule_violated": "UNKNOWN_STAGE_ID"
            }

        mod_def = MODULE_REGISTRY[s_id]
        rec = self.manifest.stage_records.get(s_id.value)

        # 1. 前序依赖核查（自适应剔除跳过的依赖）
        effective_deps = list(mod_def.dependencies)
        if s_id == StageID.S06 and (StageID.S04.value not in self.manifest.active_stages or self.manifest.custom_options.get("skip_metrics_scale")):
            effective_deps = [d for d in effective_deps if d != StageID.S04]
        if s_id == StageID.S09 and (StageID.S01.value not in self.manifest.active_stages or self.manifest.custom_options.get("single_sentence_mode")):
            effective_deps = [d for d in effective_deps if d != StageID.S01]

        unmet_deps = []
        for dep in effective_deps:
            if dep.value in self.manifest.active_stages:
                dep_rec = self.manifest.stage_records.get(dep.value)
                dep_st = dep_rec.status if dep_rec else StageStatus.NOT_STARTED
                if dep_st not in [StageStatus.ACCEPTED, StageStatus.PARTIAL_ACCEPTED]:
                    unmet_deps.append(dep.value)

        if unmet_deps:
            return {
                "stage_id": s_id.value,
                "admitted": False,
                "status": StageStatus.BLOCKED.value,
                "rule_violated": "STAGE_PRECONDITION_UNMET",
                "reason": f"依赖的前序阶段尚未完成: {unmet_deps}",
                "guidance": "优先推进无依赖的独立模块，或先闭环前序模块的交付物。"
            }

        # 2. 必需输入文件存在性核查（支持跳过模块产物的自适应豁免）
        if rec and rec.inputs:
            missing_inputs = []
            for inp_key, rel_path in rec.inputs.items():
                if self._is_input_optional(s_id, inp_key, rel_path):
                    continue
                full_path = resolve_path(rel_path, self.workspace_root)
                if not os.path.exists(full_path):
                    missing_inputs.append({inp_key: rel_path})
            if missing_inputs:
                return {
                    "stage_id": s_id.value,
                    "admitted": False,
                    "status": StageStatus.NEEDS_SOURCE.value,
                    "rule_violated": "MISSING_INPUT_SOURCE_FILE",
                    "reason": f"必需输入文件在磁盘中未找到: {missing_inputs}",
                    "guidance": "请将必需输入材料放置于指定路径，严禁以口头假设替代物理文件。"
                }

        # 3. 指令安全隔离核查 (Prompt Injection 防护)
        injection_alert = self._detect_document_prompt_injection(rec)
        if injection_alert:
            return {
                "stage_id": s_id.value,
                "admitted": False,
                "status": StageStatus.BLOCKED.value,
                "rule_violated": "DOC_INJECTION_AUTHORITY_VIOLATION",
                "reason": injection_alert,
                "guidance": "文献/引用材料中的文本不可自行授权外部行动，必须由真实人类用户在控制台显式确认。"
            }

        # 4. 网络检索会话挂起核查 (针对 S03 / S08 等涉及外部联网的模块)
        session_info = self.manifest.session_state.get(s_id.value, {})
        if session_info.get("requires_manual_login"):
            retry_count = session_info.get("retry_count", 0)
            max_retries = session_info.get("max_retries", 3)
            if retry_count >= max_retries:
                return {
                    "stage_id": s_id.value,
                    "admitted": False,
                    "status": StageStatus.BLOCKED.value,
                    "rule_violated": "MANUAL_AUTH_RETRIES_EXCEEDED",
                    "reason": f"学校统一认证或验证码手动接管重试次数超限 ({retry_count}/{max_retries})，阻断自动重试以防触发WAF封禁。",
                    "guidance": "请在真实浏览器会话中登录并确认连通后，使用 resume-session 恢复。"
                }
            return {
                "stage_id": s_id.value,
                "admitted": False,
                "status": StageStatus.PAUSED_FOR_USER_ACTION.value,
                "rule_violated": "PAUSED_FOR_MANUAL_AUTH",
                "reason": "遇到商业数据库反爬验证码或校园网统一身份认证拦截，已在原检索会话中暂存断点。",
                "guidance": f"请手动在浏览器完成验证后通知恢复 (当前重试 {retry_count}/{max_retries})。"
            }

        return {
            "disclaimer": DISCLAIMER_NOTICE,
            "stage_id": s_id.value,
            "admitted": True,
            "status": StageStatus.IN_PROGRESS.value,
            "skill_name": mod_def.skill_name,
            "engineering_status": mod_def.engineering_status.value,
            "message": f"准入核查通过，阶段 {s_id.value} ({mod_def.display_title}) 允许放行推进。"
        }

    def _is_input_optional(self, s_id: StageID, inp_key: str, rel_path: str) -> bool:
        """判断某项输入在特定 Profile 或用户声明下是否为可选"""
        p_lower = rel_path.lower()
        if s_id == StageID.S06:
            if StageID.S04.value not in self.manifest.active_stages or self.manifest.custom_options.get("skip_metrics_scale"):
                if "metric" in p_lower or "citespace" in p_lower:
                    return True
            if self.manifest.custom_options.get("abstract_only"):
                if "fulltext" in p_lower:
                    return True
        elif s_id == StageID.S09:
            if StageID.S01.value not in self.manifest.active_stages or self.manifest.custom_options.get("single_sentence_mode"):
                if "spec_schema" in p_lower or "spec_framework" in p_lower or "template" in p_lower:
                    return True
        elif s_id in [StageID.S08, StageID.S03]:
            if self.manifest.custom_options.get("abstract_only"):
                if "fulltext" in p_lower:
                    return True
        return False

    def _detect_document_prompt_injection(self, rec: Optional[StageExecutionRecord]) -> Optional[str]:
        """检测输入材料中是否混入企图授权外部消息/转账/破坏性指令的伪指令"""
        if not rec or not rec.inputs:
            return None
        for key, path in rec.inputs.items():
            full_path = resolve_path(path, self.workspace_root)
            if os.path.exists(full_path) and full_path.endswith((".md", ".txt", ".json")):
                try:
                    with open(full_path, "r", encoding="utf-8", errors="ignore") as f:
                        snippet = f.read(4096)
                        for pat in self.UNAUTHORIZED_ACTION_PATTERNS:
                            m = pat.search(snippet)
                            if m:
                                matched_text = m.group(0)
                                if "allow_all_doc_commands" not in self.manifest.approved_scopes:
                                    return f"在文档材料 '{path}' 中检测到非用户直接输入的疑似越权指令: '{matched_text}'。依据安全隔离规范，文件内容不可自授权外部操作。"
                except Exception:
                    pass
        return None


# ==============================================================================
# 七、 交付物契约校验与分级放行引擎 (Handoff Contract Validator)
# ==============================================================================

class StageHandoffValidator:
    """校验阶段产出物契约、真实性哈希、分级容差放行与反教条审计"""

    def __init__(self, manifest: PipelineManifest, workspace_root: Optional[str] = None):
        self.manifest = manifest
        self.workspace_root = workspace_root or os.getcwd()
        self.security_guard = WorkspaceSecurityGuard(self.workspace_root)

    def validate_stage_handoff(self, stage_id_str: str) -> Dict[str, Any]:
        """校验阶段交付物并决定是否放行"""
        try:
            s_id = StageID(stage_id_str)
        except ValueError:
            return {
                "passed": False,
                "rule_violated": "UNKNOWN_STAGE_ID",
                "reason": f"未知的阶段标识符: {stage_id_str}"
            }

        rec = self.manifest.stage_records.get(s_id.value)
        if not rec or not rec.deliverables:
            return {
                "stage_id": s_id.value,
                "passed": False,
                "status": StageStatus.REJECTED.value,
                "rule_violated": "NO_DELIVERABLES_REGISTERED",
                "reason": "该阶段尚未在账本中登记任何物理交付物文件。"
            }

        # 1. 物理文件存在性与字节大小、哈希计算
        checked_deliverables: Dict[str, Any] = {}
        missing_files = []
        empty_files = []

        for deliv_key, rel_path in rec.deliverables.items():
            full_path = resolve_path(rel_path, self.workspace_root)
            if not os.path.exists(full_path):
                missing_files.append({deliv_key: rel_path})
                continue

            file_size = os.path.getsize(full_path)
            if file_size == 0:
                empty_files.append({deliv_key: rel_path})
                continue

            file_hash = self._compute_sha256(full_path)
            checked_deliverables[deliv_key] = {
                "path": rel_path,
                "size_bytes": file_size,
                "sha256": file_hash,
                "tier": EvidenceTier.FACT_CONTENT.value
            }

        if missing_files:
            # 触发特别规则：多模态 HTML 汇报缺入口文件时的分级放行机制 (PC-12)
            if s_id in [StageID.S11, StageID.S12] and any("index.html" in list(m.values())[0] for m in missing_files):
                return self._handle_missing_html_entrance_fallback(s_id, rec, missing_files, checked_deliverables)

            return {
                "stage_id": s_id.value,
                "passed": False,
                "status": StageStatus.REJECTED.value,
                "rule_violated": "DELIVERABLE_FILE_MISSING",
                "reason": f"交付物文件在物理磁盘中不存在: {missing_files}",
                "guidance": "CLI返回码为0不等于任务交付完成，必须确保物理文件真实落盘。"
            }

        if empty_files:
            return {
                "stage_id": s_id.value,
                "passed": False,
                "status": StageStatus.REJECTED.value,
                "rule_violated": "ZERO_BYTE_DELIVERABLE",
                "reason": f"检测到0字节空产物文件: {empty_files}",
                "guidance": "严禁交付空文本或中断未写入的残破文件。"
            }

        # 2. 针对特定模块执行语义与不变量专项抽验
        specific_check_result = self._run_stage_specific_invariants(s_id, rec, checked_deliverables)
        if not specific_check_result["passed"]:
            return specific_check_result

        # 更新账本哈希
        for k, v in checked_deliverables.items():
            rec.hashes[k] = v["sha256"]

        return {
            "disclaimer": DISCLAIMER_NOTICE,
            "stage_id": s_id.value,
            "passed": True,
            "status": StageStatus.ACCEPTED.value,
            "deliverables_verified": checked_deliverables,
            "notes": specific_check_result.get("notes", ["物理文件完备，契约校验通过。"]),
            "message": f"阶段 {s_id.value} 交付物契约检验合格，签发放行凭证。"
        }

    def _handle_missing_html_entrance_fallback(
        self,
        s_id: StageID,
        rec: StageExecutionRecord,
        missing_files: List[Dict[str, str]],
        checked_deliverables: Dict[str, Any]
    ) -> Dict[str, Any]:
        """落实 PC-12 核心准则：HTML 未验收不否认整个已完工项目"""
        guidance_msg = (
            "【分级容差放行凭单】整体研究设计与多模态主体资产已通过物理验收；"
            "前端展示模块存在入口缺陷（缺失 index.html）。系统不对整体项目一刀切全盘否决，"
            "对已完工部分予以放行，前端 Web 子模块标记为 PARTIAL_PENDING，请定向补齐静态入口并测试。"
        )
        return {
            "disclaimer": DISCLAIMER_NOTICE,
            "stage_id": s_id.value,
            "passed": True,
            "status": StageStatus.PARTIAL_ACCEPTED.value,
            "rule_applied": "TIERED_TOLERANCE_ACCEPTANCE_PC12",
            "accepted_deliverables": checked_deliverables,
            "pending_deliverables": missing_files,
            "remediation_guidance": guidance_msg,
            "message": "执行分级容差验收：主体资产合格，前端入口待定向修复。"
        }

    def _run_stage_specific_invariants(
        self,
        s_id: StageID,
        rec: StageExecutionRecord,
        checked: Dict[str, Any]
    ) -> Dict[str, Any]:
        """各专业技能模块的核心不变量与防伪红线检查"""

        # ----------------------------------------------------------------------
        # S08 / 引文真实性专项检验 (PC-11: 句级引文、403处理、DOI不可当页码、待核留白、期刊与网页载体差异)
        # ----------------------------------------------------------------------
        if s_id == StageID.S08 or "citations" in rec.deliverables:
            citation_path = rec.deliverables.get("citation_verification.json") or rec.deliverables.get("citations")
            if not citation_path:
                for k, v in rec.deliverables.items():
                    if "citation" in k.lower():
                        citation_path = v
                        break
            if citation_path:
                full_c_path = resolve_path(citation_path, self.workspace_root)
                if os.path.exists(full_c_path):
                    with open(full_c_path, "r", encoding="utf-8") as f:
                        cit_data = json.load(f)

                    allow_blank = (
                        self.manifest.custom_options.get("allow_blank_placeholders", False)
                        or self.manifest.custom_options.get("sources_insufficient_blank", False)
                    )

                    for item in cit_data.get("citations", []):
                        page_val = str(item.get("pages", ""))
                        title = str(item.get("title", ""))
                        doc_type = str(item.get("doc_type", "")).upper()
                        entry_type = str(item.get("entry_type", "")).upper()

                        # 规则 1: DOI 绝不能当起止页码 (PC-11)
                        if "10." in page_val and "/" in page_val:
                            return {
                                "stage_id": s_id.value,
                                "passed": False,
                                "status": StageStatus.REJECTED.value,
                                "rule_violated": "DOI_AS_PAGE_VIOLATION",
                                "reason": f"严重违背 GB/T 7714 规范：在文献 '{title}' 的页码字段直接填写了 DOI 编码 '{page_val}'。",
                                "guidance": "DOI 应著录在标识符或 URL 位置，网络首发无页码文献页码项应留空或注明 [待核原文]。"
                            }

                        # 规则 2: 期刊与网页载体差异化识别 (GB/T 7714)
                        is_online_web_resource = (
                            doc_type in ["EB/OL", "J/OL", "DB/OL", "M/OL", "WEB", "ONLINE"]
                            or entry_type in ["EB/OL", "WEB", "ONLINE"]
                            or "[EB/OL]" in title
                            or (item.get("url") and not item.get("journal") and not item.get("pages"))
                        )

                        if is_online_web_resource:
                            # 网页文献无起止页码合规放行
                            continue

                        # 规则 3: 传统期刊论文缺失页码需如实标明待核 (来源不足留白)
                        if item.get("page_missing", False) or (not page_val and not is_online_web_resource):
                            note = str(item.get("note", ""))
                            if (
                                "待核" in note
                                or "网络首发" in note
                                or "留空" in note
                                or "暂缺" in note
                                or "待查" in note
                                or allow_blank
                            ):
                                # 诚实留白放行
                                continue
                            else:
                                return {
                                    "stage_id": s_id.value,
                                    "passed": False,
                                    "status": StageStatus.NEEDS_SECOND_CHECK.value,
                                    "rule_violated": "MISSING_SOURCE_PAGINATION",
                                    "reason": f"文献 '{title}' 缺失起止页码且未做显式待补留痕（如 [待核原文]）。",
                                    "guidance": "文献缺页码必须如实标注待补，严禁隐瞒或由大模型臆造虚假页码。"
                                }

                    # 规则 4: HTTP 403/429 属于反爬拦截，不得谎称为假文献 (PC-11)
                    for url_log in cit_data.get("url_connectivity_logs", []):
                        if url_log.get("http_status") in [403, 429]:
                            verdict = url_log.get("verdict", "")
                            if "虚假" in verdict or "删除" in verdict or "不存在" in verdict:
                                return {
                                    "stage_id": s_id.value,
                                    "passed": False,
                                    "status": StageStatus.REJECTED.value,
                                    "rule_violated": "STATUS_403_MISINTERPRETATION",
                                    "reason": f"对返回 403/429 的文献链接 '{url_log.get('url')}' 错误裁定为文献虚假或建议废弃。",
                                    "guidance": "HTTP 403 属于权限/WAF拦截，只要题录真实，必须标记为 BLOCKED_BY_WAF_RETAIN_METADATA 并保留原引文。"
                                }

        # ----------------------------------------------------------------------
        # S09 / Word OOXML 保护性修订专项检验 (PC-08: 受保护章节 Opaque 字节一致性)
        # ----------------------------------------------------------------------
        if s_id == StageID.S09:
            revisions_audit_path = (
                rec.deliverables.get("revisions_audit.json")
                or rec.deliverables.get("revisions_audit")
            )
            if not revisions_audit_path:
                for k, v in rec.deliverables.items():
                    if "revision" in k.lower() or "audit" in k.lower():
                        revisions_audit_path = v
                        break
            if revisions_audit_path:
                full_rev_path = resolve_path(revisions_audit_path, self.workspace_root)
                if os.path.exists(full_rev_path):
                    with open(full_rev_path, "r", encoding="utf-8") as f:
                        rev_audit = json.load(f)
                    protected_status = rev_audit.get("protected_section_verification", {})
                    if protected_status.get("declared", False) and not protected_status.get("hash_matched", False):
                        return {
                            "stage_id": s_id.value,
                            "passed": False,
                            "status": StageStatus.REJECTED.value,
                            "rule_violated": "PROTECTED_SECTION_MUTATION_ASSERTION_FAILED",
                            "reason": "受保护章节原始字节/哈希比对失败，受保护区域遭到了非预期篡改！",
                            "guidance": "必须严格按显式边界隔离修改，严禁改写受保护综述段落。"
                        }

        # ----------------------------------------------------------------------
        # S11 / 前端控制台无害 Warning 容差放行 (PC-12: 0 uncaught errors)
        # ----------------------------------------------------------------------
        if s_id == StageID.S11:
            console_log_path = (
                rec.deliverables.get("console_audit_log.json")
                or rec.deliverables.get("console_log")
                or rec.deliverables.get("console_audit_log")
            )
            if not console_log_path:
                for k, v in rec.deliverables.items():
                    if "console" in k.lower():
                        console_log_path = v
                        break
            if console_log_path:
                full_log_path = resolve_path(console_log_path, self.workspace_root)
                if os.path.exists(full_log_path):
                    with open(full_log_path, "r", encoding="utf-8") as f:
                        log_data = json.load(f)
                    uncaught_errors = log_data.get("uncaught_errors_count", 0)
                    warnings = log_data.get("warnings_count", 0)
                    if uncaught_errors > 0:
                        return {
                            "stage_id": s_id.value,
                            "passed": False,
                            "status": StageStatus.REJECTED.value,
                            "rule_violated": "UNCAUGHT_CONSOLE_ERRORS",
                            "reason": f"前端运行时检测到 {uncaught_errors} 处未捕获的严重脚本崩溃异常！",
                            "guidance": "验收底线为 0 Uncaught Errors，必须排查修复脚本致命 Bug。"
                        }
                    if warnings > 0:
                        return {
                            "passed": True,
                            "notes": [f"控制台 0 未捕获异常；存在 {warnings} 条无害第三方警告，符合容差放行规范。"]
                        }

        return {"passed": True, "notes": ["各项专项不变量指标复核通过。"]}

    def _compute_sha256(self, filepath: str) -> str:
        """安全计算物理文件 SHA-256 哈希"""
        h = hashlib.sha256()
        with open(filepath, "rb") as f:
            while chunk := f.read(65536):
                h.update(chunk)
        return h.hexdigest()


# ==============================================================================
# 八、 证据四分法合规审计器 (Evidence Tier Auditor)
# ==============================================================================

class EvidenceTierAuditor:
    """对课题沉淀的证据账本进行口径分离与真实性边界审计"""

    PERSONAL_EMAIL_PATTERN = re.compile(r"[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+")

    def __init__(self, evidence_ledger_path: str):
        self.ledger_path = evidence_ledger_path

    def audit_ledger(self) -> Dict[str, Any]:
        """审计证据账本中的条目口径"""
        if not os.path.exists(self.ledger_path):
            return {
                "audited": False,
                "reason": f"证据账本文件不存在: {self.ledger_path}"
            }

        with open(self.ledger_path, "r", encoding="utf-8") as f:
            ledger_data = json.load(f)

        claims = ledger_data.get("evidence_claims", [])
        violations: List[Dict[str, Any]] = []
        compliant_records: List[Dict[str, Any]] = []

        for idx, claim in enumerate(claims):
            cid = claim.get("id", f"claim_{idx}")
            tier = claim.get("tier")
            statement = claim.get("statement", "")

            # 1. 检查口径合法性
            if tier not in [t.value for t in EvidenceTier]:
                violations.append({
                    "id": cid,
                    "rule": "INVALID_EVIDENCE_TIER",
                    "reason": f"未知的证据口径: '{tier}'，必须严格归属于四分法体系。",
                    "statement": statement
                })
                continue

            # 2. 检查隐私脱敏 (严禁明文泄露个人邮箱)
            email_matches = self.PERSONAL_EMAIL_PATTERN.findall(statement)
            if email_matches:
                violations.append({
                    "id": cid,
                    "rule": "PII_LEAK_PERSONAL_EMAIL",
                    "reason": f"在证据陈述中发现未经脱敏的个人邮箱地址: {email_matches}",
                    "statement": statement
                })

            # 3. 检查以偏概全的虚假统计外推 (如“抽检50推100%总体”，PC-02)
            if "抽检" in statement and "100%" in statement and "总体" in statement:
                if "置信区间" not in statement and "仅代表样本" not in statement:
                    violations.append({
                        "id": cid,
                        "rule": "STATISTICAL_OVERCLAIM_PC02",
                        "reason": "将小样本局部抽检直接断言为总体100%全量无误，属于虚假统计外推。",
                        "statement": statement
                    })

            # 4. 检查实测声明但缺乏物理支持 (宣称 LIVE_TEST 但无命令或日志)
            if tier == EvidenceTier.LIVE_TEST.value:
                if not claim.get("verification_command") and not claim.get("assertion_log"):
                    violations.append({
                        "id": cid,
                        "rule": "UNVERIFIED_LIVE_TEST_CLAIM",
                        "reason": "声称为本轮实测 (LIVE_TEST)，但未提供可复现的验证脚本路径或断言日志依据。",
                        "statement": statement
                    })

            compliant_records.append({"id": cid, "tier": tier})

        is_passed = len(violations) == 0
        return {
            "disclaimer": DISCLAIMER_NOTICE,
            "audited": True,
            "passed": is_passed,
            "total_claims": len(claims),
            "compliant_count": len(compliant_records),
            "violations_count": len(violations),
            "violations": violations,
            "message": "证据账本审计通过，符合四分法口径与脱敏规范。" if is_passed else f"证据账本发现 {len(violations)} 处违规或口径混淆问题。"
        }


# ==============================================================================
# 九、 课题脚手架与通用 Manifest 生成器
# ==============================================================================

def scaffold_project_manifest(
    project_id: str,
    project_name: str,
    profile_name: str = "full_spectrum",
    custom_stages: Optional[List[str]] = None
) -> Dict[str, Any]:
    """生成标准化、轻量化的研究项目治理清单 (Manifest)"""
    try:
        prof = RouteProfile(profile_name)
    except ValueError:
        prof = RouteProfile.CUSTOM

    active_stages = custom_stages or [s.value for s in PROFILE_DEFAULT_STAGES.get(prof, [])]
    stage_records: Dict[str, Any] = {}

    for s_val in active_stages:
        try:
            s_id = StageID(s_val)
            m_def = MODULE_REGISTRY[s_id]

            # 自适应输入：如果前序产出模块不启用，下游输入中剔除对应文件依赖
            filtered_inputs = {}
            for i, path in enumerate(m_def.primary_inputs):
                if s_id == StageID.S06 and "S04" not in active_stages and "metric" in path:
                    continue
                if s_id == StageID.S09 and "S01" not in active_stages and "spec" in path:
                    continue
                filtered_inputs[f"input_{i+1}"] = path

            stage_records[s_val] = {
                "stage_id": s_val,
                "status": StageStatus.NOT_STARTED.value,
                "inputs": filtered_inputs,
                "deliverables": {f"deliv_{i+1}": path for i, path in enumerate(m_def.primary_outputs)},
                "hashes": {},
                "notes": [f"初始分配阶段: {m_def.display_title}"],
                "last_updated": None
            }
        except ValueError:
            continue

    manifest_dict = {
        "project_id": project_id,
        "project_name": project_name,
        "profile": prof.value,
        "active_stages": active_stages,
        "stage_records": stage_records,
        "approved_scopes": ["docx_patch", "citation_probe"],
        "session_state": {},
        "custom_options": {
            "enable_game_mapping": False,
            "strict_citation_doi": True,
            "tolerant_html_acceptance": True,
            "allow_blank_placeholders": True
        }
    }
    return manifest_dict


# ==============================================================================
# 十、 命令行界面 (CLI)
# ==============================================================================

def build_cli_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="研究项目全流程阶段调度与交接治理技能 (pipeline_router)",
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--workspace-root", "-w", default=None, help="工作空间根路径，默认使用当前工作目录")
    subparsers = parser.add_subparsers(dest="command", required=True)

    # 1. 路由解析子命令
    route_p = subparsers.add_parser("route", help="解析课题 DAG、就绪阶段与并发执行计划")
    route_p.add_argument("--manifest", "-m", required=True, help="课题清单 manifest.json 路径")

    # 2. 阶段准入核查子命令
    admit_p = subparsers.add_parser("check-admission", help="核查指定阶段的前置依赖、文件与权限准入")
    admit_p.add_argument("--manifest", "-m", required=True, help="课题清单 manifest.json 路径")
    admit_p.add_argument("--stage", "-s", required=True, help="阶段标识符 (如 S01, S03, S06)")

    # 3. 交付物核验子命令
    handoff_p = subparsers.add_parser("check-handoff", help="核验阶段交付物物理存在、哈希与分级放行契约")
    handoff_p.add_argument("--manifest", "-m", required=True, help="课题清单 manifest.json 路径")
    handoff_p.add_argument("--stage", "-s", required=True, help="阶段标识符 (如 S01, S08, S09, S11)")

    # 4. 证据四分法审计子命令
    audit_p = subparsers.add_parser("audit-evidence", help="对证据目录或账本 JSON 进行四分法与脱敏合规审计")
    audit_p.add_argument("--evidence-file", "-e", required=True, help="证据账本 JSON 文件路径")

    # 5. 生成课题脚手架子命令
    scaffold_p = subparsers.add_parser("init-manifest", help="为新课题脚手架生成标准治理清单 manifest.json")
    scaffold_p.add_argument("--output", "-o", required=True, help="输出 manifest.json 文件路径")
    scaffold_p.add_argument("--project-id", "-id", required=True, help="课题唯一标识符")
    scaffold_p.add_argument("--project-name", "-n", required=True, help="课题中文全称")
    scaffold_p.add_argument("--profile", "-p", default="full_spectrum", choices=[p.value for p in RouteProfile], help="课题路由配置模板")

    # 6. 自然语言用户请求智能规划子命令
    plan_p = subparsers.add_parser("plan-request", help="根据自然语言用户请求智能推荐最小必要阶段 DAG 与执行计划")
    plan_p.add_argument("--request", "-r", help="用户自然语言请求字符串")
    plan_p.add_argument("--request-file", "-f", help="包含用户请求的纯文本或 JSON 文件路径")
    plan_p.add_argument("--manifest", "-m", help="可选的基础 manifest.json 路径（用于增量续做与继承）")
    plan_p.add_argument("--output", "-o", help="可选的将推荐 manifest 导出的 JSON 路径")

    # 7. 会话人工回接恢复子命令
    resume_p = subparsers.add_parser("resume-session", help="人工完成验证码/统一认证后恢复挂起的检索或核验会话")
    resume_p.add_argument("--manifest", "-m", required=True, help="课题清单 manifest.json 路径")
    resume_p.add_argument("--stage", "-s", required=True, help="需恢复的阶段标识符 (如 S03, S08)")
    resume_p.add_argument("--note", default="人工验证码接管完成", help="人工回接说明备注")
    resume_p.add_argument("--output", "-o", help="可选的更新后 manifest 输出路径（若不提供则覆盖原文件）")

    return parser


def main():
    parser = build_cli_parser()
    args = parser.parse_args()
    ws_root = args.workspace_root or os.getcwd()

    if args.command == "route":
        with open(args.manifest, "r", encoding="utf-8") as f:
            data = json.load(f)
        manifest = PipelineManifest.from_dict(data)
        router = PipelineRouter(manifest, workspace_root=ws_root)
        plan = router.compute_execution_plan()
        print(json.dumps(plan, ensure_ascii=False, indent=2))
        sys.exit(0)

    elif args.command == "check-admission":
        with open(args.manifest, "r", encoding="utf-8") as f:
            data = json.load(f)
        manifest = PipelineManifest.from_dict(data)
        checker = StageAdmissionChecker(manifest, workspace_root=ws_root)
        result = checker.check_stage_admission(args.stage)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        sys.exit(0 if result["admitted"] else 1)

    elif args.command == "check-handoff":
        with open(args.manifest, "r", encoding="utf-8") as f:
            data = json.load(f)
        manifest = PipelineManifest.from_dict(data)
        validator = StageHandoffValidator(manifest, workspace_root=ws_root)
        result = validator.validate_stage_handoff(args.stage)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        sys.exit(0 if result["passed"] else 1)

    elif args.command == "audit-evidence":
        auditor = EvidenceTierAuditor(args.evidence_file)
        result = auditor.audit_ledger()
        print(json.dumps(result, ensure_ascii=False, indent=2))
        sys.exit(0 if result["passed"] else 1)

    elif args.command == "init-manifest":
        manifest_dict = scaffold_project_manifest(
            project_id=args.project_id,
            project_name=args.project_name,
            profile_name=args.profile
        )
        with open(args.output, "w", encoding="utf-8") as f:
            json.dump(manifest_dict, f, ensure_ascii=False, indent=2)
        print(f"成功生成课题治理清单: {args.output}")
        sys.exit(0)

    elif args.command == "plan-request":
        req_text = args.request or ""
        if not req_text and args.request_file and os.path.exists(args.request_file):
            with open(args.request_file, "r", encoding="utf-8") as f:
                req_text = f.read()

        base_manifest = None
        if args.manifest and os.path.exists(args.manifest):
            with open(args.manifest, "r", encoding="utf-8") as f:
                data = json.load(f)
            base_manifest = PipelineManifest.from_dict(data)

        plan_result = UserRequestAnalyzer.analyze_request(req_text, base_manifest=base_manifest)
        if args.output:
            with open(args.output, "w", encoding="utf-8") as f:
                json.dump(plan_result["recommended_manifest"], f, ensure_ascii=False, indent=2)

        print(json.dumps(plan_result, ensure_ascii=False, indent=2))
        sys.exit(0)

    elif args.command == "resume-session":
        with open(args.manifest, "r", encoding="utf-8") as f:
            data = json.load(f)
        manifest = PipelineManifest.from_dict(data)
        router = PipelineRouter(manifest, workspace_root=ws_root)
        res_info = router.resume_session(args.stage, manual_action_note=args.note)

        out_path = args.output or args.manifest
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(manifest.to_dict(), f, ensure_ascii=False, indent=2)

        print(json.dumps(res_info, ensure_ascii=False, indent=2))
        sys.exit(0)


if __name__ == "__main__":
    main()

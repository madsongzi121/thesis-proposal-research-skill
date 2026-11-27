#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
validate_kg_schema.py
---------------------
遗产证据图谱与历史内容组织技能 (evidence-graph-content-organizer)
知识单元、证据图谱与可选游戏机制映射的模式一致性、来源链追溯与展示资格校验工具。

核心原则：
1. 史学考据是后台认识论：王国维“二重证据法”（1925年《古史新证·总论》）指导后台对勘出土物与文献矛盾；默认关闭游戏映射属于案例防御策略，但经授权的设计项目可合法启用机制映射；
2. 证据强度纯文字定性，避免泛化禁令：禁止伪造置信度不等于全库禁止任何 score/confidence/credibility/weight 键，真实物理测量、碳十四实测概率分布、规范专家量表与图谱布局权重均属合理，严格限定并拦截的是缺乏来源与语义定义的伪造浮点置信度；
3. 自定义词表完全参数化：支持项目定制定性档位、审核字段与关系类型，坚决不写死六值/四档/固定审核流；
4. STRUCTURE_VALID 与真伪独立：结构合法性校验仅验证语法自洽与引用闭环，不冒充历史论证客观真实性；
5. 审核状态严格分层，区分带警示存疑展示与作定论：木简释文未核草稿可带醒目警示免责声明展示，与冒充定论事实严格区分；
6. 领域专家背书严禁降格：requires_human_or_ai_expert_review 明确普通 AI 不等同于古文字与历史学领域专家背书。
"""

import argparse
import json
import os
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple, Union


DEFAULT_CONFIG: Dict[str, Any] = {
    "enable_game_mapping": False,
    "entity_prefixes": {
        "source": "SRC:",
        "slip": "SLIP:",
        "paper": "PAPER:",
        "layer": "LAYER:",
        "claim": "CLAIM:",
        "ku": "KU:",
        "excluded": "EXCL:",
        "analysis": "ANA:",
        "reading": "",  # readings use <slip_id>-<TAG>
        "lm": "LM:",
        "gm": "GM:",
        "task": "TASK:",
        "mapping": "MAP:",
    },
    "forbidden_numeric_fields": [
        "score",
        "confidence",
        "credibility",
        "weight",
        "probability",
        "reliability_score",
    ],
    "exempt_numeric_fields": [],
    "qualitative_evidence_levels": [
        "DIRECT_RECORD",
        "EDITOR_INTERPRETATION",
        "SCHOLARLY_INFERENCE",
        "DISPUTED",
        "INSUFFICIENT",
        "DESIGN_FICTION",
        # 中文兼容档位
        "直载",
        "推定",
        "存疑",
        "证据不足",
    ],
    "disputed_identity_values": ["DISPUTED", "存疑"],
    "fiction_identity_values": ["DESIGN_FICTION"],
    "slip_material_status_field": "material_review_status",
    "slip_material_allowed_statuses": ["PAGE_CHECKED", "SECOND_CHECKED"],
    "slip_text_status_field": "text_review_status",
    "slip_serving_allowed_text_statuses": ["PAGE_CHECKED", "SECOND_CHECKED"],
    "slip_unsettled_text_statuses": ["OCR_DRAFT", "needs_second_check", "needs_source", "MACHINE_DRAFT"],
    "claim_verification_field": "verification_level",
    "claim_serving_status_field": "serving_status",
    "claim_serving_allowed_statuses": ["serving", "PAGE_CHECKED", "SECOND_CHECKED"],
    "claim_unsettled_statuses": [
        "not_for_direct_quotation",
        "OCR_DRAFT",
        "needs_second_check",
        "needs_source",
        "rejected",
    ],
    "claim_serving_active_values": ["serving"],
    "mechanism_design_status_allowed": [
        "DESIGN_PROPOSAL_NOT_VALIDATED",
        "DESIGN_FICTION",
        "WITHDRAWN",
    ],
    "allowed_relation_types": [
        "registered_in",
        "has_reading",
        "interpreted_as",
        "supports",
        "contests",
        "requires_LM",
        "realized_by_GM",
        "part_of_task",
    ],
    "require_citation_locator": False,
}


class EvidenceGraphValidator:
    """
    证据图谱与内容组织综合校验器
    """

    def __init__(self, config: Optional[Dict[str, Any]] = None, assets_base_dir: Optional[Path] = None):
        self.config = dict(DEFAULT_CONFIG)
        if config:
            self.config.update(config)
        self.assets_base_dir = Path(assets_base_dir) if assets_base_dir else None

        self.violations: List[Dict[str, Any]] = []
        self.semantic_handoffs: List[Dict[str, Any]] = []
        self.cautionary_previews: List[Dict[str, Any]] = []
        self.findings_count = 0
        self.evidence_count = 0

    def add_violation(
        self,
        code: str,
        message: str,
        item_id: Optional[str] = None,
        severity: str = "ERROR",
        details: Optional[Dict[str, Any]] = None,
    ):
        """记录规范冲突与致命违背"""
        self.findings_count += 1
        self.violations.append({
            "code": code,
            "severity": severity,
            "item_id": item_id or "GLOBAL",
            "message": message,
            "details": details or {},
        })

    def add_semantic_handoff(
        self,
        item_id: str,
        context: str,
        reason: str,
        recommendation: str,
        expert_tier: str = "HUMAN_DOMAIN_EXPERT_REQUIRED",
    ):
        """记录超出机器句法能力的考据/论证语义核验项，交由领域专家处理（通用AI不可等同领域专家背书）"""
        self.semantic_handoffs.append({
            "item_id": item_id,
            "status": "REQUIRES_HUMAN_OR_AI_EXPERT_REVIEW",
            "expert_tier": expert_tier,
            "ai_role_limitation": "通用AI仅可提供辅助初读、特征线索或草稿建议，绝不具备等同于人类古文字/历史领域专家的权威学术背书效力。",
            "context": context,
            "reason": reason,
            "recommendation": recommendation,
        })

    def validate_dataset(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """
        全量执行证据图谱多源数据校验。
        输入可以包含:
        - 'nodes': List[Dict]
        - 'edges': List[Dict]
        - 或者分表：'sources', 'slips', 'readings', 'claims', 'knowledge_units',
                   'excluded_old_numbers', 'lm_gm_mappings', 'game_tasks', 'assets_manifest'
        """
        self.violations.clear()
        self.semantic_handoffs.clear()
        self.findings_count = 0
        self.evidence_count = 0

        # 1. 整理实体集合与节点池
        nodes = list(data.get("nodes", []))
        edges = list(data.get("edges", []) or data.get("links", []))

        sources = list(data.get("sources", []))
        slips = list(data.get("slips", []))
        readings = list(data.get("readings", []))
        claims = list(data.get("claims", []))
        kus = list(data.get("knowledge_units", []))
        excluded = list(data.get("excluded_old_numbers", []))
        mappings = list(data.get("lm_gm_mappings", []))
        tasks = list(data.get("game_tasks", []))
        assets_manifest = data.get("assets_manifest", {})

        # 如果传入的是分表，且 nodes 为空，则从各分表构建虚拟节点用于关系检查
        if not nodes and (sources or slips or claims or kus):
            nodes = self._materialize_nodes_from_tables(
                sources=sources,
                slips=slips,
                readings=readings,
                claims=claims,
                kus=kus,
                excluded=excluded,
                mappings=mappings,
                tasks=tasks,
            )
        # 反之，若传入的是图谱 nodes，而分表为空，则从 nodes 中提取对应实体集合
        else:
            if not slips:
                slips = [n for n in nodes if n.get("type") == "SLIP" or str(n.get("id", "")).startswith("SLIP:")]
            if not claims:
                claims = [n for n in nodes if n.get("type") == "CLAIM" or str(n.get("id", "")).startswith("CLAIM:")]
            if not kus:
                kus = [n for n in nodes if n.get("type") in ["KU", "KNOWLEDGE_UNIT"] or str(n.get("id", "")).startswith("KU:")]
            if not sources:
                sources = [n for n in nodes if n.get("type") == "SOURCE" or str(n.get("id", "")).startswith("SRC:")]
            if not excluded:
                excluded = [n for n in nodes if n.get("type") == "EXCLUDED" or str(n.get("id", "")).startswith("EXCL:")]
            if not readings:
                readings = [n for n in nodes if n.get("type") == "READING"]

        node_map: Dict[str, Dict[str, Any]] = {}
        excluded_uids: Set[str] = set()

        # 收集排除编号
        for item in excluded:
            uid = item.get("excluded_uid") or item.get("id")
            if uid:
                excluded_uids.add(uid)
                # 兼容 EXCL:002 与 002
                if uid.startswith("EXCL:"):
                    excluded_uids.add(uid[5:])

        # 2. 检查节点唯一性、前缀与数值型置信度
        seen_node_ids: Set[str] = set()
        for node in nodes:
            nid = node.get("id")
            if not nid:
                self.add_violation("MISSING_NODE_ID", "节点缺少唯一标识符 id", details={"node": node})
                continue

            if nid in seen_node_ids:
                self.add_violation("DUPLICATE_ID", f"发现重复节点 ID: {nid}", item_id=nid)
            seen_node_ids.add(nid)
            node_map[nid] = node

            # 纯文字定性准则：严禁数值型置信度
            self._check_numeric_confidence(node, nid)

        # 3. 游戏机制映射解耦检查 (PC-09 / 准则 2 & 3)
        enable_game_mapping = self.config.get("enable_game_mapping", False)
        mechanism_nodes = [
            n for n in nodes
            if n.get("type") in ["LM", "GM", "TASK", "MAPPING"]
            or any(str(n.get("id", "")).startswith(p) for p in ["LM:", "GM:", "TASK:", "MAP:"])
        ]

        if not enable_game_mapping:
            if mechanism_nodes or mappings or tasks:
                self.add_violation(
                    "FORCED_GAMIFICATION_PROHIBITED",
                    "当前配置关闭机制映射 (enable_game_mapping=False)，但数据中强制包含了机制映射或游戏关卡条目。"
                    "默认关闭机制映射为案例保护策略，未经用户/课题明确授权，不得在历史考证数据中混入机制映射或强推玩家对勘。"
                    "若本项目属于展示或游戏设计工程，请在配置中显式声明 enable_game_mapping=True。",
                    details={
                        "mechanism_node_count": len(mechanism_nodes),
                        "mapping_entries": len(mappings),
                        "task_entries": len(tasks),
                    },
                )
        else:
            # 开启时必须显式标注 DESIGN_PROPOSAL_NOT_VALIDATED
            for m_node in mechanism_nodes:
                nid = m_node.get("id", "")
                design_status = m_node.get("design_status")
                if not design_status:
                    self.add_violation(
                        "UNVALIDATED_DESIGN_PROPOSAL",
                        f"机制节点 {nid} 缺少设计状态标注，必须显式标注 DESIGN_PROPOSAL_NOT_VALIDATED 或 DESIGN_FICTION",
                        item_id=nid,
                    )
                elif design_status not in self.config.get("mechanism_design_status_allowed", []):
                    self.add_violation(
                        "INVALID_DESIGN_STATUS",
                        f"机制节点 {nid} 的设计状态 '{design_status}' 不在允许值域内",
                        item_id=nid,
                    )

                if design_status == "DESIGN_FICTION" and not m_node.get("fiction_marker"):
                    self.add_violation(
                        "DESIGN_FICTION_MASQUERADE",
                        f"机制节点 {nid} 标注为剧情虚构 (DESIGN_FICTION)，但缺少明确的 fiction_marker 虚构标识说明",
                        item_id=nid,
                    )

                # 机制节点严禁充当史学 EVIDENCE
                s_refs = m_node.get("source_refs", [])
                for s_ref in s_refs:
                    if isinstance(s_ref, dict) and s_ref.get("ref_role") == "EVIDENCE":
                        self.add_violation(
                            "MECHANISM_AS_EVIDENCE_PROHIBITED",
                            f"机制节点 {nid} 的引用角色被标为 EVIDENCE。机制节点仅可作 DERIVATION（设计派生），严禁作为史学证据！",
                            item_id=nid,
                        )

        # 4. 排除编号与旧号缺口检查（杜绝非简杂项混入木简清单）
        self._check_excluded_ids_hygiene(slips, claims, kus, excluded_uids)

        # 5. 释文分层审核与展示资格检查 (木简 text_review_status vs 主张 verification_level & serving_status)
        self._check_review_and_serving_qualification(slips, claims, node_map)

        # 6. 图谱边与悬空引用核验 (Dangling Edges / Sources)
        self._check_edges_and_sources(edges, node_map)

        # 7. 字段引用与显式图边一致性检查 (防止只含字段引用假装已有图边)
        self._check_field_refs_vs_explicit_edges(kus, claims, edges)

        # 8. 存疑异解与冲突主张并列核验 (DISPUTED 并列呈现，非单方面拍定)
        self._check_conflicting_and_disputed_claims(claims, kus)

        # 9. 图像素材与图版缺失真实性核验 (缺图必须客观标注，严禁造假图使图漂亮)
        self._check_image_assets(slips, node_map, assets_manifest)

        # 统计有效证据点
        self._compute_verified_evidence_count(slips, claims, kus)

        # 组装输出契约：明确 STRUCTURE_VALID 与历史真伪完全独立
        status = "PASS" if not any(v["severity"] == "ERROR" for v in self.violations) else "FAIL"
        structure_valid = (status == "PASS")
        report = {
            "status": status,
            "structure_valid": structure_valid,
            "epistemic_disclaimer": "STRUCTURE_VALID 与历史真伪完全独立：图谱结构合法性仅证明模式自洽、来源链闭环与拓扑无悬空，绝对不等于历史事实已获确证或学界争议已消解。",
            "findings_count": self.findings_count,
            "structurally_compliant_evidence_count": self.evidence_count,
            "new_evidence_count": self.evidence_count,  # 保持向下兼容
            "violations": self.violations,
            "semantic_handoffs": self.semantic_handoffs,
            "cautionary_previews": self.cautionary_previews,
            "qualification_summary": self._build_qualification_summary(slips, claims, kus, node_map),
            "handoff_boundaries": {
                "academic_review": "交付下游学术综述：已核主张(DIRECT_RECORD/EDITOR_INTERPRETATION)、并列异解(DISPUTED)、各方文献出处链",
                "exhibition_serving": "交付下游展示/前端：严格限制仅 serving_status=='serving' 且符合已核标准的条目；草稿预览必须显式包含带警示免责声明且标明未作定论",
                "design_prototyping": "交付下游机制设计：仅限已显式开启且标注 DESIGN_PROPOSAL_NOT_VALIDATED 的派生映射，与历史库物理隔离",
            },
        }
        return report

    def _check_numeric_confidence(self, item: Dict[str, Any], item_id: str):
        """
        核查数值型置信度字段，重点避免泛化：
        - 禁止的是“证据可信度数字缺少来源与语义/主观捏造浮点置信度”（如毫无量规与出处的 confidence: 0.95, score: 88）；
        - 不等于全库禁止任何 score/confidence/credibility/weight 键；
        - 合法例外包括：
          1. 真实物理/仪器测量（如器物重量 weight/weight_grams、C14 测年 uncertainty/probability、物理尺寸等，具备单位或仪器说明）；
          2. 经专家量表/量规评定的打分（具备 scale_rubric / evaluation_framework / methodology 并附带来源出处）；
          3. 软件/图谱布局权重（如 layout_weight, 可视化节点/边 weight 等）；
          4. 具名引擎技术指标（如 OCR 引擎识别参数并标明机器草稿元数据）；
        """
        forbidden_fields = self.config.get("forbidden_numeric_fields", [])
        exempt_fields = set(self.config.get("exempt_numeric_fields", []))
        item_type = item.get("type", "")

        for field in forbidden_fields:
            if field in exempt_fields:
                continue
            if field in item:
                val = item[field]
                if isinstance(val, (int, float)):
                    # 判定是否属于合法真实测量、专家量表或布局权重
                    is_legitimate = False
                    legitimate_reason = ""

                    # 情况 A: 物理测量 (如实物重量 weight、尺寸、密度)
                    if field in ["weight", "weight_grams"]:
                        has_physical_unit = (
                            item.get("unit") in ["g", "kg", "mg", "克", "千克", "毫克", "mm", "cm"]
                            or item.get("measurement_type") in ["physical_weight", "dimension", "physical"]
                            or item_type in ["SLIP", "ARTIFACT", "RELIC"]
                            or item.get("is_physical") is True
                        )
                        is_layout_param = (
                            item.get("is_layout") is True
                            or item.get("visual_role") is not None
                            or "layout" in str(item_id).lower()
                            or item.get("is_layout_node") is True
                        )
                        if has_physical_unit or is_layout_param:
                            is_legitimate = True
                            legitimate_reason = "真实物理测量参数或图谱布局参数"

                    # 情况 B: 测年或科学仪器实测 (如 C14 年代 probability, uncertainty, confidence_interval)
                    has_instrument_provenance = (
                        item.get("instrument") is not None
                        or item.get("measurement_method") is not None
                        or item.get("lab_code") is not None
                        or item.get("calibration_curve") is not None
                    )
                    if has_instrument_provenance and (item.get("source_refs") or item.get("sources")):
                        is_legitimate = True
                        legitimate_reason = "具备仪器实验室编号与文献出处的科学实测概率/误差"

                    # 情况 C: 规范的专家量表打分 (如古文字字形清晰度 5分制量表)
                    has_expert_scale = (
                        item.get("scale_rubric") is not None
                        or item.get("rubric") is not None
                        or item.get("evaluation_framework") is not None
                        or item.get("scale_method") is not None
                    )
                    if has_expert_scale and (item.get("source_refs") or item.get("evaluator") or item.get("sources")):
                        is_legitimate = True
                        legitimate_reason = "具备明确规约量表(rubric)与来源出处的专家评价分值"

                    # 情况 D: 软件算法工程参数 (如 OCR 置信度识别指标)
                    if item.get("is_machine_metric") is True or item.get("ocr_engine") is not None:
                        is_legitimate = True
                        legitimate_reason = "具备引擎出处的算法工程元数据"

                    if not is_legitimate:
                        self.add_violation(
                            "NUMERIC_CONFIDENCE_FORBIDDEN",
                            f"条目 {item_id} 包含了缺乏来源与语义定义的数值型置信度字段 '{field}': {val}。"
                            "史学证据必须采用纯文字定性档位（如：直载/推定/存疑/证据不足），严禁捏造缺乏实测依据的假浮点置信度！"
                            "若为真实测量、专家量表或图谱布局权重，必须提供清晰的来源、量规或物理单位语义。",
                            item_id=item_id,
                            details={"field": field, "value": val},
                        )

    def _check_excluded_ids_hygiene(
        self,
        slips: List[Dict[str, Any]],
        claims: List[Dict[str, Any]],
        kus: List[Dict[str, Any]],
        excluded_uids: Set[str],
    ):
        """检查清洗后判为非木简的旧编号（如15个木块木片）未被混入木简清单"""
        # 1. slips 中不得包含排除编号
        for slip in slips:
            sid = str(slip.get("slip_id") or slip.get("id") or "")
            clean_id = sid.replace("SLIP:", "").lstrip("0") or "0"
            for excl in excluded_uids:
                clean_excl = excl.replace("EXCL:", "").lstrip("0") or "0"
                if clean_id == clean_excl and clean_id != "0":
                    self.add_violation(
                        "EXCLUDED_ID_LEAK",
                        f"已排除的非木简旧编号 ({excl}) 被错误收录在出土木简台账 slips 中！"
                        "非木简旧编号必须独立归入 excluded_old_numbers，不得混入正式木简总数。",
                        item_id=sid,
                    )

        # 2. claims 与 kus 的 slip_ids 中不得包含排除编号（应使用 excluded_ids 字段）
        for claim in claims:
            cid = claim.get("claim_id") or claim.get("id", "")
            slip_ids = claim.get("slip_ids", [])
            for sid in slip_ids:
                clean_sid = str(sid).replace("SLIP:", "").lstrip("0") or "0"
                for excl in excluded_uids:
                    clean_excl = excl.replace("EXCL:", "").lstrip("0") or "0"
                    if clean_sid == clean_excl and clean_sid != "0":
                        self.add_violation(
                            "EXCLUDED_ID_IN_SLIP_IDS",
                            f"主张 {cid} 的 slip_ids 包含排除编号 {sid}。应放入 excluded_ids 字段！",
                            item_id=cid,
                        )

        for ku in kus:
            kid = ku.get("knowledge_id") or ku.get("id", "")
            slip_ids = ku.get("slip_ids", [])
            for sid in slip_ids:
                clean_sid = str(sid).replace("SLIP:", "").lstrip("0") or "0"
                for excl in excluded_uids:
                    clean_excl = excl.replace("EXCL:", "").lstrip("0") or "0"
                    if clean_sid == clean_excl and clean_sid != "0":
                        self.add_violation(
                            "EXCLUDED_ID_IN_SLIP_IDS",
                            f"知识单元 {kid} 的 slip_ids 包含排除编号 {sid}。应放入 excluded_ids 字段！",
                            item_id=kid,
                        )

    def _check_review_and_serving_qualification(
        self,
        slips: List[Dict[str, Any]],
        claims: List[Dict[str, Any]],
        node_map: Dict[str, Any],
    ):
        """
        审核状态与展示资格检查：
        - 木简：material_review_status (材料数据) 与 text_review_status (释文) 分离。
          未通过释文核验 (OCR_DRAFT / needs_second_check) 的释文不得作为事实定论向展示层供数。
          但若明确带有警示免责声明 (preview_with_warning / caution_disclaimer) 且未作定论 (is_conclusive=False)，
          则允许作为存疑草稿材料展示，不予拦截。
        - 主张：verification_level 与 serving_status 分离。
          未核主张或待二审主张若标为 serving_status=='serving' 且无警示免责声明，判为违规伪冒事实。
        """
        slip_text_field = self.config.get("slip_text_status_field", "text_review_status")
        slip_allowed = set(self.config.get("slip_serving_allowed_text_statuses", ["PAGE_CHECKED", "SECOND_CHECKED"]))
        slip_unsettled = set(self.config.get("slip_unsettled_text_statuses", ["OCR_DRAFT", "needs_second_check", "needs_source", "MACHINE_DRAFT"]))
        slip_material_field = self.config.get("slip_material_status_field", "material_review_status")
        slip_material_allowed = set(self.config.get("slip_material_allowed_statuses", ["PAGE_CHECKED", "SECOND_CHECKED"]))
        claim_serving_active = set(self.config.get("claim_serving_active_values", ["serving"]))

        for slip in slips:
            sid = slip.get("id") or slip.get("slip_id", "")
            text_status = slip.get(slip_text_field)
            mat_status = slip.get(slip_material_field)

            # 检查是否有误把 material_review_status 充当释文核查依据的情况
            if mat_status in slip_material_allowed and text_status in slip_unsettled:
                # 如果对外声明 serving
                is_serving = (slip.get("serving_status") in claim_serving_active) or (slip.get("is_verified_serving") is True)
                if is_serving:
                    # 区分：是“作定论展示”还是“带警示免责声明的草稿材料预览”？
                    is_conclusive = slip.get("is_conclusive", True)
                    has_warning = (
                        slip.get("preview_with_warning") is True
                        or slip.get("serving_mode") in ["preview_with_warning", "draft_preview", "cautionary_display"]
                        or bool(slip.get("caution_disclaimer"))
                        or bool(slip.get("draft_warning"))
                        or is_conclusive is False
                    )
                    if has_warning and not (is_conclusive is True and slip.get("preview_with_warning") is not True):
                        self.cautionary_previews.append({
                            "item_id": sid,
                            "type": "SLIP_DRAFT_PREVIEW",
                            "status": text_status,
                            "disclaimer": slip.get("caution_disclaimer") or "带警示免责声明的草稿预览（未作定论）",
                        })
                    else:
                        self.add_violation(
                            "UNREVIEWED_TEXT_SERVING_VIOLATION",
                            f"木简 {sid} 的材料数据已核 ({mat_status})，但释文处于未定论状态 ({text_status})，"
                            "却被赋予了定论展示资格 (serving_status='serving' 且缺少警示免责声明)！严禁将机器识别草稿冒充已核释文定论展示。",
                            item_id=sid,
                        )

        # 检查主张
        claim_verif_field = self.config.get("claim_verification_field", "verification_level")
        claim_serving_field = self.config.get("claim_serving_status_field", "serving_status")
        claim_unsettled = set(self.config.get("claim_unsettled_statuses", []))
        fiction_identities = set(self.config.get("fiction_identity_values", ["DESIGN_FICTION"]))

        for claim in claims:
            cid = claim.get("claim_id") or claim.get("id", "")
            verif_level = claim.get(claim_verif_field)
            serving_status = claim.get(claim_serving_field)
            identity = claim.get("claim_identity", "")

            # 未核主张或设计假设不得当作定论上展示
            if verif_level in claim_unsettled and serving_status in claim_serving_active:
                is_conclusive = claim.get("is_conclusive", True)
                has_warning = (
                    claim.get("preview_with_warning") is True
                    or claim.get("serving_mode") in ["preview_with_warning", "draft_preview", "cautionary_display"]
                    or bool(claim.get("caution_disclaimer"))
                    or bool(claim.get("draft_warning"))
                    or is_conclusive is False
                )
                if has_warning and not (is_conclusive is True and claim.get("preview_with_warning") is not True):
                    self.cautionary_previews.append({
                        "item_id": cid,
                        "type": "CLAIM_DRAFT_PREVIEW",
                        "status": verif_level,
                        "disclaimer": claim.get("caution_disclaimer") or "带警示免责声明的存疑主张预览（未作定论）",
                    })
                else:
                    self.add_violation(
                        "UNREVIEWED_CLAIM_SERVING_VIOLATION",
                        f"主张 {cid} 的核验等级仅为 '{verif_level}'，但 serving_status 被设为 'serving' 且未带警示免责声明。"
                        "未核实主张严禁作为已定论事实供前端展示！",
                        item_id=cid,
                    )

            # 设计虚构主张严禁以真实史实身份 serving
            if identity in fiction_identities and serving_status in claim_serving_active:
                self.add_violation(
                    "DESIGN_FICTION_MASQUERADE",
                    f"主张 {cid} 为设计虚构 ({identity})，严禁以 serving 事实状态对下游展示！",
                    item_id=cid,
                )

    def _check_edges_and_sources(
        self,
        edges: List[Dict[str, Any]],
        node_map: Dict[str, Any],
    ):
        """核查图谱所有边的端点有效性、边ID唯一性与来源完整性（悬空边、孤立节点、悬空来源）"""
        seen_edge_ids: Set[str] = set()
        allowed_rels = set(self.config.get("allowed_relation_types", []))
        fiction_identities = set(self.config.get("fiction_identity_values", ["DESIGN_FICTION"]))

        for edge in edges:
            eid = edge.get("id") or f"{edge.get('source')}->{edge.get('target')}"
            src = edge.get("source")
            tgt = edge.get("target")
            rel = edge.get("relation_type")

            # 边唯一性检查
            if eid in seen_edge_ids:
                self.add_violation(
                    "DUPLICATE_EDGE_ID",
                    f"发现重复边 ID: {eid}",
                    item_id=eid,
                )
            seen_edge_ids.add(eid)

            # 关系类型值域检查
            if allowed_rels and rel and rel not in allowed_rels:
                self.add_violation(
                    "INVALID_RELATION_TYPE",
                    f"边 {eid} 的关系类型 '{rel}' 不在允许的类型值域内",
                    item_id=eid,
                    details={"allowed": sorted(list(allowed_rels)), "actual": rel},
                )

            # 孤边/悬空端点检查
            if not src or src not in node_map:
                self.add_violation(
                    "DANGLING_EDGE_NODE",
                    f"边 {eid} 的起点 (source: '{src}') 在节点集中不存在！悬空图边破坏图谱连通性。",
                    item_id=eid,
                    details={"source": src, "target": tgt},
                )
            if not tgt or tgt not in node_map:
                self.add_violation(
                    "DANGLING_EDGE_NODE",
                    f"边 {eid} 的终点 (target: '{tgt}') 在节点集中不存在！悬空图边破坏图谱连通性。",
                    item_id=eid,
                    details={"source": src, "target": tgt},
                )

            # supports 边硬校验：被支持的史学主张必须有实证支撑，不能由设计虚构或机制节点充当支撑
            if rel == "supports" and src in node_map:
                src_node = node_map[src]
                is_fiction_or_design = (
                    src_node.get("claim_identity") in fiction_identities
                    or src_node.get("design_status") in fiction_identities
                    or src_node.get("type") in ["TASK", "GM", "LM"]
                    or any(str(src).startswith(p) for p in ["TASK:", "GM:", "LM:"])
                )
                if is_fiction_or_design:
                    self.add_violation(
                        "FICTION_SUPPORTS_HISTORICAL_CLAIM",
                        f"边 {eid} 中，虚构/设计节点 {src} 试图作为 supports 支撑真实节点 {tgt}！"
                        "设计虚构或推想仅能通过 realized_by_GM 或 part_of_task 关联，严禁作为史学事实支撑。",
                        item_id=eid,
                    )

        # 核查非源节点的来源链 (source_refs) 与精准定位项 (page/locator)
        require_locator = self.config.get("require_citation_locator", False)
        for nid, node in node_map.items():
            ntype = node.get("type", "")
            if ntype == "SOURCE" or nid.startswith("SRC:"):
                continue  # 根节点不需要 source_refs

            s_refs = node.get("source_refs", [])
            if not s_refs:
                # 只有少数特定聚合节点可免外部文献引用，但 CLAIM 和 KU 必须有来源引用
                if ntype in ["CLAIM", "KNOWLEDGE_UNIT"] or nid.startswith("CLAIM:") or nid.startswith("KU:"):
                    self.add_violation(
                        "DANGLING_SOURCE",
                        f"历史知识节点 {nid} 缺少 source_refs 来源出处指针！证据图谱中的每个主张必须具备可追溯文献或实物出处。",
                        item_id=nid,
                    )
            else:
                for s_ref in s_refs:
                    ref_id = s_ref.get("ref") if isinstance(s_ref, dict) else s_ref
                    if isinstance(ref_id, str):
                        base_ref = ref_id.split("#")[0]
                        # 检查是否为谱系自指（如 slips.jsonl#001）或已知节点
                        if not (base_ref in node_map or ref_id in node_map or base_ref.endswith(".jsonl")):
                            self.add_violation(
                                "DANGLING_SOURCE",
                                f"节点 {nid} 引用了无法解析的来源: '{ref_id}'",
                                item_id=nid,
                            )
                    # 精准出处定位检查 (页码/图版)
                    if require_locator and isinstance(s_ref, dict):
                        has_locator = any(k in s_ref for k in ["page", "plate_no", "plate", "locator", "section", "folio"])
                        if not has_locator:
                            self.add_violation(
                                "MISSING_CITATION_LOCATOR",
                                f"节点 {nid} 引用来源缺少精确页码或图版定位 (page/plate_no/locator): {s_ref}",
                                item_id=nid,
                            )

    def _check_field_refs_vs_explicit_edges(
        self,
        kus: List[Dict[str, Any]],
        claims: List[Dict[str, Any]],
        edges: List[Dict[str, Any]],
    ):
        """
        核心准则 4: 字段引用不自动等于真实图边。
        排查数据表中虽有 slip_ids / support_ids 字段引用，但在图谱 edges 中从未物化对应显式边的情况。
        """
        # 构建现有显式边的索引集合: (source, target, relation)
        existing_edge_pairs: Set[Tuple[str, str]] = set()
        for e in edges:
            src = e.get("source", "")
            tgt = e.get("target", "")
            existing_edge_pairs.add((src, tgt))
            # 双向或无向考虑
            existing_edge_pairs.add((tgt, src))

        # 如果 edges 为空（例如只校验分表尚未构图），则跳过此项
        if not edges:
            return

        for ku in kus:
            kid = ku.get("knowledge_id") or ku.get("id", "")
            if not kid.startswith("KU:"):
                kid = f"KU:{kid}"

            slip_ids = ku.get("slip_ids", [])
            for sid in slip_ids:
                slip_node_id = sid if sid.startswith("SLIP:") else f"SLIP:{sid}"
                # 如果没有建立任何边连接 KU 与 SLIP
                if (kid, slip_node_id) not in existing_edge_pairs:
                    self.add_violation(
                        "FIELD_REF_WITHOUT_GRAPH_EDGE",
                        f"知识单元 {kid} 在字段 slip_ids 中引用了 {sid}，但在图谱 edges 中缺少显式关联边！"
                        "字段引用不自动等于真实图边，知识图谱必须在 edges 中显式物化关系。",
                        item_id=kid,
                        severity="WARNING",
                        details={"knowledge_id": kid, "missing_edge_target": slip_node_id},
                    )

    def _check_conflicting_and_disputed_claims(
        self,
        claims: List[Dict[str, Any]],
        kus: List[Dict[str, Any]],
    ):
        """
        存疑异解与冲突主张检查：
        - 不同学术结论可以并列（如笞与答、秦子与泰子）；
        - 当两个主张针对同一证据对象给出相左结论时，必须标记为 DISPUTED 或并列存在，
          严禁由单一编者主观拍定真值而抹杀学界争议；
        - 图谱连接不等史实已证。
        """
        claims_by_object: Dict[str, List[Dict[str, Any]]] = {}
        disputed_identities = set(self.config.get("disputed_identity_values", ["DISPUTED", "存疑"]))
        allowed_qualitative = set(self.config.get("qualitative_evidence_levels", []))

        for claim in claims:
            cid = claim.get("claim_id") or claim.get("id", "")
            identity = claim.get("claim_identity")
            # 校验定性档位是否合规
            if allowed_qualitative and identity and identity not in allowed_qualitative:
                self.add_violation(
                    "INVALID_EVIDENCE_LEVEL",
                    f"主张 {cid} 的定性档位 '{identity}' 不在允许的定性档位值域内",
                    item_id=cid,
                )

            reading_ids = claim.get("reading_ids", [])
            slip_ids = claim.get("slip_ids", [])

            # 聚合受勘验对象
            targets = list(reading_ids) or [f"SLIP:{s}" for s in slip_ids]
            for t in targets:
                claims_by_object.setdefault(t, []).append(claim)

        for obj, obj_claims in claims_by_object.items():
            if len(obj_claims) > 1:
                # 存在多个针对同一对象的主张，检查是否存在异读/异议
                wordings = {c.get("direct_wording", "").strip() for c in obj_claims if c.get("direct_wording")}
                identities = {c.get("claim_identity") for c in obj_claims}

                # 如果字词不同且没有一个标记为 DISPUTED（或自定义争议标识）
                if len(wordings) > 1 and not (identities & disputed_identities):
                    cids = [c.get("claim_id") or c.get("id") for c in obj_claims]
                    self.add_violation(
                        "CONFLICTING_CLAIM_UNHANDLED",
                        f"对象 {obj} 存在多个不同字词或结论的主张 ({cids})，但未标记为 DISPUTED（存疑并列）！"
                        "学术争议与异读必须以 DISPUTED 存疑并列呈现，不得单方面拍定为唯一真值。",
                        item_id=cids[0],
                        details={"conflicting_claims": cids, "variant_wordings": list(wordings)},
                    )
                    # 交由人工/专家复核（明确普通 AI 不等同领域专家背书）
                    self.add_semantic_handoff(
                        item_id=f"DISPUTE_{obj}",
                        context=f"针对对象 {obj} 的文字考释存在不同释文结论: {list(wordings)}",
                        reason="古文字形辨识与传世文献对读存在分歧，无法通过结构自动化判定正误。",
                        recommendation="保持 DISPUTED 并列呈现，详情卡同时罗列各版释文出处页码及考释学者论著。需人类古文字或历史领域专家实质核验，普通AI不可替代专家学术背书。",
                        expert_tier="HUMAN_DOMAIN_EXPERT_REQUIRED",
                    )

    def _check_image_assets(
        self,
        slips: List[Dict[str, Any]],
        node_map: Dict[str, Any],
        manifest: Dict[str, Any],
    ):
        """
        实物图像素材客观核验：
        - 整理本图版未收录图片者必须客观标注缺图（如 IMAGE_MISSING_IN_PLATES）；
        - 严禁制造不存在的图片路径或假图片来使图谱展示'好看'；
        - 图片未找到状态不等于文物原物没有图像记录。
        """
        for slip in slips:
            sid = slip.get("id") or slip.get("slip_id", "")
            nid = sid if sid.startswith("SLIP:") else f"SLIP:{sid}"
            has_image = slip.get("has_image")
            img_status = slip.get("image_status")
            img_path = slip.get("image_path") or slip.get("src")

            # 检查假图片与不存在图片
            if has_image is True:
                if not img_path:
                    self.add_violation(
                        "MISSING_IMAGE_ASSET",
                        f"木简 {nid} 声明 has_image=True，但未指定图像文件路径！",
                        item_id=nid,
                    )
                elif self.assets_base_dir:
                    full_p = self.assets_base_dir / img_path.lstrip("/")
                    if not full_p.exists():
                        self.add_violation(
                            "MISSING_IMAGE_ASSET",
                            f"木简 {nid} 指定的图像文件在磁盘上不存在: {full_p}。"
                            "严禁捏造虚假图片路径以图版面美观，如原书无图必须如实标为缺图。",
                            item_id=nid,
                            details={"image_path": str(full_p)},
                        )

            # 如果标注了缺图，确保未被伪装成已提取图片
            if img_status == "IMAGE_MISSING_IN_PLATES" and has_image is True:
                self.add_violation(
                    "CONTRADICTORY_IMAGE_STATUS",
                    f"木简 {nid} image_status 为 IMAGE_MISSING_IN_PLATES，却声明 has_image=True！",
                    item_id=nid,
                )

    def _compute_verified_evidence_count(
        self,
        slips: List[Dict[str, Any]],
        claims: List[Dict[str, Any]],
        kus: List[Dict[str, Any]],
    ):
        """计算实际完成双通路核验/留痕的新增客观证据数"""
        count = 0
        slip_text_field = self.config.get("slip_text_status_field", "text_review_status")
        slip_allowed = set(self.config.get("slip_serving_allowed_text_statuses", ["PAGE_CHECKED", "SECOND_CHECKED"]))
        for slip in slips:
            if slip.get(slip_text_field) in slip_allowed:
                count += 1

        claim_verif_field = self.config.get("claim_verification_field", "verification_level")
        claim_allowed = set(self.config.get("claim_serving_allowed_statuses", ["serving", "PAGE_CHECKED", "SECOND_CHECKED"]))
        claim_serving_field = self.config.get("claim_serving_status_field", "serving_status")
        for claim in claims:
            if claim.get(claim_verif_field) in claim_allowed or claim.get(claim_serving_field) in claim_allowed:
                count += 1
        self.evidence_count = count

    def _build_qualification_summary(
        self,
        slips: List[Dict[str, Any]],
        claims: List[Dict[str, Any]],
        kus: List[Dict[str, Any]],
        node_map: Dict[str, Any],
    ) -> Dict[str, Any]:
        """构建下游各环节交接资格台账"""
        slip_text_field = self.config.get("slip_text_status_field", "text_review_status")
        slip_allowed = set(self.config.get("slip_serving_allowed_text_statuses", ["PAGE_CHECKED", "SECOND_CHECKED"]))
        verified_slips = [
            s.get("id") or s.get("slip_id") for s in slips
            if s.get(slip_text_field) in slip_allowed
        ]
        unverified_slips = [
            s.get("id") or s.get("slip_id") for s in slips
            if (s.get("id") or s.get("slip_id")) not in verified_slips
        ]
        claim_serving_active = set(self.config.get("claim_serving_active_values", ["serving"]))
        claim_serving_field = self.config.get("claim_serving_status_field", "serving_status")
        serving_claims = [
            c.get("claim_id") or c.get("id") for c in claims
            if c.get(claim_serving_field) in claim_serving_active
        ]
        disputed_identities = set(self.config.get("disputed_identity_values", ["DISPUTED", "存疑"]))
        disputed_claims = [
            c.get("claim_id") or c.get("id") for c in claims
            if c.get("claim_identity") in disputed_identities
        ]

        return {
            "total_nodes": len(node_map),
            "total_slips": len(slips),
            "verified_transcription_slips_count": len(verified_slips),
            "unsettled_transcription_slips_count": len(unverified_slips),
            "serving_eligible_claims_count": len(serving_claims),
            "disputed_parallel_claims_count": len(disputed_claims),
            "cautionary_draft_previews_count": len(self.cautionary_previews),
            "semantic_expert_review_pending_count": len(self.semantic_handoffs),
        }

    def _materialize_nodes_from_tables(
        self,
        sources: List[Dict[str, Any]],
        slips: List[Dict[str, Any]],
        readings: List[Dict[str, Any]],
        claims: List[Dict[str, Any]],
        kus: List[Dict[str, Any]],
        excluded: List[Dict[str, Any]],
        mappings: List[Dict[str, Any]],
        tasks: List[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        """从分表生成统一节点视图供一致性校验"""
        node_list: List[Dict[str, Any]] = []

        for s in sources:
            sid = s.get("source_id") or s.get("id")
            node_list.append({"id": sid, "type": "SOURCE", **s})

        for sl in slips:
            sid = sl.get("id") or sl.get("slip_id")
            node_id = sid if str(sid).startswith("SLIP:") else f"SLIP:{sid}"
            node_list.append({"id": node_id, "type": "SLIP", **sl})

        for r in readings:
            rid = r.get("reading_id") or r.get("id")
            node_list.append({"id": rid, "type": "READING", **r})

        for c in claims:
            cid = c.get("claim_id") or c.get("id")
            node_id = cid if str(cid).startswith("CLAIM:") else f"CLAIM:{cid}"
            node_list.append({"id": node_id, "type": "CLAIM", **c})

        for k in kus:
            kid = k.get("knowledge_id") or k.get("id")
            node_id = kid if str(kid).startswith("KU:") else f"KU:{kid}"
            node_list.append({"id": node_id, "type": "KNOWLEDGE_UNIT", **k})

        for e in excluded:
            eid = e.get("excluded_uid") or e.get("id")
            node_id = eid if str(eid).startswith("EXCL:") else f"EXCL:{eid}"
            node_list.append({"id": node_id, "type": "EXCLUDED", **e})

        for m in mappings:
            mid = m.get("mapping_id") or m.get("id")
            node_id = mid if str(mid).startswith("MAP:") else f"MAP:{mid}"
            node_list.append({"id": node_id, "type": "MAPPING", **m})

        for t in tasks:
            tid = t.get("task_id") or t.get("id")
            node_id = tid if str(tid).startswith("TASK:") else f"TASK:{tid}"
            node_list.append({"id": node_id, "type": "TASK", **t})

        return node_list


def load_json_or_jsonl(path: Union[str, Path]) -> Union[List[Dict[str, Any]], Dict[str, Any]]:
    """加载 JSON 或 JSONL 文件"""
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"文件未找到: {p}")

    content = p.read_text(encoding="utf-8").strip()
    if not content:
        return []

    if content.startswith("{") or content.startswith("["):
        try:
            return json.loads(content)
        except json.JSONDecodeError:
            pass

    # 作为 JSONL 解析
    records = []
    for line in content.splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            records.append(json.loads(line))
    return records


def main():
    parser = argparse.ArgumentParser(description="遗产证据图谱与内容组织检验工具 (evidence-graph-content-organizer)")
    parser.add_argument("--graph-json", help="编译后的图谱 JSON 文件路径 (如 graph.v1.json)")
    parser.add_argument("--tables-dir", help="包含各分表 jsonl 的目录路径 (sources, slips, claims, kus...)")
    parser.add_argument("--config", help="可选自定义 schema 配置文件路径")
    parser.add_argument("--enable-game-mapping", action="store_true", default=False, help="显式开启游戏机制映射检查")
    parser.add_argument("--assets-dir", help="图像素材基础目录路径")
    parser.add_argument("--output", help="校验报告输出 JSON 路径")

    args = parser.parse_args()

    config = dict(DEFAULT_CONFIG)
    if args.config:
        cfg_path = Path(args.config)
        if cfg_path.exists():
            config.update(json.loads(cfg_path.read_text(encoding="utf-8")))

    if args.enable_game_mapping:
        config["enable_game_mapping"] = True

    dataset: Dict[str, Any] = {}

    if args.graph_json:
        g_data = load_json_or_jsonl(args.graph_json)
        if isinstance(g_data, dict):
            dataset.update(g_data)
        elif isinstance(g_data, list):
            dataset["nodes"] = g_data

    if args.tables_dir:
        td = Path(args.tables_dir)
        table_file_map = {
            "sources": ["sources.jsonl", "sources.json"],
            "slips": ["slips.jsonl", "slips.json"],
            "readings": ["readings.jsonl", "readings.json"],
            "claims": ["claims.jsonl", "claims.json"],
            "knowledge_units": ["knowledge_units.jsonl", "knowledge_units.json"],
            "excluded_old_numbers": ["excluded_old_numbers.jsonl", "excluded_old_numbers.json"],
            "lm_gm_mappings": ["lm_gm_mappings.jsonl", "lm_gm_mappings.json"],
            "game_tasks": ["game_tasks.jsonl", "game_tasks.json"],
        }
        for key, candidate_names in table_file_map.items():
            for name in candidate_names:
                fpath = td / name
                if fpath.exists():
                    dataset[key] = load_json_or_jsonl(fpath)
                    break

    if not dataset:
        parser.error("请提供 --graph-json 或 --tables-dir 指定数据源进行校验！")

    validator = EvidenceGraphValidator(
        config=config,
        assets_base_dir=Path(args.assets_dir) if args.assets_dir else None,
    )
    report = validator.validate_dataset(dataset)

    output_str = json.dumps(report, ensure_ascii=False, indent=2)
    if args.output:
        Path(args.output).write_text(output_str, encoding="utf-8")
        print(f"校验报告已写入: {args.output}")
    else:
        print(output_str)

    sys.exit(0 if report["status"] == "PASS" else 1)


if __name__ == "__main__":
    main()

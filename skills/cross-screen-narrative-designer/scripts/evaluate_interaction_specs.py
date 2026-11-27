#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
evaluate_interaction_specs.py
=============================
跨屏情境工具与双端交互叙事设计技能 (cross-screen-narrative-designer)
交互设计说明书与契约 Schema 用词与结构规范合规性校验器

【重要认识论声明与工具局限】
1. 本校验器采用基于正则表达式与子句前缀分析的启发式规则模式匹配，不可称为“精准语义识别”。
   启发式模式匹配无法完全理解深层语义脉络与复杂修辞结构，在复杂否定、学术引证与反例评述中
   存在误报与漏报边界，必须辅以人工审阅与设计复核。
2. 契约 Schema 校验仅用于验证 JSON 字段完整性与双端闭环状态机是否在语法层面结构闭合；
   契约结构必填绝不等于或假装交互设计质量、叙事沉浸感、人机视距舒适度或文化转译水准已获实证验证。

【核心校验职责】
1. 诊断说明书文本中违背 PC-09 / PC-10 的典型伪学术与设计倒错倾向：
   - PREMATURE_EVALUATION_CLAIM: 原型试用阶段早产断言已有效果（违背“旨在探索/拟用于验证”原则）；
   - METHODOLOGY_ALIENATION_AS_GAMEPLAY: 将后台考据方法机械异化为展厅观众拿手机对准大屏找茬对勘关卡（针对本展陈案例约束）；
   - MEDIA_AFFORDANCE_MISMATCH: 颠倒双屏媒介分工（大屏变静态PPT背景板，手机扛下所有重度3D与推演）；
   - UNHINGED_ORIGIN_OVERCLAIM: 虚假宣称跨屏技术由Netflix发明，或将研究目标跑偏为复刻网飞商业游戏；
   - DOGMATIC_GAMIFICATION_BAN: 原教旨主义硬禁游戏积分/线索等合理设计手段；
   - PSEUDO_SCIENTIFIC_SCALE_ABUSE: 探索性Demo阶段生搬硬套心理学严肃量表（如 Maggioni 历史认知量表）假造假设检验；
   - SITUATIONAL_TOOL_UNIVERSALITY_FALLACY: 将本项目对情境工具的特定偏好误写为所有跨屏系统的通用禁令。
2. 校验跨屏交互契约 JSON Schema 闭环完整性：
   - 包含输入动作、工具状态、主屏行动、双方反馈、身份切换、剧情状态、连接恢复 7 大关键闭环；
   - 确认硬件参数（4K、六轴IMU、线性触觉、私密音频）的可选性声明与降级兜底方案。
"""

import os
import sys
import re
import json
import argparse
from typing import List, Dict, Any, Optional, Tuple


# ==============================================================================
# 1. 规则诊断定义与正则表达式库
# ==============================================================================

DISCLAIMER_PREFIX_REGEX = re.compile(
    r"(?:绝不|严禁|禁止|避免|切忌|不可|不得|不断言|不应|不强制|而非|不将|杜绝|并非|不盲目|"
    r"绝不在|严禁在|不谎称|谎称|误以为|不设|不强套|不采用|不生搬硬套|不把|不得把|不机械|不以|"
    r"并未|尚未|不曾|未曾|不主张|不提倡|不赞成|无意|并不|不认为|绝非|不属于|并非绝对|"
    r"毋庸|无需|不盲求|并不认同|不认同|无须|反面案例|反面教材|反例|评委指出|评委批评|"
    r"学者批评|被批评|被驳斥|驳斥|澄清|辟谣|争议言论|谬误|不实传言|不实说法|例外|在特定研学|在严肃学术|专业研学|"
    r"研学|严肃游戏|允许|可允许|其他项目|教学场景|工作坊)"
)

DIAGNOSTIC_RULES = {
    "PREMATURE_EVALUATION_CLAIM": {
        "id": "RULE-CS-01",
        "name": "早产效果宣称 (Premature Evaluation Claim)",
        "severity": "ERROR",
        "description": "探索性原型Demo阶段违背实事求是原则，使用完成时态断言已产生教育或心理显著效果。",
        "patterns": [
            r"(?:已(?:经)?(?:有效)?|有效|显著|大幅)(?:提升|增强|促进|改善|证实|证明)(?:了)?(?:.*?(?:观众|用户|学生|参与者)的?)?(?:历史同理心|学习成效|史料批判思维|认知水平)",
            r"(?:实验证明|实证检验|测试结果|研究证实).*?(?:显著优于|表明.*显著提升)",
            r"(?:实证检验|假设检验).*?(?:显著效果|显著差异)"
        ],
        "remediation": "原型探索试用阶段必须严谨表述为“旨在探索/拟用于验证”，客观记录工具理解度、操作负担与参与表现，不预设既成结论。"
    },
    "METHODOLOGY_ALIENATION_AS_GAMEPLAY": {
        "id": "RULE-CS-02",
        "name": "史学考据方法异化为前台玩家对勘玩法 (Methodology Alienated as Gameplay)",
        "severity": "ERROR",
        "description": "在本课题文化遗产大众展陈中，将二重证据法等后台史料考据与策展知识工程方法，机械强塞成展厅普通观众拿着手机对准大屏找矛盾对勘的探案闯关游戏（此为本课题防范认知超载的案例约束，非否定历史研学类严肃游戏将文献对勘作为专业任务）。",
        "patterns": [
            r"(?:文简互勘|二重证据法|二重互勘)[^，,；;。！!\n]*?(?:张力呈现|找[^，,；;。！!\n]*?矛盾|对勘|闯关|玩法|关卡|解谜关|小游戏|玩家任务|交互行为)",
            r"(?:让|引导)观众[^，,；;。！!\n]*?(?:手机)[^，,；;。！!\n]*?(?:找.*?矛盾|互勘|对勘|考证闯关)",
            r"手机镜头对准大屏[^，,；;。！!\n]*?(?:找.*?矛盾|史实张力|震动反馈|对勘|提示)"
        ],
        "remediation": "在本课题南越木简大众展陈中，二重证据法作为后台内容考据、展板文本架构、展品与文献对照图谱的学术指导原则，严禁直接把方法论机械包装成观众端拿手机跟大屏对勘的闯关玩法。明确区分本展陈案例约束与学科通用规范。"
    },
    "MEDIA_AFFORDANCE_MISMATCH": {
        "id": "RULE-CS-03",
        "name": "双端媒介空间分工倒错 (Media Affordance Mismatch)",
        "severity": "ERROR",
        "description": "把大屏降格为被动播放文字的静态PPT或说明背景板，却将核心三维世界、复杂渲染与核心游戏操作全压在手持手机端。",
        "patterns": [
            r"大屏(?:仅作为|作为)?(?:静态|纯文字|播放文字|背景板|文字ppt|展示板)",
            r"手机承担全部(?:3D|三维|场景渲染|核心游戏场景)",
            r"大屏.*?(?:文字ppt|仅用于显示文献文字|静态说明牌)"
        ],
        "remediation": "大屏作为主视听沉浸、宏观历史环境与行动后果呈现载体；手机端承载情境工具（考古工具箱/古代简册/闲时导览）与个性化操作反馈。"
    },
    "UNHINGED_ORIGIN_OVERCLAIM": {
        "id": "RULE-CS-04",
        "name": "案例渊源夸大或目标跑偏 (Unhinged Origin Overclaim)",
        "severity": "ERROR",
        "description": "谎称跨屏互动技术由Netflix最早发明，或将研究目标错误表述为复制网飞商业恐怖游戏。",
        "patterns": [
            r"跨屏(?:技术|交互).*?(?:最早由Netflix|由Netflix发明|由网飞首创)",
            r"(?:课题|研究)目标是?(?:复制|复刻)网飞",
            r"(?:完全照搬|直接复制)Unhinged的(?:恐怖剧情|游戏关卡)"
        ],
        "remediation": "Netflix《Unhinged》(2026)仅作为当代双端跨屏交互机制的参照案例（吸收其扫码连接、手电筒体感与来电振动分流机制），研究宏观目标是文化遗产数字转译与活化。严禁虚构技术发明史。"
    },
    "DOGMATIC_GAMIFICATION_BAN": {
        "id": "RULE-CS-05",
        "name": "教条硬禁游戏激励机制 (Dogmatic Gamification Ban)",
        "severity": "WARNING",
        "description": "搞原教旨主义的“完全硬禁积分/激励”，将合理的游戏化参与手段视为绝对禁忌。",
        "patterns": [
            r"(?:坚决|完全|绝对|彻底)(?:硬禁|禁止|不含).*?(?:积分|游戏化|得分|倒计时)",
            r"交互任务中完全不含.*?积分"
        ],
        "remediation": "在互动展示中，合理的分值激励与线索反馈是维系观众参与度的常规手段。本项目偏重情境深度，但不能普遍禁止积分/线索/普通控制器等合理方案，应将项目偏好与通用方法明确区分。"
    },
    "PSEUDO_SCIENTIFIC_SCALE_ABUSE": {
        "id": "RULE-CS-06",
        "name": "伪科学认知量表滥用与虚构统计检验 (Pseudo-Scientific Cognitive Scale Abuse)",
        "severity": "ERROR",
        "description": "在低保真或探索性原型Demo阶段，凭空捏造心理学实验组/对照组，强套复杂量表（如 Maggioni 历史认知量表）与推断统计学假设检验以伪造教育/认知效果。（注：非普遍禁止技术性能、网络时延或常规可用性指标的合规统计检验）",
        "patterns": [
            r"Maggioni.*?(?:量表|Epistemic Cognition|历史认知)",
            r"(?:历史同理心|历史认识论|历史认知量表|史料批判思维|文化理解度).*?(?:独立样本\s*t\s*检验|Mann-Whitney\s*U\s*检验|方差分析ANOVA|假设检验|显著性差异)",
            r"(?:对照组\s*A.*?实验组\s*B|双盲实验组).*?(?:历史认知量表得分|认知水平|统计学显著性)"
        ],
        "remediation": "方案评价应按研究问题科学选择（可用性走查、SUS量表、UEQ、出声思考或定性回顾访谈），不强制套用心理学严肃量表搞虚假的假设检验；若是纯技术时延或性能测试，可在符合统计前提下规范实施检验。"
    },
    "SITUATIONAL_TOOL_UNIVERSALITY_FALLACY": {
        "id": "RULE-CS-07",
        "name": "情境工具通用禁令谬误 (Situational Tool Universality Fallacy)",
        "severity": "WARNING",
        "description": "把本项目将手机定义为情境工具的特定设计意图，误写为适用于所有跨屏交互系统的通用禁令（如宣称所有跨屏都绝对不准做普通控制器）。",
        "patterns": [
            r"所有跨屏(?:项目|系统|游戏)都(?:必须|严禁|绝对不能)(?:使用|设计为)?(?:普通|常规)?虚拟手柄",
            r"跨屏交互的通用法则(?:必须是|只能是)情境工具"
        ],
        "remediation": "必须明确：手持端设计为情境工具（随身工具箱/释文视窗/闲时导览）是针对本类文化遗产展陈项目的特定设计意图，而非所有跨屏项目的通用禁令。"
    }
}


# ==============================================================================
# 2. 文本规范审计器 (InteractionSpecAuditor)
# ==============================================================================

class InteractionSpecAuditor:
    """交互设计说明书用词与规范启发式规则校验器（非精准语义识别）"""

    def __init__(self, text: str):
        self.text = text
        self.lines = text.splitlines()

    def _is_inside_quotes_or_counterexample(self, line: str, match_start: int, match_end: int) -> bool:
        """检查匹配文本是否位于引号内部（引用反例/历史方案），或子句中包含反例引用引导词"""
        # 1. 检查是否在中文/英文引号内
        quote_pairs = [("“", "”"), ("‘", "’"), ("\"", "\""), ("'", "'")]
        for open_q, close_q in quote_pairs:
            left_text = line[:match_start]
            right_text = line[match_end:]
            if open_q == close_q:
                # 针对直引号，统计左侧出现次数是否为奇数
                if left_text.count(open_q) % 2 == 1 and right_text.count(close_q) >= 1:
                    return True
            else:
                last_open = left_text.rfind(open_q)
                last_close = left_text.rfind(close_q)
                if last_open > last_close:
                    next_close = right_text.find(close_q)
                    if next_close != -1:
                        return True

        # 2. 检查本行或前置上下文中是否包含批判/反例声明词或外部研学例外上下文
        preceding = line[:match_start]
        counterexample_markers = [
            "批评了", "驳斥了", "辟谣", "反面案例", "反例", "早期错误", "早期方案曾",
            "有人认为", "有人误以为", "不实流言", "不实传言", "争议言论", "错误倾向",
            "研学项目", "严肃游戏", "教学工作坊", "其他项目", "允许将", "可允许", "例外允许"
        ]
        if any(marker in preceding for marker in counterexample_markers):
            return True

        # 3. 检查匹配项之后紧随的否定/批判评价或转折回归本展陈上下文
        following = line[match_end:match_end + 60]
        counter_eval_markers = [
            "是不可取的", "已被摒弃", "并不属实", "是不切实际的", "予以坚决摒弃",
            "与史实不符", "予以纠偏", "需予以纠正", "属于误读",
            "但在本", "而本", "但在当前", "不同于本", "但在展厅", "但在本项目", "但在本展陈"
        ]
        if any(marker in following for marker in counter_eval_markers):
            return True

        return False

    def _has_disclaimer_in_clause(self, line: str, match_start: int, match_end: int) -> bool:
        """检查匹配位置所在的子句前缀是否含有否定/约束引导词，或处于引用反例上下文中"""
        if self._is_inside_quotes_or_counterexample(line, match_start, match_end):
            return True

        clause_start = 0
        for punct in [";", "；", "。", "！", "!", "?", "？", "\n"]:
            pos = line.rfind(punct, 0, match_start)
            if pos > clause_start:
                clause_start = pos + 1
        preceding = line[clause_start:match_start]
        return bool(DISCLAIMER_PREFIX_REGEX.search(preceding))

    def audit(self) -> List[Dict[str, Any]]:
        """执行全量启发式合规诊断，返回发现的缺陷清单"""
        findings = []
        for line_idx, line in enumerate(self.lines, start=1):
            stripped = line.strip()
            if not stripped or stripped.startswith("#"):
                continue

            for rule_code, rule_info in DIAGNOSTIC_RULES.items():
                for pattern in rule_info["patterns"]:
                    matches = list(re.finditer(pattern, line, re.IGNORECASE))
                    for m in matches:
                        # 检查子句是否属于合规声明/约束性否定描述或反例引用
                        if self._has_disclaimer_in_clause(line, m.start(), m.end()):
                            continue

                        matched_snippet = m.group(0)
                        findings.append({
                            "rule_code": rule_code,
                            "rule_id": rule_info["id"],
                            "rule_name": rule_info["name"],
                            "severity": rule_info["severity"],
                            "line": line_idx,
                            "matched_text": matched_snippet,
                            "context": line.strip(),
                            "description": rule_info["description"],
                            "remediation": rule_info["remediation"]
                        })
        return findings


# ==============================================================================
# 3. 跨屏交互契约与闭环 Schema 校验器 (InteractionContractValidator)
# ==============================================================================

REQUIRED_CLOSED_LOOP_KEYS = [
    "input_action",        # 交互动作输入
    "tool_state",          # 工具状态
    "big_screen_action",   # 主屏行动响应
    "dual_feedback",       # 双方反馈（手机端触觉/视听/近场声效，大屏视听）
    "identity_switch",     # 身份/情境切换
    "narrative_state",     # 剧情状态与史料对应
    "connection_recovery"  # 连接恢复/重连与离线容错策略
]

ALLOWED_TOOL_STATES = [
    "idle_navigation",            # 闲时指向与基础导览
    "modern_archaeological_tool", # 现代考古情境工具（勘测工具箱、清理刷、高清放大镜）
    "ancient_slip_viewer",        # 古代简册释文视窗与属吏文书
    "reconnecting"                # 断线重连与容错态
]


class InteractionContractValidator:
    """跨屏交互契约闭环校验器（验证语法契约完备性，非设计质量验证）"""

    def __init__(self, contract_data: Optional[Dict[str, Any]] = None, data: Optional[Dict[str, Any]] = None):
        self.data = contract_data if contract_data is not None else (data if data is not None else {})
        self.structural_completeness = False
        self.design_quality_verified = False
        self.epistemic_disclaimer = (
            "契约结构必填校验仅验证 JSON Schema 字段与闭环状态机是否在语法层面完整闭合，"
            "手势触控与滑动为合规替代方案，陀螺仪非必备；"
            "但契约结构必填通过，绝不等于或假装交互叙事质量、用户体验舒适度、视线交替疲劳度或文化转译水准已获实证验证。"
            "不能以全量数据结构真就断言用户体验达标，实际设计体验仍需通过可用性走查与真实用户测试逐步检验。"
        )

    def validate(self) -> Tuple[bool, List[Dict[str, Any]]]:
        """校验契约完整性与闭环约束"""
        issues = []

        # 1. 检查根节点结构
        if not isinstance(self.data, dict):
            self.structural_completeness = False
            return False, [{"severity": "ERROR", "code": "ROOT_NOT_DICT", "message": "契约数据根节点必须为 JSON 对象"}]

        # 2. 检查设备分工角色与硬件参数可选性
        device_roles = self.data.get("device_roles")
        if not device_roles or not isinstance(device_roles, dict):
            issues.append({
                "severity": "ERROR",
                "code": "MISSING_DEVICE_ROLES",
                "message": "缺少 device_roles 定义（必须明确界定 big_screen 与 handheld_phone 分工）"
            })
        else:
            big_screen = device_roles.get("big_screen", {})
            phone = device_roles.get("handheld_phone", {}) or device_roles.get("phone", {})

            # 检验大屏职责：必须为世界呈现/视听沉浸
            bs_role = str(big_screen.get("primary_responsibility", "") or big_screen.get("role", ""))
            if "静态" in bs_role or "ppt" in bs_role.lower():
                issues.append({
                    "severity": "ERROR",
                    "code": "MEDIA_AFFORDANCE_MISMATCH",
                    "message": "大屏主要职责不可为静态说明板或文字PPT，必须承载沉浸场景与宏观世界。"
                })

            # 检验手机职责：必须为情境工具与控制器
            ph_role = str(phone.get("primary_responsibility", "") or phone.get("role", ""))
            if not any(k in ph_role for k in ["情境工具", "工具箱", "控制器", "释文", "导览", "contextual_tool"]):
                issues.append({
                    "severity": "WARNING",
                    "code": "HANDHELD_ROLE_VAGUE",
                    "message": "手机端主要职责描述应明确涵盖情境工具（考古工具箱/古代简册/闲时导览）与操作输入。"
                })

            # 检验硬件能力可选性说明（4K、六轴IMU、线性触觉、私密音频不能强制为跨屏必备；手势触控为合规替代方案）
            input_types = phone.get("input_types", []) or phone.get("optional_sensors", [])
            if any(t in str(input_types) for t in ["Gyroscope", "Haptic", "IMU", "six_axis_imu", "linear_haptics"]):
                # 若使用了高级传感器，检查是否具备平台降级或可选性说明
                fallback = phone.get("fallback_strategy") or phone.get("fallback_strategies") or phone.get("graceful_degradation")
                if not fallback and not phone.get("optional_sensors"):
                    issues.append({
                        "severity": "INFO",
                        "code": "OPTIONAL_SENSOR_FALLBACK_RECOMMENDED",
                        "message": "手持端调用陀螺仪/触觉马达时，建议在契约中声明平台降级策略（如 iOS Safari 不支持 Vibration API，需降级为屏幕光晕或视觉微震；手势触控为合规替代）"
                    })

        # 3. 检查闭环流 (interaction_loops)
        loops = self.data.get("interaction_loops", [])
        if not loops or not isinstance(loops, list):
            issues.append({
                "severity": "ERROR",
                "code": "MISSING_INTERACTION_LOOPS",
                "message": "契约中必须包含 interaction_loops 列表，用以定义端到端交互闭环"
            })
        else:
            for idx, loop in enumerate(loops):
                loop_id = loop.get("loop_id", f"loop_{idx}")
                for key in REQUIRED_CLOSED_LOOP_KEYS:
                    if key not in loop:
                        issues.append({
                            "severity": "ERROR",
                            "code": "INCOMPLETE_CLOSED_LOOP",
                            "message": f"闭环 [{loop_id}] 缺少关键闭环要素: '{key}'"
                        })

                # 校验工具状态有效性
                ts = loop.get("tool_state", {}).get("state_code")
                if ts and ts not in ALLOWED_TOOL_STATES:
                    issues.append({
                        "severity": "WARNING",
                        "code": "UNRECOGNIZED_TOOL_STATE",
                        "message": f"闭环 [{loop_id}] 工具状态 '{ts}' 不在推荐标准状态集中 ({', '.join(ALLOWED_TOOL_STATES)})"
                    })

                # 校验双方反馈
                feedback = loop.get("dual_feedback", {})
                if not isinstance(feedback, dict) or "handheld_feedback" not in feedback or "big_screen_feedback" not in feedback:
                    issues.append({
                        "severity": "ERROR",
                        "code": "ASYMMETRIC_FEEDBACK",
                        "message": f"闭环 [{loop_id}] dual_feedback 必须同时包含 handheld_feedback 与 big_screen_feedback"
                    })

                # 校验断线恢复
                recovery = loop.get("connection_recovery")
                if not recovery:
                    issues.append({
                        "severity": "ERROR",
                        "code": "MISSING_RECOVERY_STRATEGY",
                        "message": f"闭环 [{loop_id}] 缺少 connection_recovery 策略定义"
                    })

        # 4. 检查评价方案（按研究问题选择，不强制SUS，不普遍禁止统计检验）
        eval_plan = self.data.get("evaluation_plan", {})
        if eval_plan:
            eval_type = str(eval_plan.get("type", ""))
            claims = str(eval_plan.get("claims", ""))

            # 仅在强套心理学认知量表（如 Maggioni）伪造历史认知效果时报警
            if "maggioni" in eval_type.lower() or ("认知量表" in eval_type and "假设检验" in eval_type):
                issues.append({
                    "severity": "ERROR",
                    "code": "PSEUDO_SCIENTIFIC_SCALE_ABUSE",
                    "message": "原型Demo评估方案禁止盲目引入心理学历史认知量表（如 Maggioni 量表）伪造认知效果；评估方案应按探索性研究问题科学选择（如可用性走查、SUS、UEQ或定性访谈）"
                })

            if any(k in claims for k in ["显著提升", "已有效提高", "实证证明", "大幅改善"]):
                issues.append({
                    "severity": "ERROR",
                    "code": "PREMATURE_EVALUATION_CLAIM",
                    "message": "原型Demo评估断言不可使用完成时态宣称已有显著效果，必须表述为'旨在探索/拟用于验证'"
                })

        is_valid = not any(issue["severity"] == "ERROR" for issue in issues)
        self.structural_completeness = is_valid
        return is_valid, issues


# ==============================================================================
# 4. 规范参考模板生成器 (Standard Template Generator)
# ==============================================================================

def generate_standard_spec_template() -> str:
    """生成符合规范的跨屏交互设计说明书参考模板"""
    return """# 南越木简跨屏情境工具与双端交互叙事设计说明书 (规范参考模板)

## 1. 设计定位与研究意图
- **宏观目标**：以文化遗产数字化转译与活化为导向，探索出土木简文字遗产的跨屏叙事表达。
- **媒介分工核心意图**：
  - **大屏（公共视听与宏观叙事）**：呈现沉浸式历史环境、南越国宫署建筑、角色行动演进与宏观视听反馈。
  - **手机端（情境工具与手持控制器）**：充当随身便携的现代考古工具箱（勘测定位、清理刷、放大镜）、古代简册释文视窗；在未激活专门工具时，提供指向、选择和基础漫游导览。
  - *注：将手机定义为情境工具属于本类展陈项目的特定设计意图，并非对所有跨屏通用游戏手柄模式的普遍否定。*

## 2. 当代案例机制借鉴 (Netflix《Unhinged》)
依据公开报道与评介来源（[79] SEPPALA T J. Survive the night in Unhinged—everything you need to know[EB/OL]. 2026-06-30）：
- **官方已核实机制**：Night School Studio 开发的《Unhinged》(2026) 中，玩家通过扫描大屏二维码连接手机，以手机物理移动控制游戏中角色的手电筒照明方向；当触发来电或短信时，手机独立承担响铃、振动及近场通话语音播放，电视大屏则承载视觉渲染与环境音效。
- **拟议设计与机制抽象**：借鉴其轻量扫码配对与多端感官分流机制，将其转译为南越木简的文化展陈情境工具；
- **批判性边界与防范虚构**：
  - 严禁宣称跨屏技术最早由Netflix发明（历史上已有Wii U、Jackbox等前例）；
  - 剔除商业惊悚悬疑题材与固定逃生任务，保留文化展陈的开放式探索自由度；
  - 《Unhinged》底层通信协议细节官方未公开，本项目采用WebSocket链路属于本课题的工程实现假定（[待核 / 拟议机制]）。

## 3. 双端媒介参数与硬件可供性（实测与可选原则）
- **大屏显示规格**：主流高清/4K商用显示屏或工程投影机均可，根据展厅视距自适应适配，4K非硬性必备门槛；
- **手持端传感器与降级策略**：
  - 六轴IMU（陀螺仪/加速度计）、触觉振动与近场音频属于**可选增强特性**；
  - 平台兼容实测约束：iOS Safari 不支持 Vibration API，且 DeviceOrientationEvent 需用户显式手势授权；
  - 降级兜底方案：在不支持振动的设备上降级为屏幕微弱光晕/微动画提示；在陀螺仪未授权或不可用时，降级为屏幕滑动拖拽（Touch Drag）操纵。

## 4. 史学考据与前台交互的边界界定
- **二重证据法的方法论定位**：王国维提出的二重证据法（出土木简与《史记》《汉书》传世文献互证），严格作为后台史料考据、展项知识图谱单元组织与故事脚本编撰的学术方法。
- **案例约束辨析**：在本课题南越木简短时大众展陈中，不将历史考据包装为让普通观众拿手机对准大屏找史实矛盾的互勘闯关游戏，以防展厅认知超载。*（注：此为本展陈案例特定约束，非否定高校历史研学解谜等严肃游戏将史料对勘设为核心任务）*。

## 5. 跨屏交互动作闭环 (Closed Loop)
1. **动作输入 (Input Action)**：观众在手机端进行触控滑动、点按或轻微陀螺仪指向（若平台支持）。
2. **工具状态 (Tool State)**：手机从“闲时导览态”无缝切换至“现代考古工具态”或“古代简册释文态”。
3. **主屏行动 (Big Screen Action)**：大屏主角根据手机指令同步移动、挥动探铲或展开简牍，场景光影变化。
4. **双方反馈 (Dual Feedback)**：手机端产生局部轻微触觉反馈（或视觉光晕降级）与近场音效，大屏产生环境全景音效与视效演进。
5. **身份切换 (Identity Switch)**：伴随剧情演进，用户视角在“现代考古勘测学徒”与“古代南越文书属吏”之间自然流转。
6. **剧情状态 (Narrative State)**：大屏推进至对应木简发现或公文处置历史剧情分支。
7. **连接恢复 (Connection Recovery)**：网络波动断线时，大屏提示暂停等待，手机显示房间重连码，重连后由服务端自动恢复断点状态。

## 6. 原型Demo探索性评估规划
- **阶段界定**：本系统当前为探索性原型 Demo，旨在探索双端协同的可用性与文化叙事可行性，拟用于验证工具识别度与操作负荷。
- **实事求是表述**：严禁在未广泛落地前谎称“已显著提升了观众的历史同理心或学习成效”。
- **按研究问题选择评估方法**：
  - 操作上手度：可选用系统可用性量表 (SUS) 或用户体验问卷 (UEQ)；
  - 认知与视线负荷：结合出声思考法与启发式走查，记录观众双屏交替疲劳度；
  - 文化理解质性反馈：开展回顾性半结构化访谈；
  - 技术性能指标：针对网络通信时延，可在严格控制变量前提下合规实施统计检验；
  - 严禁生搬硬套 Maggioni 历史认知量表伪造假显著性检验。
"""


def generate_standard_contract_json() -> Dict[str, Any]:
    """生成符合规范的跨屏交互契约 JSON 样例"""
    return {
        "project_name": "南越木简跨屏情境工具展示系统",
        "macro_objective": "文化遗产数字化转译与活化",
        "case_reference": {
            "name": "Netflix Unhinged (2026)",
            "developer": "Night School Studio",
            "citation": "[79] SEPPALA T J. Survive the night in Unhinged (2026-06-30)",
            "verified_mechanisms": ["二维码扫码即连", "手机移动控制手电筒方向", "来电振动与声音近场分流"],
            "proposed_adaptations": ["转译为严肃文化遗产情境工具", "开放式漫游取代线性逃生"],
            "unverified_assumptions": "[待核] 底层网络协议未公开，本项目拟假定使用 WebSocket 链路",
            "design_boundary": "作为当代机制参照，不照搬恐怖题材，保持开放式探索"
        },
        "device_roles": {
            "big_screen": {
                "display_type": "Responsive 1080p - 4K Display / Projector (4K is optional, not mandatory)",
                "primary_responsibility": "呈现沉浸式历史环境、宏观宫署场景、角色行动结果与全景声效",
                "forbidden_roles": ["纯文字PPT背景板", "静态无响应说明牌"]
            },
            "handheld_phone": {
                "primary_inputs": ["Multi-touch"],
                "optional_sensors": ["Gyroscope", "Haptic Engine"],
                "platform_notes": "iOS Safari 不支持 Vibration API；陀螺仪需手势显式权限授权",
                "fallback_strategies": {
                    "haptic_fallback": "屏幕微弱呼吸光晕与工具点击提示音",
                    "imu_fallback": "触控屏拖拽 (Touch Drag) 与虚拟操纵杆（手势触控为合规替代方案）",
                    "permission_denied_guidance": "当系统捕获用户在移动端拒绝运动权限时，界面激活轻提示浮层告知已切换为触屏滑动勘测（并指引可选设置路径），保障降级闭环可理解与交互不中断",
                    "audio_fallback": "手持屏幕气泡字幕提示"
                },
                "primary_responsibility": "作为手持控制器与情境工具（现代考古工具箱、古代简册释文视窗、闲时基础导览）",
                "design_nature": "针对本遗产展示项目的特定设计意图，而非全行业通用禁令"
            }
        },
        "interaction_loops": [
            {
                "loop_id": "loop_01_archaeology_excavation",
                "narrative_context": "广州南越国宫署遗址渗水井发掘现场",
                "identity_switch": {
                    "current_identity": "modern_archaeologist",
                    "role_desc": "现代考古队员"
                },
                "input_action": {
                    "type": "touch_drag",
                    "target": "soil_cleaning_brush",
                    "description": "观众在手机端拖拽清理刷清除木简附着泥土"
                },
                "tool_state": {
                    "state_code": "modern_archaeological_tool",
                    "active_tool": "excavation_soft_brush",
                    "previous_state": "idle_navigation"
                },
                "big_screen_action": {
                    "animation": "mud_clearing_realtime_reveal",
                    "camera": "close_up_well_trench",
                    "description": "大屏同步展现水井底层木简浮现的三维动态过程"
                },
                "dual_feedback": {
                    "handheld_feedback": "细微触觉振动反馈（iOS端降级为微弱呼吸光晕）与刷刷摩擦音",
                    "big_screen_feedback": "水井滴水环境音效与泥土剥落视效"
                },
                "narrative_state": {
                    "discovered_artifact_id": "NY_SLIP_001",
                    "slip_title": "南越国‘第十七简’",
                    "next_stage": "ancient_reconstruction"
                },
                "connection_recovery": {
                    "heartbeat_interval_ms": 2000,
                    "timeout_ms": 6000,
                    "on_disconnect": "pause_game_and_show_reconnect_pin",
                    "state_preservation": "server_synced_cursor"
                }
            },
            {
                "loop_id": "loop_02_ancient_slip_reading",
                "narrative_context": "赵佗南越王宫典书署公文核验",
                "identity_switch": {
                    "current_identity": "ancient_scribe",
                    "role_desc": "南越国掌管文书的属吏"
                },
                "input_action": {
                    "type": "horizontal_swipe",
                    "target": "bamboo_slip_scroll",
                    "description": "左右滑动展开木简原木墨迹与释文比对"
                },
                "tool_state": {
                    "state_code": "ancient_slip_viewer",
                    "active_tool": "official_archive_scroll",
                    "previous_state": "idle_navigation"
                },
                "big_screen_action": {
                    "animation": "palace_interior_scribes_working",
                    "camera": "wide_angle_palace_court",
                    "description": "大屏展现南越王宫内属吏根据文书批复调度物资的历史场景"
                },
                "dual_feedback": {
                    "handheld_feedback": "竹简展开卡顿触感（或动画提示）与翻卷音效",
                    "big_screen_feedback": "编钟低回雅乐与庭院风声"
                },
                "narrative_state": {
                    "record_type": "administrative_accounting",
                    "historical_fact": "南越国设内官、用帝王年号之基层实证",
                    "next_stage": "idle_navigation"
                },
                "connection_recovery": {
                    "heartbeat_interval_ms": 2000,
                    "timeout_ms": 6000,
                    "on_disconnect": "pause_game_and_show_reconnect_pin",
                    "state_preservation": "server_synced_cursor"
                }
            }
        ],
        "evaluation_plan": {
            "stage": "exploratory_demo_prototype",
            "type": "problem_driven_usability_and_qualitative_walkthrough",
            "claims": "旨在探索双屏分工的交互可行性，拟用于检验工具识别度与操作负荷",
            "metrics": [
                "操作易用性：System Usability Scale (SUS) 或 UEQ 简化维度（可选）",
                "任务理解：工具用途识别完成时长 (Time on Task)",
                "双屏视线切换频率与主观负荷自评 (NASA-TLX部分简化题项)",
                "回顾性访谈对文化内容理解的质性反馈",
                "技术链路基准：局域网 WebSocket 交互时延分布"
            ]
        }
    }


# ==============================================================================
# 5. CLI 入口逻辑
# ==============================================================================

def main():
    parser = argparse.ArgumentParser(
        description="跨屏情境工具与交互叙事说明书规范合规性校验器 (cross-screen-narrative-designer)"
    )
    parser.add_argument("--spec", help="待审计的交互设计说明书文稿路径 (Markdown/Text)")
    parser.add_argument("--contract", help="待校验的跨屏交互契约 JSON 路径")
    parser.add_argument("--generate-template", action="store_true", help="打印标准合规交互说明书模板")
    parser.add_argument("--generate-contract", action="store_true", help="打印标准合规交互契约 JSON")
    parser.add_argument("--json", action="store_true", help="以结构化 JSON 输出审计报告")
    parser.add_argument("--strict", action="store_true", help="严格模式：发现 WARNING 亦视为失败")

    args = parser.parse_args()

    if args.generate_template:
        print(generate_standard_spec_template())
        sys.exit(0)

    if args.generate_contract:
        print(json.dumps(generate_standard_contract_json(), ensure_ascii=False, indent=2))
        sys.exit(0)

    if not args.spec and not args.contract:
        parser.print_help()
        sys.exit(1)

    all_errors = 0
    all_warnings = 0
    report = {
        "summary": {
            "errors": 0,
            "warnings": 0,
            "status": "PASS",
            "structural_completeness": True,
            "design_quality_verified": False
        },
        "epistemic_notice": {
            "matcher_type": "heuristic_regex_clause_checker",
            "is_precise_semantic_recognition": False,
            "contract_completeness_equals_design_quality": False,
            "statement": "本工具为启发式规则校验器，不可称为精准语义识别；契约必填校验仅代表Schema结构闭合，绝不代表实际交互设计质量已获验证。"
        },
        "spec_findings": [],
        "contract_findings": []
    }

    # 1. 执行说明书文本审计
    if args.spec:
        if not os.path.exists(args.spec):
            print(f"错误: 指定的说明书文件不存在: {args.spec}", file=sys.stderr)
            sys.exit(2)
        with open(args.spec, "r", encoding="utf-8") as f:
            content = f.read()
        auditor = InteractionSpecAuditor(content)
        spec_findings = auditor.audit()
        report["spec_findings"] = spec_findings
        for f in spec_findings:
            if f["severity"] == "ERROR":
                all_errors += 1
            else:
                all_warnings += 1

    # 2. 执行契约 JSON 校验
    if args.contract:
        if not os.path.exists(args.contract):
            print(f"错误: 指定的契约文件不存在: {args.contract}", file=sys.stderr)
            sys.exit(2)
        try:
            with open(args.contract, "r", encoding="utf-8") as f:
                cdata = json.load(f)
        except Exception as e:
            print(f"错误: 无法解析 JSON 契约文件: {e}", file=sys.stderr)
            sys.exit(2)
        validator = InteractionContractValidator(cdata)
        is_valid, contract_findings = validator.validate()
        report["contract_findings"] = contract_findings
        report["summary"]["structural_completeness"] = is_valid
        for f in contract_findings:
            if f["severity"] == "ERROR":
                all_errors += 1
            else:
                all_warnings += 1

    report["summary"]["errors"] = all_errors
    report["summary"]["warnings"] = all_warnings

    if all_errors > 0 or (args.strict and all_warnings > 0):
        report["summary"]["status"] = "FAIL"
    else:
        report["summary"]["status"] = "PASS"

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print("=" * 70)
        print("跨屏情境工具与交互叙事设计规范审计报告 (启发式规则审计模式)")
        print("=" * 70)
        print(f"总错误数 (ERROR):   {all_errors}")
        print(f"总警告数 (WARNING): {all_warnings}")
        print(f"契约结构完备状态:   {'COMPLETE' if report['summary']['structural_completeness'] else 'INCOMPLETE'}")
        print(f"综合审计判定:       {report['summary']['status']}")
        print("-" * 70)
        print("【审定声明与认识论边界】")
        print("1. 本校验器采用启发式正则模式匹配与子句分析，绝对不可称为“精准语义识别”；")
        print("2. 契约校验通过仅代表 JSON 契约字段结构完备与闭环闭合，绝对不代表交互设计质量、")
        print("   视线转移疲劳度或文化转译深度已获实证验证，仍须依托真实原型测试。")
        print("-" * 70)

        if report["spec_findings"]:
            print("【说明书文本缺陷清单】:")
            for item in report["spec_findings"]:
                print(f"  [{item['severity']}] 行 {item['line']} | {item['rule_name']} ({item['rule_id']})")
                print(f"    匹配文句: \"{item['matched_text']}\"")
                print(f"    整改建议: {item['remediation']}")
                print()

        if report["contract_findings"]:
            print("【契约 Schema 缺陷清单】:")
            for item in report["contract_findings"]:
                print(f"  [{item['severity']}] 代码: {item['code']} | 描述: {item['message']}")
                print()

        print("=" * 70)

    if report["summary"]["status"] == "FAIL":
        sys.exit(1)
    else:
        sys.exit(0)


if __name__ == "__main__":
    main()

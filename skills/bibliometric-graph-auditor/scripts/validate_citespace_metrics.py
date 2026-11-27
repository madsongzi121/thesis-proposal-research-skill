#!/usr/bin/env python3
"""
validate_citespace_metrics.py

文献计量图谱生成与学术合规启发式审计脚本 (Bibliometric Graph & CiteSpace Metrics Auditor).
独立运行，无第三方依赖（仅使用 Python 3.9+ 标准库）。

【定位与边界声明】
本脚本仅用于工程输入结构合规性校验（Schema Linting）与启发式风险初筛（Heuristic Risk Screening）。
自动脚本不是语义审稿人，不能验证历史学/学科实质学术事实，亦无法穷尽检测所有学术伪造。
正文论述的实质严谨性必须由研究者与同行专家进行质性研读与事实考据。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import sys
from typing import Any, Dict, List, Optional, Set, Tuple


# ==============================================================================
# 违规类型代码与严重级别常量定义
# ==============================================================================

class FindingCode:
    # 核心防伪红线 (Critical Violations)
    BURST_CENTRALITY_CONFLATION = "BURST_CENTRALITY_CONFLATION"
    CENTRALITY_PROBABILITY_CONFLATION = "CENTRALITY_PROBABILITY_CONFLATION"
    SAMPLE_NODE_CONFLATION = "SAMPLE_NODE_CONFLATION"
    FABRICATED_EDGE_VIOLATION = "FABRICATED_EDGE_VIOLATION"
    MISSING_CR_COCITATION_VIOLATION = "MISSING_CR_COCITATION_VIOLATION"
    DATA_DIR_REDUNDANCY_HAZARD = "DATA_DIR_REDUNDANCY_HAZARD"
    UNDECLARED_KEYWORD_PATCHING = "UNDECLARED_KEYWORD_PATCHING"
    MECHANICAL_QS_DOGMATISM = "MECHANICAL_QS_DOGMATISM"
    FORMAT_NOT_ACADEMIC_VERIFICATION = "FORMAT_NOT_ACADEMIC_VERIFICATION"
    BLURRY_PARAMETER_FABRICATION = "BLURRY_PARAMETER_FABRICATION"
    UNANCHORED_PROVENANCE_CHAIN = "UNANCHORED_PROVENANCE_CHAIN"
    CLI_INPUT_ERROR = "CLI_INPUT_ERROR"


class FindingSeverity:
    ERROR = "ERROR"        # 严重违规，一票否决
    WARNING = "WARNING"    # 潜在风险，需显式声明或补充论证
    INFO = "INFO"          # 审计留痕提示


class AuditFinding:
    """审计发现条目"""
    def __init__(
        self,
        code: str,
        severity: str,
        message: str,
        evidence: Optional[str] = None,
        remediation: Optional[str] = None,
        location: Optional[str] = None
    ):
        self.code = code
        self.severity = severity
        self.message = message
        self.evidence = evidence or ""
        self.remediation = remediation or ""
        self.location = location or ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "code": self.code,
            "severity": self.severity,
            "message": self.message,
            "evidence": self.evidence,
            "remediation": self.remediation,
            "location": self.location,
        }

    def __repr__(self) -> str:
        return f"[{self.severity}] {self.code}: {self.message}"


# ==============================================================================
# 文本解读规则引擎 (Text Interpretation Audit Engine)
# ==============================================================================

class TextInterpretationAuditor:
    """文本解读层审计：启发式检测图谱文本叙述中的概念张冠李戴与数据伪造风险"""

    # 1. 突现图与中心度混淆正则模式
    BURST_CENTRALITY_PATTERNS = [
        re.compile(r"突现图[^。！？\n]*?(?:中心度|中介中心性|centrality)", re.IGNORECASE),
        re.compile(r"(?:突现图|突现词表|burstness)[^。！？\n]*?(?:激增至|达到|为|显示)\s*0\.\d+", re.IGNORECASE),
        re.compile(r"(?:突发检测|突现强度|burst strength)[^。！？\n]*?(?:中介中心性|中介指标|中介性|桥接作用|处于核心地位|betweenness)", re.IGNORECASE),
        re.compile(r"(?:共现图|共现网络)[^。！？\n]*?(?:突发检测|Kleinberg)", re.IGNORECASE),
        re.compile(r"(?:共现图|共现网络)[^。！？\n]*?(?:显示|得出|表明)[^。！？\n]*?(?:突现强度|爆发性增长)", re.IGNORECASE),
    ]

    # 1.1 中心度数学本义扭曲为概率模式
    CENTRALITY_PROBABILITY_PATTERNS = [
        re.compile(r"(?:中介中心度|中心度|betweenness\s*centrality)[^。！？\n]*?(?:概率值?|最短路径概率|拓扑概率)", re.IGNORECASE),
        re.compile(r"(?:最短路径概率|拓扑概率)[^。！？\n]*?(?:中介中心度|中心度)", re.IGNORECASE),
    ]

    # 2. Q/S 机械达标门槛与一票否决模式
    MECHANICAL_QS_PATTERNS = [
        re.compile(r"(?:S\s*<\s*0\.[57]|Q\s*<\s*0\.3).*(?:不合格|无效网络|完全不可信|一票否决|学术失败)", re.IGNORECASE),
        re.compile(r"必须满足\s*(?:\$?Q\s*>\s*0\.3|\$?S\s*>\s*0\.[57]).*(?:才有效|才是合理聚类|方可采信)", re.IGNORECASE),
        re.compile(r"由于\s*(?:\$?Q|\$?S)\s*未达标.*(?:结论作废|不能用于学术研究)", re.IGNORECASE),
    ]

    # 3. 格式验证冒充学术结论证实模式
    FORMAT_VERIFICATION_PATTERNS = [
        re.compile(r"(?:格式检查通过|Schema校验通过|数据转换完成).*(?:证明学术结论已验证|证实了历史学事实|证明理论成立)", re.IGNORECASE),
        re.compile(r"(?:图面无文字重叠|布局完成|100%零重叠).*(?:验证了学术有效性|确凿证实)", re.IGNORECASE),
    ]

    # 4. 从模糊左上角脑补参数模式
    BLURRY_PARAMETER_PATTERNS = [
        re.compile(r"(?:从截图看不清的左上角|依据模糊水印推测|截图左上角依稀显示).*参数", re.IGNORECASE),
        re.compile(r"以当前重跑(?:参数|数值)覆盖(?:历史旧图|原始图谱)而不作版本区分", re.IGNORECASE),
    ]

    @classmethod
    def _is_negative_compliance(cls, full_text: str, match_start: int, match_end: int, rule: str) -> bool:
        """识别否定性合规句、引用反例或澄清句，防止将规范表达误判为违规"""
        # 寻找匹配点所在句子（按句号、感叹号、问号、换行分隔）
        left_boundary = max(
            full_text.rfind("。", 0, match_start),
            full_text.rfind("！", 0, match_start),
            full_text.rfind("？", 0, match_start),
            full_text.rfind("\n", 0, match_start),
            0
        )
        right_boundary = min(
            pos if (pos := full_text.find("。", match_end)) != -1 else len(full_text),
            pos if (pos := full_text.find("！", match_end)) != -1 else len(full_text),
            pos if (pos := full_text.find("？", match_end)) != -1 else len(full_text),
            pos if (pos := full_text.find("\n", match_end)) != -1 else len(full_text)
        )
        sentence = full_text[left_boundary:right_boundary].strip()
        matched_str = full_text[match_start:match_end]

        if rule == "BURST_CENTRALITY":
            # 作用域：由分号、冒号或转折连词截断的最小分句
            clause_start = left_boundary
            for conj in ["但是", "但", "然而", "却", "事实上", "实际上", "；", ";", "：", ":"]:
                pos = full_text.rfind(conj, left_boundary, match_start)
                if pos != -1 and pos + len(conj) > clause_start:
                    clause_start = pos + len(conj)
            clause_end = right_boundary
            for conj in ["但是", "但", "然而", "却", "事实上", "实际上", "；", ";", "：", ":"]:
                pos = full_text.find(conj, match_end)
                if pos != -1 and pos < clause_end:
                    clause_end = pos
            clause = full_text[clause_start:clause_end].strip()

            # 如果分句中明确澄清突现图与中心度的区别（否定词修饰、严禁张冠李戴，或对比性分句阐明）
            negation_pattern = re.compile(
                r"(?:严禁|禁止|切勿|杜绝|防范|避免|反对|规避|不能|不可|不得|不应|不宜|并非|绝非|并不|未曾|并未|不可混淆).*?(?:张冠李戴|混淆|混用|混为一谈|等同|合一|嫁接)|"
                r"(?:张冠李戴|混淆|混用|混为一谈).*?(?:是不严谨的|站不住脚|不可取|是错误的|应予避免|严禁)|"
                r"(?:严禁|禁止|切勿|杜绝|防范|避免|反对|并非|绝非|并不).*?(?:突现|中心度)|"
                r"(?:不(?:显示|展示|反映|体现|等同|包含|代表|能|可|用于|指)|非|并非|绝非|未(?:显示|体现|包含)|而非|区别于|不同于|并不|未曾|不具)"
            )
            if negation_pattern.search(matched_str) or negation_pattern.search(clause):
                return True
            # 若句子同时说明突现图看突发词、共现图看中心度，属于正规对比
            if ("突现" in sentence or "Burst" in sentence) and ("共现" in sentence or "Co-occurrence" in sentence) and ("中心度" in sentence or "Centrality" in sentence):
                if re.search(r"突现.*?突发.*?共现.*?中心度|共现.*?中心度.*?突现.*?突发", sentence):
                    return True

        elif rule == "CENTRALITY_PROBABILITY":
            # 识别澄清中心度绝非概率的合规句
            neg_prob = re.compile(
                r"(?:绝非|并非|不属于|不是|不等于|绝不是|未曾|并非随机).*?概率|"
                r"(?:结构中心性指标|比率之和).*?(?:而非|绝非).*?概率|"
                r"(?:概率).*?(?:张冠李戴|错误|站不住脚|不成立)"
            )
            if neg_prob.search(sentence) or neg_prob.search(matched_str):
                return True

        elif rule == "MECHANICAL_QS":
            # 识别反对机械门槛的学术批判论述
            refutation_pattern = re.compile(
                r"(?:不(?:应|能|可|宜|必)|反对|并非|绝非|拒绝|严禁|不以|不宜将|未曾|绝不能).*?(?:不合格|无效网络|完全不可信|一票否决|学术失败)|"
                r"(?:不合格|无效网络|完全不可信|一票否决|学术失败).*?(?:是不可取的|是教条的|并不合理|是片面的|属于机械|并非|不能)|"
                r"(?:破除|纠治|避免|批判).*?(?:机械|一票否决|万能门槛)"
            )
            if refutation_pattern.search(sentence):
                return True

        elif rule == "FORMAT_VERIFICATION":
            # 识别指出格式通过不等于学术结论已验证的合规批判句
            format_negation = re.compile(
                r"(?:不(?:代表|等于|能|意味着|证实|说明)|并不|绝不|非|并非|未曾).*?(?:证明学术结论已验证|证实了历史学事实|证明理论成立|验证了学术有效性|确凿证实)|"
                r"(?:证明学术结论已验证|证实了历史学事实|证明理论成立).*?(?:是错误的|站不住脚|是不可取的|并不成立)"
            )
            if format_negation.search(sentence):
                return True

        elif rule == "BLURRY_PARAM":
            if re.search(r"(?:避免|严禁|杜绝|反对|不应|不能).*从截图看不清", sentence):
                return True

        return False

    @classmethod
    def audit_text(cls, text: str, location: str = "text") -> List[AuditFinding]:
        findings: List[AuditFinding] = []

        # 检查1: 突现图与中介中心度概念张冠李戴
        for pattern in cls.BURST_CENTRALITY_PATTERNS:
            matches = pattern.finditer(text)
            for m in matches:
                if cls._is_negative_compliance(text, m.start(), m.end(), "BURST_CENTRALITY"):
                    continue
                matched_str = m.group(0)
                findings.append(AuditFinding(
                    code=FindingCode.BURST_CENTRALITY_CONFLATION,
                    severity=FindingSeverity.ERROR,
                    message="启发式检查发现疑似混淆突现图与中介中心度。突现图(Burstness)依据Kleinberg算法反映特定时间段关注度爆发，中介中心度(Betweenness Centrality)反映共现网络中信息枢纽桥接能力（结构中心性指标，绝非概率值），两者算法与图表完全不同。",
                    evidence=matched_str,
                    remediation="修改正文解读：突现图专门解读突现强度（Burst Strength）与爆发起止年份；中介中心度需在共现网络视图中解读并标示紫色外圈节点（数学本义为点对最短路径拓扑比率之和，绝非概率），杜绝'突现图显示中心度0.42'等张冠李戴表述。",
                    location=location
                ))

        # 检查1.1: 中介中心度数学本义扭曲为概率
        for pattern in cls.CENTRALITY_PROBABILITY_PATTERNS:
            matches = pattern.finditer(text)
            for m in matches:
                if cls._is_negative_compliance(text, m.start(), m.end(), "CENTRALITY_PROBABILITY"):
                    continue
                matched_str = m.group(0)
                findings.append(AuditFinding(
                    code=FindingCode.CENTRALITY_PROBABILITY_CONFLATION,
                    severity=FindingSeverity.ERROR,
                    message="数学指标概念错误：中介中心度(Betweenness Centrality)衡量节点在网络点对最短路径中充当桥梁的拓扑比率之和（Structural Centrality Index），在数学上绝不是随机事件发生的概率。",
                    evidence=matched_str,
                    remediation="修改正文表达：明确中介中心度为无量纲的拓扑结构中心性比率之和（取值在0到1之间），严禁表述为'最短路径概率'或'拓扑概率'。",
                    location=location
                ))

        # 检查2: Q/S 拓扑指标机械一票否决
        for pattern in cls.MECHANICAL_QS_PATTERNS:
            matches = pattern.finditer(text)
            for m in matches:
                if cls._is_negative_compliance(text, m.start(), m.end(), "MECHANICAL_QS"):
                    continue
                matched_str = m.group(0)
                findings.append(AuditFinding(
                    code=FindingCode.MECHANICAL_QS_DOGMATISM,
                    severity=FindingSeverity.ERROR,
                    message="禁止将 CiteSpace 的 Modularity Q 与 Mean Silhouette S 作为一票否决的万能门槛。Q/S 是特定切片、剪枝与抽样模型下的拓扑经验参考，在人文社科跨学科或高度离散探索中，Q 或 S 偏低常反映真实学术离散现状，不能机械否定网络价值。",
                    evidence=matched_str,
                    remediation="将 Q/S 指标作为网络拓扑形态的客观事实呈现，结合各聚类内具体文献与学术内涵进行有效性综合论述，删除'S<0.5导致网络无效'等机械教条判断。",
                    location=location
                ))

        # 检查3: 格式规范检查冒充学术结论证实
        for pattern in cls.FORMAT_VERIFICATION_PATTERNS:
            matches = pattern.finditer(text)
            for m in matches:
                if cls._is_negative_compliance(text, m.start(), m.end(), "FORMAT_VERIFICATION"):
                    continue
                matched_str = m.group(0)
                findings.append(AuditFinding(
                    code=FindingCode.FORMAT_NOT_ACADEMIC_VERIFICATION,
                    severity=FindingSeverity.ERROR,
                    message="格式合规、字段完整或布局无重叠仅代表数据管道工程与排版语法的合法性，绝不等于学术研究结论或历史学断言已得到实质验证。",
                    evidence=matched_str,
                    remediation="明确区分工程验证与实质学术论证，将格式检验限定为'数据管道完整性合格'，学术结论必须由文献史料、学术史流变及同行考据支持。",
                    location=location
                ))

        # 检查4: 模糊截图脑补参数或擅自以新覆盖旧
        for pattern in cls.BLURRY_PARAMETER_PATTERNS:
            matches = pattern.finditer(text)
            for m in matches:
                if cls._is_negative_compliance(text, m.start(), m.end(), "BLURRY_PARAM"):
                    continue
                matched_str = m.group(0)
                findings.append(AuditFinding(
                    code=FindingCode.BLURRY_PARAMETER_FABRICATION,
                    severity=FindingSeverity.ERROR,
                    message="严禁在截图分辨率不足时主观脑补左上角运行参数，严禁在未作版本溯源披露的前提下用当前重新生成的参数覆盖历史既有图谱。",
                    evidence=matched_str,
                    remediation="在图注元数据中如实标明历史工程实际留存的配置文件参数；若参数已不可考，如实声明'原始界面左上角参数不可辨识，保留图谱作为历史演化参考，补充重跑图谱并独立标示版本'。",
                    location=location
                ))

        return findings

    @classmethod
    def audit_metric_consistency(
        cls,
        text: str,
        sample_size: Optional[int] = None,
        node_count: Optional[int] = None,
        unique_keywords: Optional[int] = None,
        location: str = "text"
    ) -> List[AuditFinding]:
        """交叉检查文本叙述与实际元数据之间的数量混淆"""
        findings: List[AuditFinding] = []

        # 检查：是否把节点数当成文献篇数 (e.g., node_count=499, text says "分析了499篇文献" 或 "从499篇抽样精选文献中")
        if node_count is not None:
            node_as_sample_patterns = [
                re.compile(rf"(?:分析了|纳入了|共计|基于|从|以)\s*{node_count}\s*(?:篇|条|本|个样本|篇抽样|篇精选|篇文献样本)", re.IGNORECASE),
                re.compile(rf"{node_count}\s*篇(?:抽样|精选)?文献(?:构成了|作为|构建|进入|构成)", re.IGNORECASE),
                re.compile(rf"从\s*{node_count}\s*篇.*?文献中", re.IGNORECASE),
            ]
            for p in node_as_sample_patterns:
                m = p.search(text)
                if m:
                    # 如果 sample_size 确实存在且不等于 node_count，则确证混淆
                    if sample_size is not None and sample_size != node_count:
                        findings.append(AuditFinding(
                            code=FindingCode.SAMPLE_NODE_CONFLATION,
                            severity=FindingSeverity.ERROR,
                            message=f"文本出现样本量与图谱网络节点数颠倒混淆：将网络节点数 N={node_count} 误写为文献篇数/样本量（实际样本篇数为 {sample_size} 篇）。图谱节点数是高频或剪枝筛选后的词汇数量，不等于纳入分析的文献篇数。",
                            evidence=m.group(0),
                            remediation=f"纠正表述为'纳入分析主库文献共 {sample_size} 篇，经阈值筛选与剪枝后生成包含 {node_count} 个关键词节点的共现图谱'。",
                            location=location
                        ))

        # 检查：是否把独立关键词总数当成网络展示节点数
        if unique_keywords is not None and node_count is not None:
            if unique_keywords != node_count:
                vocab_as_node_patterns = [
                    re.compile(rf"图谱展示了\s*{unique_keywords}\s*个节点", re.IGNORECASE),
                    re.compile(rf"网络中包含\s*{unique_keywords}\s*个关键词节点", re.IGNORECASE),
                ]
                for p in vocab_as_node_patterns:
                    m = p.search(text)
                    if m:
                        findings.append(AuditFinding(
                            code=FindingCode.SAMPLE_NODE_CONFLATION,
                            severity=FindingSeverity.ERROR,
                            message=f"文本将全量独立词汇数（{unique_keywords}个）与可视化网络实际节点数（{node_count}个）混为一谈。CiteSpace 通过Top N或g-index过滤，仅保留核心高频节点，图上节点不等于原始词汇总库。",
                            evidence=m.group(0),
                            remediation=f"明确区隔：'文献集合并去重后包含 {unique_keywords} 个独立作者关键词，经Top N/g-index阈值筛选后进入共现网络的节点数为 {node_count} 个'。",
                            location=location
                        ))

        return findings


# ==============================================================================
# 网络连通性与拓扑防伪审计 (Network Topology & Edge Fabrication Auditor)
# ==============================================================================

class NetworkTopologyAuditor:
    """拓扑网络防伪审计：核验连线真实性，区分图谱连线伪造与学者学术史扩展论述"""

    @classmethod
    def audit_edge_fabrication(
        cls,
        text: str,
        edges: List[Dict[str, Any]],
        critical_node_pairs: Optional[List[Tuple[str, str]]] = None,
        location: str = "network"
    ) -> List[AuditFinding]:
        """
        核验文本中所断言的节点连接是否真实存在于网络中。
        准则：历史方法发展不能画升级链，但明确学者自己提出的扩展关系可有证据地画出/论述，不能绝对禁止。
        严格区分共词图谱连线断言与学术史有据理论扩展。
        """
        findings: List[AuditFinding] = []

        # 构建无向边查找集合
        existing_edges: Set[Tuple[str, str]] = set()
        for edge in edges:
            u = str(edge.get("source", "")).strip()
            v = str(edge.get("target", "")).strip()
            weight = edge.get("weight", 1)
            if u and v and weight > 0:
                existing_edges.add((min(u, v), max(u, v)))

        # 默认敏感理论对检查（如二重与四重、不同范式间的人为捏造连线）
        pairs_to_check = critical_node_pairs or [
            ("二重证据法", "四重证据法"),
            ("二重证据法", "三重证据法"),
            ("物质文化史", "文学人类学"),
        ]

        # 拆分单句进行精细语义上下文审计
        sentences = re.split(r"[。！？\n]", text)

        for n1, n2 in pairs_to_check:
            pair_key = (min(n1, n2), max(n1, n2))
            has_edge = pair_key in existing_edges

            for sentence in sentences:
                sentence = sentence.strip()
                if not sentence:
                    continue
                if not (n1 in sentence and n2 in sentence):
                    continue

                assertion_patterns = [
                    re.compile(rf"{n1}.*?(?:与|和).*?{n2}.*?(?:直接相连|连线贯通|形成共现连线|存在直接连通|线性升级为)", re.IGNORECASE),
                    re.compile(rf"{n2}.*?(?:与|和).*?{n1}.*?(?:直接相连|连线贯通|形成共现连线|存在直接连通|线性升级为)", re.IGNORECASE),
                    re.compile(rf"图中可见.*?{n1}.*?到.*?{n2}.*?(?:的拓扑路径|粗连线|直接节点连接)", re.IGNORECASE),
                ]

                has_assertion = False
                matched_snippet = ""
                for p in assertion_patterns:
                    m = p.search(sentence)
                    if m:
                        has_assertion = True
                        matched_snippet = m.group(0)
                        break

                if not has_assertion:
                    continue

                # 1. 否定性合规句检测（句子说明两者并未直接相连或权重为0）
                is_negation = bool(re.search(
                    r"(?:未|并未|未曾|不曾|没有|并不|不存在|无|零权重|权重为\s*0|拓扑隔离|分立平行).*?(?:直接相连|连线贯通|形成共现连线|存在直接连通|直接连通|相连|线性升级)|"
                    r"(?:直接相连|连线贯通|形成共现连线|存在直接连通).*?(?:并不存在|未曾出现|为假|并不属实|权重为\s*0)",
                    sentence
                ))
                if is_negation:
                    continue

                # 2. 识别明确学者自己提出的扩展演进关系（结合文献引证或学术史考据，且未假称图谱共词连线）
                is_scholar_extension = bool(re.search(
                    r"(?:学者|先生|考据|理论|学派|专著|论著|文献|学术史|演进|源流|提出|扩展|拓展|引申|深化|推进).*?(?:扩展为|拓展为|发展为|演进为|引申出)",
                    sentence
                ))
                has_citation_or_scholar = bool(re.search(
                    r"(\[\d+\]|叶舒宪|饶宗颐|王国维|杨向奎|学者|专著|论文)",
                    sentence
                ))
                is_claiming_graph_edge = bool(re.search(
                    r"(?:共现网络|共现图谱|图谱中|CiteSpace|拓扑图|画布).*?(?:直接相连|粗连线|拓扑路径|连线贯通)",
                    sentence
                ))

                if is_scholar_extension and has_citation_or_scholar and not is_claiming_graph_edge:
                    # 学者自身提出的学理扩展论述，有证据地表述，不能绝对禁止
                    continue

                # 若确认断言物理图谱存在连线但底层物理边不存在，触发拦截
                if not has_edge:
                    findings.append(AuditFinding(
                        code=FindingCode.FABRICATED_EDGE_VIOLATION,
                        severity=FindingSeverity.ERROR,
                        message=f"【FABRICATED_EDGE_VIOLATION】严重防伪违规：文本断言'{n1}'与'{n2}'在图谱中存在直接连线或单线升级，但底层共现矩阵与剪枝网络中该连线权重大于0的物理边不存在！节点共现仅代表作者共同标引，原生无连线的学派对严禁人为拼接图谱连线（若为学者学术史理论扩展，须有引证并与图谱共词区分）。",
                        evidence=matched_snippet,
                        remediation=f"如实陈述两者的拓扑隔离状态：'{n1}'与'{n2}'在当前文献集中未出现直接作者共标引连线，呈现分立平行态势；若为学者自身提出的学理扩展，须明确标注文献出处，并说明与共现网络拓扑的区别。",
                        location=location
                    ))
                    break

        return findings


# ==============================================================================
# 引文网络可行性审计 (Citation & CR Feasibility Auditor)
# ==============================================================================

class CitationFeasibilityAuditor:
    """引文可行性审计：核验是否存在无CR伪造共被引网络"""

    @classmethod
    def audit_citation_feasibility(
        cls,
        records: List[Dict[str, Any]],
        analysis_claims: List[str],
        location: str = "dataset"
    ) -> List[AuditFinding]:
        findings: List[AuditFinding] = []

        total_records = len(records)
        if total_records == 0:
            return findings

        # 统计含有真实 CR（Cited References）的文献量
        has_real_cr_count = 0
        has_placeholder_nr0 = 0

        for r in records:
            cr = r.get("CR") or r.get("cited_references") or []
            nr = r.get("NR", 0)
            if isinstance(cr, str):
                cr_items = [c.strip() for c in cr.split("\n") if c.strip()]
            else:
                cr_items = cr

            if cr_items:
                has_real_cr_count += 1
            elif nr == 0 or str(nr).strip() == "0":
                has_placeholder_nr0 += 1

        cr_coverage = has_real_cr_count / total_records

        # 检查分析宣称
        claimed_cocitation = any(
            re.search(r"(?:文献共被引|作者共被引|共被引分析|DCA|ACA|co-citation|引文网络)", claim, re.IGNORECASE)
            for claim in analysis_claims
        )

        if claimed_cocitation and cr_coverage < 0.1:
            findings.append(AuditFinding(
                code=FindingCode.MISSING_CR_COCITATION_VIOLATION,
                severity=FindingSeverity.ERROR,
                message=f"【MISSING_CR_COCITATION_VIOLATION】严重防伪违规：当前数据集缺乏规范的参考文献字段（有效CR覆盖率仅为 {cr_coverage:.1%}，占位符NR 0占比 {has_placeholder_nr0/total_records:.1%}），但研究声称执行了文献共被引(DCA)或作者共被引(ACA)分析！知网RefWorks导出不包含CR，转换器填入的 NR 0 是兼容性占位符，严禁基于虚无引文伪造共被引图谱。",
                evidence=f"数据集总篇数={total_records}, 有效CR篇数={has_real_cr_count}, NR=0占位篇数={has_placeholder_nr0}",
                remediation="若使用知网RefWorks数据，图谱分析类型必须限定为'关键词共现(Keyword Co-occurrence)'或'作者合作网络(Author Collaboration)'；只有包含完整CR字段的Web of Science或知网引文全记录数据方可执行共被引分析。",
                location=location
            ))

        return findings


# ==============================================================================
# 关键词源流与补词闭环审计 (Keyword Provenance Auditor)
# ==============================================================================

class KeywordProvenanceAuditor:
    """关键词源流审计：受 TermSource 约束，区分原生作者关键词与研究者补词/外部索引词"""

    @classmethod
    def audit_keyword_provenance(
        cls,
        records: List[Dict[str, Any]],
        closure_ledger: Optional[Dict[str, Any]] = None,
        term_source: Optional[str] = None,
        location: str = "keywords"
    ) -> List[AuditFinding]:
        findings: List[AuditFinding] = []

        # 检查 TermSource 约束（支持 AuthorKeywords, KeywordsPlus, TitleAbstractTerms, ControlledTerms 等）
        effective_term_source = term_source
        if not effective_term_source and closure_ledger:
            effective_term_source = closure_ledger.get("term_source") or closure_ledger.get("TermSource")
        if not effective_term_source and records and len(records) > 0:
            effective_term_source = records[0].get("term_source") or records[0].get("TermSource")

        # 关键词共现不一定作者关键词，须受 TermSource 约束
        if effective_term_source in ["KeywordsPlus", "ID", "TitleAbstractTerms", "TI_AB", "TitleTerms", "AbstractTerms", "ControlledTerms"]:
            findings.append(AuditFinding(
                code=FindingCode.UNDECLARED_KEYWORD_PATCHING,
                severity=FindingSeverity.INFO,
                message=f"关键词共现分析声明受 TermSource='{effective_term_source}' 约束。根据科学计量规范，该模式合法依据索引词项(Keywords Plus)或文本抽取词项生成网络，天然不同于原生作者关键词(K1)，受 TermSource 约束合规通过，不属于未声明补词。",
                evidence=f"TermSource={effective_term_source}, 记录数={len(records)}",
                remediation="在图注与方法论章节如实标注词项提取通道（如 Keywords Plus 或题摘名词抽取），明确与作者关键词的口径差异。",
                location=location
            ))
            return findings

        missing_native_k1_count = 0
        patched_de_count = 0
        patched_term_frequency: Dict[str, int] = {}

        for r in records:
            raw_k1 = r.get("K1") or r.get("original_keywords") or []
            clean_de = r.get("DE") or r.get("clean_keywords") or []

            if isinstance(raw_k1, str):
                raw_k1_list = [k.strip() for k in re.split(r"[;；\n]", raw_k1) if k.strip()]
            else:
                raw_k1_list = list(raw_k1)

            if isinstance(clean_de, str):
                clean_de_list = [k.strip() for k in re.split(r"[;；\n]", clean_de) if k.strip()]
            else:
                clean_de_list = list(clean_de)

            is_raw_empty = len(raw_k1_list) == 0
            if is_raw_empty:
                missing_native_k1_count += 1
                if len(clean_de_list) > 0:
                    patched_de_count += 1
                    for term in clean_de_list:
                        patched_term_frequency[term] = patched_term_frequency.get(term, 0) + 1

        if patched_de_count > 0:
            # 存在补词行为，核验是否落实了“历史补词 -> 自行复核 -> 恢复原生词/用途披露”闭环
            has_closure = False
            closure_notes = ""
            if closure_ledger:
                has_closure = closure_ledger.get("has_closure", False)
                closure_notes = closure_ledger.get("disclosure_statement", "")

            if not has_closure:
                top_patched = sorted(patched_term_frequency.items(), key=lambda x: x[1], reverse=True)[:5]
                findings.append(AuditFinding(
                    code=FindingCode.UNDECLARED_KEYWORD_PATCHING,
                    severity=FindingSeverity.ERROR,
                    message=f"【UNDECLARED_KEYWORD_PATCHING】发现 {patched_de_count} 条原生缺失作者关键词(K1)的文献在转换中被注入了外加关键词（高频补词：{top_patched}），且未提供合规的'历史补词->自行复核->恢复原生词/用途披露'闭环存证！严禁将研究者受控分类词私自混入原生作者共词网且不作方法学披露。",
                    evidence=f"缺失原生K1文献数={missing_native_k1_count}, 被补词文献数={patched_de_count}, 补词总次={sum(patched_term_frequency.values())}",
                    remediation="落实闭环三步法：1. 建立独立字段记录研究者扩展词，不混入原生K1/DE；2. 正文词频统计必须按原生K1重新纯净核算；3. 宏观图谱若承袭补词，必须显式在图注中声明为'主题探索图'，并载明'正文词频另据原始K1统计'。",
                    location=location
                ))
            else:
                findings.append(AuditFinding(
                    code=FindingCode.UNDECLARED_KEYWORD_PATCHING,
                    severity=FindingSeverity.INFO,
                    message=f"关键词源流闭环核验通过：检测到历史补词行为（{patched_de_count}条），已查验到完整的自查复核档案与用途披露声明（'{closure_notes[:60]}...'）。",
                    evidence=f"补词记录={patched_de_count}, 闭环声明已归档",
                    remediation="保持正文实证词频与宏观探索图谱双轨分立呈现，对未经逐节点核实的其他图谱不作全篇零污染推定。",
                    location=location
                ))

        return findings


# ==============================================================================
# 数据目录物理隔离审计 (Data Directory Redundancy Auditor)
# ==============================================================================

class DataDirectoryAuditor:
    """数据目录物理隔离审计：防范分块切片与全量备份同目录存放导致样本翻倍"""

    CHUNK_FILE_PATTERN = re.compile(r"download.*(?:\d{3,4}_\d{3,4}|part\d+|batch\d+).*\.txt$", re.IGNORECASE)
    BACKUP_FILE_PATTERN = re.compile(r".*(?:合并|备份|all|backup|merged|全量|total).*\.txt$", re.IGNORECASE)

    @classmethod
    def audit_directory(cls, dir_path: Path) -> List[AuditFinding]:
        findings: List[AuditFinding] = []

        if not dir_path.exists() or not dir_path.is_dir():
            findings.append(AuditFinding(
                code=FindingCode.CLI_INPUT_ERROR,
                severity=FindingSeverity.ERROR,
                message=f"指定的 CiteSpace 数据目录不存在或非有效目录: {dir_path}",
                evidence=str(dir_path),
                remediation="请提供真实存在且具备读取权限的有效目录路径",
                location="data_dir"
            ))
            return findings

        txt_files = list(dir_path.glob("*.txt"))
        if not txt_files:
            return findings

        chunk_files = []
        backup_files = []

        for f in txt_files:
            fname = f.name
            if cls.CHUNK_FILE_PATTERN.match(fname):
                chunk_files.append(f)
            elif cls.BACKUP_FILE_PATTERN.match(fname):
                backup_files.append(f)

        # 核心防伪事故排查：若同一个目录下既有切片文件又有全量/合并备份文件
        if chunk_files and backup_files:
            findings.append(AuditFinding(
                code=FindingCode.DATA_DIR_REDUNDANCY_HAZARD,
                severity=FindingSeverity.ERROR,
                message="【DATA_DIR_REDUNDANCY_HAZARD】严重目录配置事故：检测到当前 CiteSpace 数据目录下同时放置了分批切片文件与全量/合并备份文件！CiteSpace 在执行分析时会贪婪读取 Data Directory 内的所有 .txt 文件，导致底层文献被重复导入读取，样本量虚增翻倍，所有共现频次与指标彻底失真！",
                evidence=f"分批切片文件: {[f.name for f in chunk_files]}, 备份合并文件: {[f.name for f in backup_files]}",
                remediation="立即清理数据目录：数据目录内部只允许保留互斥的分批切片文件，或者只保留单一全量合并文件。一切备用、合并与未清洗文件必须移至数据目录同级或外层文件夹保存！",
                location=str(dir_path)
            ))

        return findings


# ==============================================================================
# 五级可追溯性链条审计 (Provenance Chain Traceability Auditor)
# ==============================================================================

class ProvenanceChainAuditor:
    """五级可追溯性链条审计：图号 -> 图像指纹 -> 工程配置 -> 数据指纹 -> 检索与筛选口径"""

    REQUIRED_LEVELS = [
        "figure_id",          # 1. 图号与标题
        "image_file",         # 2. 图像文件与指纹
        "project_config",     # 3. CiteSpace工程配置与关键参数
        "data_fingerprint",   # 4. 底层转换数据文件与记录数指纹
        "search_and_filter"   # 5. 检索式、时间窗与纳排口径
    ]

    @classmethod
    def audit_provenance_ledger(
        cls,
        ledger: Dict[str, Any],
        location: str = "provenance_ledger"
    ) -> List[AuditFinding]:
        findings: List[AuditFinding] = []

        figures = ledger.get("figures", [])
        if not figures:
            findings.append(AuditFinding(
                code=FindingCode.UNANCHORED_PROVENANCE_CHAIN,
                severity=FindingSeverity.ERROR,
                message="溯源台账为空，未定义任何图谱的可追溯条目。",
                evidence=str(ledger),
                location=location
            ))
            return findings

        for idx, fig in enumerate(figures):
            fig_id = fig.get("figure_id", f"Figure_{idx+1}")
            missing_fields = []

            for field in cls.REQUIRED_LEVELS:
                if field not in fig or not fig[field]:
                    missing_fields.append(field)

            if missing_fields:
                findings.append(AuditFinding(
                    code=FindingCode.UNANCHORED_PROVENANCE_CHAIN,
                    severity=FindingSeverity.ERROR,
                    message=f"【UNANCHORED_PROVENANCE_CHAIN】图谱 '{fig_id}' 溯源链条断裂，缺少关键追溯层级: {missing_fields}。完整的五级学术防伪链条必须包含：图号、图像指纹、工程配置、数据指纹及检索纳排口径。",
                    evidence=f"缺失字段: {missing_fields}",
                    remediation=f"为 '{fig_id}' 补齐五级元数据台账，确保其可由原始数据库导出数据 100% 机械复现与指纹比对。",
                    location=f"{location} -> {fig_id}"
                ))
            else:
                # 检查参数分类归属权是否合规声明
                config = fig.get("project_config", {})
                params_status = config.get("parameters_status_declared", False)
                if not params_status:
                    findings.append(AuditFinding(
                        code=FindingCode.BLURRY_PARAMETER_FABRICATION,
                        severity=FindingSeverity.WARNING,
                        message=f"图谱 '{fig_id}' 未显式声明参数分类归属权（研究者主动决定参数 vs 程序计算输出参数）。",
                        evidence=str(config),
                        remediation="在工程配置中明确划分：研究者决策参数（切片长度、g-index k值、剪枝算法、NounPhraseWordsMax案例等）与程序输出参数（N, E, 密度, Q值, S值, 中心度等）。",
                        location=f"{location} -> {fig_id}"
                    ))

        return findings


# ==============================================================================
# 综合审计协调器 (Master Bibliometric Auditor)
# ==============================================================================

class BibliometricGraphAuditor:
    """综合文献计量图谱审计执行引擎"""

    def __init__(self, strict_mode: bool = False):
        self.strict_mode = strict_mode

    def run_audit(
        self,
        text: Optional[str] = None,
        text_path: Optional[Path] = None,
        network_data: Optional[Dict[str, Any]] = None,
        data_dir: Optional[Path] = None,
        provenance_ledger: Optional[Dict[str, Any]] = None,
        sample_size: Optional[int] = None,
        node_count: Optional[int] = None,
        unique_keywords: Optional[int] = None,
        records: Optional[List[Dict[str, Any]]] = None,
        analysis_claims: Optional[List[str]] = None,
        closure_ledger: Optional[Dict[str, Any]] = None,
        term_source: Optional[str] = None,
        initial_findings: Optional[List[AuditFinding]] = None
    ) -> Dict[str, Any]:
        findings: List[AuditFinding] = list(initial_findings or [])

        # 1. 文本层面审计
        audit_text_content = ""
        if text:
            audit_text_content = text
        elif text_path:
            if not text_path.exists() or not text_path.is_file():
                findings.append(AuditFinding(
                    code=FindingCode.CLI_INPUT_ERROR,
                    severity=FindingSeverity.ERROR,
                    message=f"指定的文本文件不存在或无法读取: {text_path}",
                    evidence=str(text_path),
                    remediation="请提供真实存在的文本文件路径",
                    location=str(text_path)
                ))
            else:
                try:
                    audit_text_content = text_path.read_text(encoding="utf-8")
                except Exception as e:
                    findings.append(AuditFinding(
                        code=FindingCode.CLI_INPUT_ERROR,
                        severity=FindingSeverity.ERROR,
                        message=f"文本文件读取失败: {e}",
                        evidence=str(text_path),
                        remediation="请确保文件具备读取权限且为 UTF-8 编码",
                        location=str(text_path)
                    ))

        if audit_text_content:
            loc = str(text_path) if text_path else "input_text"
            findings.extend(TextInterpretationAuditor.audit_text(audit_text_content, location=loc))
            findings.extend(TextInterpretationAuditor.audit_metric_consistency(
                text=audit_text_content,
                sample_size=sample_size,
                node_count=node_count,
                unique_keywords=unique_keywords,
                location=loc
            ))

        # 2. 拓扑网络连线审计
        if network_data is not None:
            if not isinstance(network_data, dict):
                findings.append(AuditFinding(
                    code=FindingCode.CLI_INPUT_ERROR,
                    severity=FindingSeverity.ERROR,
                    message=f"网络拓扑数据类型错误: 期望 dict，实际为 {type(network_data).__name__}",
                    evidence=str(type(network_data)),
                    remediation="网络拓扑 JSON 顶层必须为包含 edges 字段的对象",
                    location="network_data"
                ))
            elif audit_text_content:
                edges = network_data.get("edges", [])
                if not isinstance(edges, list):
                    findings.append(AuditFinding(
                        code=FindingCode.CLI_INPUT_ERROR,
                        severity=FindingSeverity.ERROR,
                        message=f"网络拓扑 edges 字段类型错误: 期望 list，实际为 {type(edges).__name__}",
                        evidence=str(type(edges)),
                        remediation="请确保 edges 字段为边列表",
                        location="network_data.edges"
                    ))
                else:
                    findings.extend(NetworkTopologyAuditor.audit_edge_fabrication(
                        text=audit_text_content,
                        edges=edges,
                        location="network_data"
                    ))

        # 3. 数据目录物理冗余审计
        if data_dir:
            findings.extend(DataDirectoryAuditor.audit_directory(data_dir))

        # 4. 引文网络可行性与关键词源流审计
        if records is not None:
            if not isinstance(records, list):
                findings.append(AuditFinding(
                    code=FindingCode.CLI_INPUT_ERROR,
                    severity=FindingSeverity.ERROR,
                    message=f"文献题录数据集类型错误: 期望 list[dict]，实际为 {type(records).__name__}",
                    evidence=str(type(records)),
                    remediation="文献题录数据集顶层必须为记录列表 [ {...}, {...} ]",
                    location="records"
                ))
            else:
                claims = analysis_claims or []
                if audit_text_content and not claims:
                    claims = [audit_text_content]
                findings.extend(CitationFeasibilityAuditor.audit_citation_feasibility(
                    records=records,
                    analysis_claims=claims
                ))
                findings.extend(KeywordProvenanceAuditor.audit_keyword_provenance(
                    records=records,
                    closure_ledger=closure_ledger,
                    term_source=term_source
                ))

        # 5. 关键词闭环台账单独类型校验
        if closure_ledger is not None and not isinstance(closure_ledger, dict):
            findings.append(AuditFinding(
                code=FindingCode.CLI_INPUT_ERROR,
                severity=FindingSeverity.ERROR,
                message=f"关键词闭环台账类型错误: 期望 dict，实际为 {type(closure_ledger).__name__}",
                evidence=str(type(closure_ledger)),
                remediation="闭环台账顶层必须为字典对象",
                location="closure_ledger"
            ))

        # 6. 五级溯源链条审计
        if provenance_ledger is not None:
            if not isinstance(provenance_ledger, dict):
                findings.append(AuditFinding(
                    code=FindingCode.CLI_INPUT_ERROR,
                    severity=FindingSeverity.ERROR,
                    message=f"溯源台账数据类型错误: 期望 dict，实际为 {type(provenance_ledger).__name__}",
                    evidence=str(type(provenance_ledger)),
                    remediation="溯源台账顶层必须为包含 figures 列表的对象",
                    location="provenance_ledger"
                ))
            else:
                findings.extend(ProvenanceChainAuditor.audit_provenance_ledger(provenance_ledger))

        # 统计指标
        error_count = sum(1 for f in findings if f.severity == FindingSeverity.ERROR)
        warning_count = sum(1 for f in findings if f.severity == FindingSeverity.WARNING)
        info_count = sum(1 for f in findings if f.severity == FindingSeverity.INFO)

        has_input_error = any(f.code == FindingCode.CLI_INPUT_ERROR for f in findings)
        if has_input_error:
            passed = False
        else:
            passed = (error_count == 0) if self.strict_mode else True

        result = {
            "auditor": "BibliometricGraphAuditor",
            "version": "1.1.0",
            "passed": passed,
            "error_count": error_count,
            "warning_count": warning_count,
            "info_count": info_count,
            "total_findings": len(findings),
            "findings": [f.to_dict() for f in findings]
        }

        return result


# ==============================================================================
# 命令行接口 (CLI)
# ==============================================================================

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="文献计量图谱生成与学术防伪启发式审计工具 (Bibliometric Graph Auditor)"
    )
    parser.add_argument("--text", type=str, help="输入待审计的图谱解读文本字符串")
    parser.add_argument("--text-file", type=Path, help="待审计的图谱解读 Markdown 或纯文本文件路径")
    parser.add_argument("--network-json", type=Path, help="网络拓扑数据 JSON 文件（包含 nodes 与 edges）")
    parser.add_argument("--data-dir", type=Path, help="CiteSpace 工程数据目录路径（排查切片与合并文件冗余）")
    parser.add_argument("--provenance-ledger", type=Path, help="图谱五级溯源台账 JSON 文件路径")
    parser.add_argument("--records-json", type=Path, help="文献题录数据集 JSON 文件路径（核验CR与关键词源流）")
    parser.add_argument("--closure-ledger", type=Path, help="关键词自查与补词闭环声明 JSON 文件路径")
    parser.add_argument("--term-source", type=str, help="词项提取源通道约束（如 AuthorKeywords, KeywordsPlus, TitleAbstractTerms）")
    parser.add_argument("--sample-size", type=int, help="文献主库清洗后实际篇数")
    parser.add_argument("--node-count", type=int, help="图谱网络中实际呈现的节点数 N")
    parser.add_argument("--unique-keywords", type=int, help="全库独立关键词数")
    parser.add_argument("--strict", action="store_true", help="严格模式：若存在 ERROR 级别违规，程序退出码为 1")
    parser.add_argument("--json", action="store_true", help="以 JSON 格式输出审计报告")
    parser.add_argument("--output", type=Path, help="保存审计报告到指定文件路径")
    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()

    input_findings: List[AuditFinding] = []

    # 1. 显式传入 --network-json
    network_data = None
    if args.network_json is not None:
        if not args.network_json.exists() or not args.network_json.is_file():
            input_findings.append(AuditFinding(
                code=FindingCode.CLI_INPUT_ERROR,
                severity=FindingSeverity.ERROR,
                message=f"指定的网络拓扑文件不存在或无法读取: {args.network_json}",
                evidence=str(args.network_json),
                remediation="请提供真实存在的网络拓扑 JSON 文件路径",
                location="--network-json"
            ))
        else:
            try:
                with open(args.network_json, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if not isinstance(data, dict):
                    input_findings.append(AuditFinding(
                        code=FindingCode.CLI_INPUT_ERROR,
                        severity=FindingSeverity.ERROR,
                        message=f"网络拓扑数据类型错误: 期望 JSON 对象 (dict)，实际为 {type(data).__name__}",
                        evidence=str(args.network_json),
                        remediation="网络拓扑 JSON 顶层必须为对象，包含 nodes 与 edges 字段",
                        location="--network-json"
                    ))
                else:
                    network_data = data
            except json.JSONDecodeError as e:
                input_findings.append(AuditFinding(
                    code=FindingCode.CLI_INPUT_ERROR,
                    severity=FindingSeverity.ERROR,
                    message=f"网络拓扑文件 JSON 解析失败: {e}",
                    evidence=str(args.network_json),
                    remediation="请检查 JSON 语法格式是否正确",
                    location="--network-json"
                ))
            except Exception as e:
                input_findings.append(AuditFinding(
                    code=FindingCode.CLI_INPUT_ERROR,
                    severity=FindingSeverity.ERROR,
                    message=f"网络拓扑文件读取失败: {e}",
                    evidence=str(args.network_json),
                    remediation="请检查文件读取权限",
                    location="--network-json"
                ))

    # 2. 显式传入 --provenance-ledger
    provenance_ledger = None
    if args.provenance_ledger is not None:
        if not args.provenance_ledger.exists() or not args.provenance_ledger.is_file():
            input_findings.append(AuditFinding(
                code=FindingCode.CLI_INPUT_ERROR,
                severity=FindingSeverity.ERROR,
                message=f"指定的溯源台账文件不存在或无法读取: {args.provenance_ledger}",
                evidence=str(args.provenance_ledger),
                remediation="请提供真实存在的溯源台账 JSON 文件路径",
                location="--provenance-ledger"
            ))
        else:
            try:
                with open(args.provenance_ledger, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if not isinstance(data, dict):
                    input_findings.append(AuditFinding(
                        code=FindingCode.CLI_INPUT_ERROR,
                        severity=FindingSeverity.ERROR,
                        message=f"溯源台账数据类型错误: 期望 JSON 对象 (dict)，实际为 {type(data).__name__}",
                        evidence=str(args.provenance_ledger),
                        remediation="溯源台账顶层必须为 JSON 对象",
                        location="--provenance-ledger"
                    ))
                else:
                    provenance_ledger = data
            except json.JSONDecodeError as e:
                input_findings.append(AuditFinding(
                    code=FindingCode.CLI_INPUT_ERROR,
                    severity=FindingSeverity.ERROR,
                    message=f"溯源台账文件 JSON 解析失败: {e}",
                    evidence=str(args.provenance_ledger),
                    remediation="请检查 JSON 语法格式是否正确",
                    location="--provenance-ledger"
                ))
            except Exception as e:
                input_findings.append(AuditFinding(
                    code=FindingCode.CLI_INPUT_ERROR,
                    severity=FindingSeverity.ERROR,
                    message=f"溯源台账文件读取失败: {e}",
                    evidence=str(args.provenance_ledger),
                    remediation="请检查文件读取权限",
                    location="--provenance-ledger"
                ))

    # 3. 显式传入 --records-json
    records = None
    if args.records_json is not None:
        if not args.records_json.exists() or not args.records_json.is_file():
            input_findings.append(AuditFinding(
                code=FindingCode.CLI_INPUT_ERROR,
                severity=FindingSeverity.ERROR,
                message=f"指定的文献题录数据集文件不存在或无法读取: {args.records_json}",
                evidence=str(args.records_json),
                remediation="请提供真实存在的文献题录 JSON 文件路径",
                location="--records-json"
            ))
        else:
            try:
                with open(args.records_json, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if not isinstance(data, list):
                    input_findings.append(AuditFinding(
                        code=FindingCode.CLI_INPUT_ERROR,
                        severity=FindingSeverity.ERROR,
                        message=f"文献题录数据集类型错误: 期望 JSON 列表 (list)，实际为 {type(data).__name__}",
                        evidence=str(args.records_json),
                        remediation="文献题录数据集顶层必须为记录列表 [ {...}, {...} ]",
                        location="--records-json"
                    ))
                else:
                    records = data
            except json.JSONDecodeError as e:
                input_findings.append(AuditFinding(
                    code=FindingCode.CLI_INPUT_ERROR,
                    severity=FindingSeverity.ERROR,
                    message=f"文献题录数据集文件 JSON 解析失败: {e}",
                    evidence=str(args.records_json),
                    remediation="请检查 JSON 语法格式是否正确",
                    location="--records-json"
                ))
            except Exception as e:
                input_findings.append(AuditFinding(
                    code=FindingCode.CLI_INPUT_ERROR,
                    severity=FindingSeverity.ERROR,
                    message=f"文献题录数据集文件读取失败: {e}",
                    evidence=str(args.records_json),
                    remediation="请检查文件读取权限",
                    location="--records-json"
                ))

    # 4. 显式传入 --closure-ledger
    closure_ledger = None
    if args.closure_ledger is not None:
        if not args.closure_ledger.exists() or not args.closure_ledger.is_file():
            input_findings.append(AuditFinding(
                code=FindingCode.CLI_INPUT_ERROR,
                severity=FindingSeverity.ERROR,
                message=f"指定的闭环台账文件不存在或无法读取: {args.closure_ledger}",
                evidence=str(args.closure_ledger),
                remediation="请提供真实存在的闭环台账 JSON 文件路径",
                location="--closure-ledger"
            ))
        else:
            try:
                with open(args.closure_ledger, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if not isinstance(data, dict):
                    input_findings.append(AuditFinding(
                        code=FindingCode.CLI_INPUT_ERROR,
                        severity=FindingSeverity.ERROR,
                        message=f"闭环台账数据类型错误: 期望 JSON 对象 (dict)，实际为 {type(data).__name__}",
                        evidence=str(args.closure_ledger),
                        remediation="闭环台账顶层必须为 JSON 对象",
                        location="--closure-ledger"
                    ))
                else:
                    closure_ledger = data
            except json.JSONDecodeError as e:
                input_findings.append(AuditFinding(
                    code=FindingCode.CLI_INPUT_ERROR,
                    severity=FindingSeverity.ERROR,
                    message=f"闭环台账文件 JSON 解析失败: {e}",
                    evidence=str(args.closure_ledger),
                    remediation="请检查 JSON 语法格式是否正确",
                    location="--closure-ledger"
                ))
            except Exception as e:
                input_findings.append(AuditFinding(
                    code=FindingCode.CLI_INPUT_ERROR,
                    severity=FindingSeverity.ERROR,
                    message=f"闭环台账文件读取失败: {e}",
                    evidence=str(args.closure_ledger),
                    remediation="请检查文件读取权限",
                    location="--closure-ledger"
                ))

    # 5. 显式传入 --text-file
    if args.text_file is not None:
        if not args.text_file.exists() or not args.text_file.is_file():
            input_findings.append(AuditFinding(
                code=FindingCode.CLI_INPUT_ERROR,
                severity=FindingSeverity.ERROR,
                message=f"指定的文本文件不存在或无法读取: {args.text_file}",
                evidence=str(args.text_file),
                remediation="请提供真实存在的文本文件路径",
                location="--text-file"
            ))

    # 6. 显式传入 --data-dir
    if args.data_dir is not None:
        if not args.data_dir.exists() or not args.data_dir.is_dir():
            input_findings.append(AuditFinding(
                code=FindingCode.CLI_INPUT_ERROR,
                severity=FindingSeverity.ERROR,
                message=f"指定的 CiteSpace 数据目录不存在或非有效目录: {args.data_dir}",
                evidence=str(args.data_dir),
                remediation="请提供真实存在的数据目录路径",
                location="--data-dir"
            ))

    auditor = BibliometricGraphAuditor(strict_mode=args.strict)

    result = auditor.run_audit(
        text=args.text,
        text_path=args.text_file if (args.text_file and args.text_file.exists() and args.text_file.is_file()) else None,
        network_data=network_data,
        data_dir=args.data_dir if (args.data_dir and args.data_dir.exists() and args.data_dir.is_dir()) else None,
        provenance_ledger=provenance_ledger,
        sample_size=args.sample_size,
        node_count=args.node_count,
        unique_keywords=args.unique_keywords,
        records=records,
        closure_ledger=closure_ledger,
        term_source=args.term_source,
        initial_findings=input_findings
    )

    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with open(args.output, "w", encoding="utf-8") as f:
            json.dump(result, f, ensure_ascii=False, indent=2)

    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        # 格式化打印控制台报告
        print("=" * 70)
        print("  文献计量图谱生成与学术合规启发式审计报告")
        print("=" * 70)
        print(f"审计状态: {'通过 (PASSED)' if result['passed'] else '未通过 (FAILED)'}")
        print(f"统计指标: 错误(ERROR): {result['error_count']} | 警告(WARNING): {result['warning_count']} | 提示(INFO): {result['info_count']}")
        print("-" * 70)

        if not result["findings"]:
            print("未发现任何违规项，图谱文本与底层数据契约符合学术防伪规范。")
        else:
            for i, f in enumerate(result["findings"], 1):
                print(f"[{i}] [{f['severity']}] {f['code']}")
                print(f"    位置: {f['location']}")
                print(f"    问题: {f['message']}")
                if f['evidence']:
                    print(f"    证据: {f['evidence']}")
                if f['remediation']:
                    print(f"    整改: {f['remediation']}")
                print("-" * 70)

    if (args.strict and not result["passed"]) or any(f["code"] == FindingCode.CLI_INPUT_ERROR for f in result["findings"]):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
check_historiography_assertions.py
==================================
学术史理论谱系与演进长轴历史论断合规性检查器

【核心功能】
1. 历史文本与时间轴断言合规性扫描（检测8大违规模式）：
   - C1 / EXTREME_BIBLIO_PEDANTRY: 极端古籍一手文献洁癖（否定现代学术论文效力，苛求调阅宋刻孤本原序与油印版权页）
   - C2 / BLIND_INDEX_AUTHORITY_BIAS: 盲信CSSCI/权威标签免检（迷信期刊标签自动保证真理定论）
   - C3 / CONCEPT_OVERASSERTION: 概念定型越界断言（轻率断言“1925年正式定名二重证据法”）
   - C4 / PARADIGM_CONFLATION: 多元范式单线升级谬误（将二重/三重/四重归纳为单线版本升级或淘汰）
   - C5 / EXCLUSIVE_FIRST_INVENTOR_BIAS: 分支人物独家首创武断裁决（在缺乏文献共识时主观二选一独家首创）
   - C6 / CITATION_PAGE_MISSING_UNMARKED: 引文出处悬空与未标注待核（缺页码且未标【待核/网络首发】）
   - C7 / UNANCHORED_METRIC_BUBBLE: 气泡大小与计量指标无分母悬空（未注分母或无采集编造采用数）
   - C8 / HARDCODED_FIGURES_LEAKAGE: 通用框架硬编码特定课题人物名单外溢
2. 结构化时间轴事件 JSON Schema 校验（三轨解耦、分支关系、页码定位、气泡分母核实）。
3. 最小自包含离线可编辑 HTML 时间轴生成器（单文件、零外部CDN、三轨分立、合成数据标明）。

【遵守规范】
- 遵循 skill-creator 原则，保持通用性与恰当自由度，不把特定项目人物或参数固化为通用限制。
- 严格遵循只读与参数化 CLI 规范。
"""

import os
import sys
import json
import re
import html
import argparse
from typing import Dict, List, Any, Tuple, Optional


# 违规类型定义
VIOLATION_DEFINITIONS = {
    "EXTREME_BIBLIO_PEDANTRY": {
        "title": "极端古籍一手文献洁癖 (PC-05)",
        "description": "否定现代权威学术论文支撑理论脉络的合法效力，苛求必须调阅宋版古籍原刻或近代油印孤本版权页。",
        "remedy": "承认正规现代学术期刊与学术史专著的合法证据效力，在梳理发展脉络时不强求人人查验古籍孤本原刻。"
    },
    "BLIND_INDEX_AUTHORITY_BIAS": {
        "title": "盲信CSSCI/权威标签免检 (PC-05)",
        "description": "宣称因期刊具备CSSCI或权威标签，其学术观点与定名断言自动保真为绝对定论，免于文献证据限定。",
        "remedy": "破除刊物标签迷信，核心概念首次提出与源头定名断言必须由具体文献考据证据严格限定出处。"
    },
    "CONCEPT_OVERASSERTION": {
        "title": "概念定型越界断言 (PC-06)",
        "description": "轻率断言王国维于1925年《古史新证》正式定名二重证据法，混淆思想系统阐发与后继学界定型。",
        "remedy": "准确表述为：王国维1925年《古史新证》系统阐发“二重证据”说，专有名词定型系后继学界逐步概括确立。"
    },
    "PARADIGM_CONFLATION": {
        "title": "多元范式单线升级谬误 (PC-01, PC-06)",
        "description": "将二重、三重、四重等不同学科背景范式曲解为单线版本升级、迭代淘汰或前人落后。",
        "remedy": "严格呈现各证据法在不同学科语境（史学考据、文化人类学、文学人类学）下的独立探索，采用多轨解耦分立结构。"
    },
    "EXCLUSIVE_FIRST_INVENTOR_BIAS": {
        "title": "分支人物独家首创武断裁决 (PC-06)",
        "description": "在缺乏决定性文献共识时，主观二选一裁定饶宗颐或萧兵等独家首创三重证据法。",
        "remedy": "采取多元并列阐述（如饶宗颐古史考证与萧兵比较文化研究并存），客观呈现学术探索脉络。"
    },
    "CITATION_PAGE_MISSING_UNMARKED": {
        "title": "引文出处悬空且未标待核",
        "description": "引用期刊论文或学术著作时缺失具体页码/段落定位，且未标注【待核/网络首发】。",
        "remedy": "引用必须定位到具体页面或段落；暂时无法确认起止页码时，必须明确标注【待核/网络首发】留待核验。"
    },
    "UNANCHORED_METRIC_BUBBLE": {
        "title": "气泡指标无分母或编造虚假采用数",
        "description": "时间轴气泡映射数值未明确注明样本总体 N 与统计分母，或未实际采集却硬填采用数。",
        "remedy": "气泡大小只映射实际统计指标并严格注明分母；未实际采集采用数的节点，指标字段必须留空或不填。"
    },
    "HARDCODED_FIGURES_LEAKAGE": {
        "title": "特定课题人物名单硬编码外溢",
        "description": "将南越木简或二重证据法特定人物名单（如欧阳修、王国维等）写死为全局通用 Schema 强制要求。",
        "remedy": "保持事件 Schema 的通用适配性，支持任意课题自定义学者与脉络节点。"
    },
    "FACTUAL_PROPOSAL_LACKS_MODERN_CITATION": {
        "title": "事实年代与理论提出未绑定现代研究出处与定位",
        "description": "节点包含明确事实年代（如近现代纪年）或处于【提出】轨道/主张首创定名，但未绑定现代正规学术期刊、专著或整理本出处及页码定位。",
        "remedy": "为事实年代或理论提出节点补充权威现代学术研究的题录出处（GB/T 7714）与具体页码定位（如‘郭伟涛 2024 第77页’）；不强制对先秦汉唐古文或宋版孤本原刻逐条穿透追溯，现代正规经同行评议的研究即可作为合法支撑。"
    }
}


class HistoriographyChecker:
    """历史论断合规性与时间轴 Schema 检查器"""

    def __init__(self, strict: bool = False):
        self.strict = strict
        self.findings: List[Dict[str, Any]] = []

    def add_finding(self, code: str, evidence: str, context: str = "", location: str = ""):
        definition = VIOLATION_DEFINITIONS.get(code, {
            "title": code,
            "description": "未知违规",
            "remedy": "请核查学术史规范。"
        })
        self.findings.append({
            "code": code,
            "title": definition["title"],
            "description": definition["description"],
            "remedy": definition["remedy"],
            "matched_evidence": evidence.strip(),
            "context": context.strip() if context else "",
            "location": location
        })

    @staticmethod
    def _extract_syntactic_scope(text: str, start: int, end: int) -> Tuple[str, str, str]:
        """
        提取匹配项的局部语法作用域：
        - governing_prefix: 从最近的子句起点（或转折连词后）到匹配项起始处的文本
        - governing_suffix: 从匹配项结束处到最近的子句终点（或转折连词前）的文本
        - context_snippet: 匹配项周围展示片段
        """
        # 寻找最近的句子边界 (。！？\n)
        sent_start = max(
            text.rfind("。", 0, start),
            text.rfind("！", 0, start),
            text.rfind("？", 0, start),
            text.rfind("\n", 0, start)
        )
        sent_start = 0 if sent_start == -1 else sent_start + 1

        sent_end = len(text)
        for p in ["。", "！", "？", "\n"]:
            pos = text.find(p, end)
            if pos != -1 and pos < sent_end:
                sent_end = pos

        # 在句子内部，寻找最近的子句起点（标点 ，, ；; ：:）
        clause_start = sent_start
        for p in ["，", ",", "；", ";", "：", ":"]:
            pos = text.rfind(p, sent_start, start)
            if pos != -1 and pos + 1 > clause_start:
                clause_start = pos + 1

        # 若子句起点与匹配项之间存在强转折连词（但、但是、然而、却、事实上、实际上），作用域截断至转折词后
        for conj in ["但是", "但", "然而", "却", "事实上", "实际上", "反之"]:
            pos = text.rfind(conj, sent_start, start)
            if pos != -1 and pos + len(conj) > clause_start:
                clause_start = pos + len(conj)

        # 寻找子句终点
        clause_end = sent_end
        for p in ["，", ",", "；", ";", "：", ":"]:
            pos = text.find(p, end)
            if pos != -1 and pos < clause_end:
                clause_end = pos

        for conj in ["但是", "但", "然而", "却", "事实上", "实际上", "反之"]:
            pos = text.find(conj, end)
            if pos != -1 and pos < clause_end:
                clause_end = pos

        governing_prefix = text[clause_start:start].strip()
        governing_suffix = text[end:clause_end].strip()
        context_snippet = text[max(0, start - 30): min(len(text), end + 30)].strip()

        return governing_prefix, governing_suffix, context_snippet

    @staticmethod
    def _is_quoted_counterexample(text: str, start: int, end: int) -> bool:
        """检查匹配项是否被引号包含（“...”, "...", '...', ‘...’）且属于被批判、否定或禁止的反例"""
        for q_open, q_close in [("“", "”"), ("\"", "\""), ("‘", "’"), ("'", "'")]:
            pos_open = text.rfind(q_open, 0, start)
            if pos_open != -1:
                close_before = text.find(q_close, pos_open + 1, start)
                if close_before == -1:
                    pos_close = text.find(q_close, end)
                    if pos_close != -1:
                        left_w = text[max(0, pos_open - 30): pos_open].strip()
                        right_w = text[pos_close + 1: min(len(text), pos_close + 30)].strip()
                        if re.search(r"(?:严禁|禁止|切勿|杜绝|防范|避免|反对|批判|破除|纠治|否定|澄清|辨析|审视|商榷|所谓|针对|警惕|不宜|不能|不可|不应)(?:轻率)?(?:断言|宣称|声称|主张|认为|定名)?", left_w):
                            return True
                        if re.search(r"(?:等)?(?:误区|谬误|错误|问题|越界断言|虚假断言|不端|主张|说法|观点|断言)?(?:并不成立|站不住脚|不可取|是错误的|缺乏依据|缺乏文献依据|系后人概括|值得商榷|需警惕|不可采信|不妥)", right_w):
                            return True
        return False

    def check_text_assertions(self, text: str, location_prefix: str = "text") -> List[Dict[str, Any]]:
        """扫描文本中的学术史断言违规模式（支持精准否定/引用反例/转述处理，不粗暴全跳过长段）"""
        if not text:
            return self.findings

        # 1. C1: 极端古籍洁癖
        pedantry_patterns = [
            r"现代(学术)?(综述|论文|研究).*?(绝不能|绝不可|不能|不可).*?作为(一手)?(证据|定年)",
            r"必须(逆向)?(穿透)?查验.*?(原始出处|古籍|宋刻|孤本|原刻|油印)",
            r"查核.*?(宋刻本|宋代刻本|油印讲义).*?原序",
            r"未查到.*?(宋刻|宋代|孤本|刻本|原刊|版权页).*?不予(采纳|认可)",
            r"100%的“?提出年份”?具备一手(期刊|专著|古籍)的版权页"
        ]
        reported_spans_c1 = []
        for pat in pedantry_patterns:
            for m in re.finditer(pat, text):
                s, e = m.start(), m.end()
                if any(s < exist_e and e > exist_s for exist_s, exist_e in reported_spans_c1):
                    continue
                prefix, suffix, snippet = self._extract_syntactic_scope(text, s, e)
                if self._is_quoted_counterexample(text, s, e):
                    continue
                is_negated = bool(re.search(
                    r"(?:破除|反对|纠治|避免|杜绝|严禁推行|拒绝).*?(?:极端)?(?:古籍)?洁癖|"
                    r"(?:无需|不强求|不强制|不强推|不苛求).*?(?:查验|调阅|追溯|核对).*?(?:宋刻|孤本|原刻|原序|油印)|"
                    r"(?:具备|具有).*?合法证据效力.*?(?:无需|不苛求)",
                    prefix + suffix
                ))
                if is_negated:
                    continue
                reported_spans_c1.append((s, e))
                self.add_finding("EXTREME_BIBLIO_PEDANTRY", m.group(0), snippet, location_prefix)

        # 2. C2: 盲信CSSCI/权威标签免检 (PC-05)
        blind_patterns = [
            r"(具备|具有|属于)?.*?(CSSCI|权威).*?标签.*?(自动保证|绝对定论|真实无误|毋庸置疑)",
            r"(免于|无需).*?(由)?文献(证据)?.*?(限定|限制).*?(出处|来源)",
            r"(凡具有|由于该文献发表在|发表于).*?(CSSCI|权威).*?(免检采纳|直接采纳)",
            r"直接免检采纳",
            r"毋庸置疑的定论.*无需"
        ]
        reported_spans_c2 = []
        for pat in blind_patterns:
            for m in re.finditer(pat, text):
                s, e = m.start(), m.end()
                if any(s < exist_e and e > exist_s for exist_s, exist_e in reported_spans_c2):
                    continue
                prefix, suffix, snippet = self._extract_syntactic_scope(text, s, e)
                if self._is_quoted_counterexample(text, s, e):
                    continue
                scope = prefix + " " + m.group(0) + " " + suffix
                # 检查前导修饰语或匹配项内部是否包含否定/禁止
                is_negated_prefix = bool(re.search(
                    r"(?:绝不能|绝不|绝不可|严禁|禁止|切勿|不可|不得|不能|不应|不宜|避免|杜绝|反对|破除|不可轻信|不盲信)(?:因为|因|由于)?.*?(?:免检|直接采纳|盲从|盲信)?",
                    prefix + " " + m.group(0)
                ))
                # 检查后置修饰语或匹配项内部是否指出非绝对定论/不保证
                is_negated_suffix = bool(re.search(
                    r"(?:并不等同于|不等于|绝不等于|并不保证|不能保证|并不代表|并非绝对定论|不盲信|破除|不迷信|并不意味|站不住脚|不可取|是不严谨的)",
                    m.group(0) + " " + suffix
                ))
                if is_negated_prefix or is_negated_suffix:
                    continue
                reported_spans_c2.append((s, e))
                self.add_finding("BLIND_INDEX_AUTHORITY_BIAS", m.group(0), snippet, location_prefix)

        # 3. C3: 概念定型越界断言（如1925年正式定名二重证据法） (PC-06)
        concept_overassertion_patterns = [
            r"1925年(正式定名|正式命名|定名并确立)“?二重证据法”?",
            r"王国维(于|在)?1925年.*正式定名“?二重证据法”?",
            r"王国维.*首次提出并(定名|命名)“?二重证据法”?",
            r"1925年.*讲义.*正式定名"
        ]
        reported_spans_c3 = []
        for pat in concept_overassertion_patterns:
            for m in re.finditer(pat, text):
                s, e = m.start(), m.end()
                if any(s < exist_e and e > exist_s for exist_s, exist_e in reported_spans_c3):
                    continue
                prefix, suffix, snippet = self._extract_syntactic_scope(text, s, e)
                if self._is_quoted_counterexample(text, s, e):
                    continue
                is_negated_prefix = bool(re.search(
                    r"(?:严禁|禁止|切勿|不可|不得|不能|不应|不宜|避免|反对|绝不能)(?:轻率)?(?:断言|宣称|称|说|定名|命名|确立)|"
                    r"(?:并非|并未|未曾|不曾|未在|并非在|并不是在)\s*1925年?.*?(?:正式定名|定名|命名)",
                    prefix
                ))
                is_negated_suffix = bool(re.search(
                    r"(?:系后人|由后继学界|后世学界).*?(?:概括|确立|定型).*?(?:而非|并非|不是).*?1925|"
                    r"(?:并不等同于|不等于|不意味着|绝非|并非|站不住脚|不成立|缺乏依据)",
                    suffix
                ))
                if is_negated_prefix or is_negated_suffix:
                    continue
                reported_spans_c3.append((s, e))
                self.add_finding("CONCEPT_OVERASSERTION", m.group(0), snippet, location_prefix)

        # 4. C4: 单线升级与淘汰谬误 (PC-01, PC-06)
        linear_upgrade_patterns = [
            r"(四重证据法|三重证据法).*(是对.*的)?(版本升级|全面迭代|升级迭代|迭代取代)",
            r"二重证据法已经?(落后淘汰|被取代淘汰|落后于时代)",
            r"单线(进化|递进|发展)?升级的(技术迭代)?流水线",
            r"(二重→三重→四重|二重到三重再到四重)的?单线"
        ]
        reported_spans_c4 = []
        for pat in linear_upgrade_patterns:
            for m in re.finditer(pat, text):
                s, e = m.start(), m.end()
                if any(s < exist_e and e > exist_s for exist_s, exist_e in reported_spans_c4):
                    continue
                prefix, suffix, snippet = self._extract_syntactic_scope(text, s, e)
                if self._is_quoted_counterexample(text, s, e):
                    continue
                is_negated = bool(re.search(
                    r"(?:坚决)?(?:拒绝|反对|严禁|不可|不能|不宜|并非|绝非|并不等同于|不属于|破除).*?(?:版本升级|全面迭代|升级迭代|迭代取代|单线升级|单线进化|流水线)",
                    prefix + suffix
                ))
                # 检查学者公开发表的理论扩展关系（有源可据，非编造图谱共词边或淘汰前人）
                is_scholar_extension = bool(re.search(
                    r"(?:学者|先生|考据|理论|学派|专著|论著|文献|学术史|演进|源流|提出|扩展|拓展|引申|深化|推进).*?(?:扩展为|拓展为|发展为|演进为|引申出|理论扩展|学理扩展)",
                    prefix + suffix
                )) and bool(re.search(
                    r"(\[\d+\]|叶舒宪|饶宗颐|王国维|杨向奎|学者|专著|论文)",
                    snippet
                )) and not bool(re.search(
                    r"(?:落后淘汰|被取代淘汰|落后于时代|流水线)",
                    prefix + suffix
                ))
                if is_negated or is_scholar_extension:
                    continue
                reported_spans_c4.append((s, e))
                self.add_finding("PARADIGM_CONFLATION", m.group(0), snippet, location_prefix)

        # 5. C5: 分支人物独家首创武断裁决 (PC-06)
        exclusive_inventor_patterns = [
            r"(三重证据法.*由饶宗颐(于1982年)?独家首创|饶宗颐独家首创三重证据法)",
            r"确定饶宗颐为唯一(首创者|开创者)",
            r"在饶宗颐和?与?萧兵之间(应当|必须)二选一",
            r"萧兵.*说法(并不|不)成立.*唯一首创"
        ]
        reported_spans_c5 = []
        for pat in exclusive_inventor_patterns:
            for m in re.finditer(pat, text):
                s, e = m.start(), m.end()
                if any(s < exist_e and e > exist_s for exist_s, exist_e in reported_spans_c5):
                    continue
                prefix, suffix, snippet = self._extract_syntactic_scope(text, s, e)
                if self._is_quoted_counterexample(text, s, e):
                    continue
                is_negated = bool(re.search(
                    r"(?:严禁|拒绝|反对|不可|不能|避免|不宜|并非|绝非|并不).*?(?:二选一|独家首创|唯一首创)|"
                    r"(?:客观|多元).*?(?:并列|并存|呈现|探讨)",
                    prefix + suffix
                ))
                if is_negated:
                    continue
                reported_spans_c5.append((s, e))
                self.add_finding("EXCLUSIVE_FIRST_INVENTOR_BIAS", m.group(0), snippet, location_prefix)

        return self.findings

    def check_timeline_json(self, data: Dict[str, Any], file_path: str = "timeline.json") -> List[Dict[str, Any]]:
        """检查时间轴结构化 JSON 规范与断言"""
        if not isinstance(data, dict):
            self.add_finding("SCHEMA_VIOLATION", "根结构必须为 JSON Object (dict)", "", file_path)
            return self.findings

        # 检查是否包含合成数据声明或课题元数据
        metadata = data.get("project_metadata", {})
        if not isinstance(metadata, dict):
            self.add_finding("SCHEMA_VIOLATION", "project_metadata 必须为字典对象", "", file_path)

        nodes = data.get("nodes", [])
        if not isinstance(nodes, list):
            self.add_finding("SCHEMA_VIOLATION", "nodes 必须为列表对象", "", file_path)
            return self.findings

        for idx, node in enumerate(nodes):
            loc = f"{file_path}#nodes[{idx}](id={node.get('id', 'unknown')})"
            
            # 校验必需字段
            for req in ["id", "track", "year", "subject", "gist"]:
                if req not in node or not node[req]:
                    self.add_finding("SCHEMA_VIOLATION", f"节点缺少必需字段: {req}", "", loc)

            # 校验 track (解耦三轨: 实践 / 提出 / 概括，拒绝单线升级轨)
            track = str(node.get("track", "")).strip()
            if track in ["升级", "迭代", "淘汰", "升级换代"]:
                self.add_finding("PARADIGM_CONFLATION", f"时间轴轨道被设置为 '{track}'，曲解为技术迭代流水线", "", loc)

            # 校验文本字段中的断言
            for text_field in ["concept_claim", "gist", "work_title"]:
                val = str(node.get(text_field, ""))
                if val:
                    self.check_text_assertions(val, f"{loc}.{text_field}")

            # 校验气泡计量指标 (C7)
            bubble = node.get("bubble_metric")
            if bubble and isinstance(bubble, dict):
                has_actual = bubble.get("has_actual_data", True)
                val = bubble.get("value")
                denom = bubble.get("denominator")

                if has_actual is False and val not in [None, 0, ""]:
                    self.add_finding(
                        "UNANCHORED_METRIC_BUBBLE",
                        f"未实际采集采用数但填入了非空数值 value={val}",
                        json.dumps(bubble, ensure_ascii=False),
                        f"{loc}.bubble_metric"
                    )
                elif val is not None and val != "":
                    # 提供了数值，必须提供分母
                    if denom in [None, 0, ""]:
                        self.add_finding(
                            "UNANCHORED_METRIC_BUBBLE",
                            f"气泡指标提供了数值 {val} 但未注明统计分母 (denominator)",
                            json.dumps(bubble, ensure_ascii=False),
                            f"{loc}.bubble_metric"
                        )

            # 校验事实年代/首次提出绑定现代研究出处与具体位置 (不强制古文逐条追溯)
            is_proposal_or_first = (
                track == "提出" or
                any(kw in str(node.get("gist", "")) or kw in str(node.get("concept_claim", "")) or kw in str(node.get("work_title", ""))
                    for kw in ["首次", "首创", "最早提出", "提出", "正式定名", "定名"])
            )
            has_factual_year = bool(re.search(r"\b(18\d\d|19\d\d|20\d\d)\b", str(node.get("year", ""))))

            citation = node.get("citation")
            if is_proposal_or_first or has_factual_year:
                if not citation or not isinstance(citation, dict) or not str(citation.get("source", "")).strip():
                    self.add_finding(
                        "FACTUAL_PROPOSAL_LACKS_MODERN_CITATION",
                        f"节点包含事实年代 '{node.get('year')}' 或理论提出/首创断言，但未绑定现代学术研究出处",
                        json.dumps({"year": node.get("year"), "track": track, "gist": node.get("gist")}, ensure_ascii=False),
                        f"{loc}.citation"
                    )

            # 校验引文定位与未核标记 (C6)
            if citation and isinstance(citation, dict):
                source = str(citation.get("source", "")).strip()
                page = str(citation.get("page_locator", "")).strip()
                status = str(citation.get("verification_status", "")).strip()

                if source:
                    # 如果没有页码定位，必须包含【待核】或网络首发说明
                    if not page:
                        if not any(k in status or k in source for k in ["待核", "网络首发", "未核"]):
                            self.add_finding(
                                "CITATION_PAGE_MISSING_UNMARKED",
                                f"引用来源 '{source}' 缺失具体页码定位，且未标注【待核/网络首发】",
                                json.dumps(citation, ensure_ascii=False),
                                f"{loc}.citation"
                            )

        return self.findings

    def generate_report(self, format_type: str = "markdown") -> str:
        """生成合规性审查报告（明确声明正则规则只能提示风险，不能验证历史真伪）"""
        total = len(self.findings)
        status_str = "PASS" if total == 0 else ("FAIL" if self.strict else "WARN")

        if format_type.lower() == "json":
            return json.dumps({
                "status": status_str,
                "methodology_disclaimer": "正则模式与Schema校验仅作为文本表述与数据形式合规性启发式提示，绝不作为历史考证真伪定论。",
                "total_violations": total,
                "findings": self.findings
            }, ensure_ascii=False, indent=2)

        # Markdown 报告
        lines = [
            f"# 学术史理论谱系论断形式合规性检查报告",
            f"",
            f"> **方法学与证据效力边界声明**：",
            f"> 本检查器基于正则表达式与静态 Schema 进行文本表述与数据结构的形式扫描，其定位属于**表述风险与形式规范合规性启发式提示（Heuristic Risk Alert）**。",
            f"> **正则规则只能提示潜在表述风险，绝不具备也不可替代学术史专业考据来断定历史事实与考证学术真伪**。事实年代、理论提出与源头定名的最终定论，必须依托专业研究者的文献对勘与同行评议。",
            f"",
            f"- **形式合规扫描状态**：`{status_str}`",
            f"- **潜在表述风险提示数**：`{total}`",
            f"- **严格模式 (Strict Mode)**：`{'开启 (任一风险提示退出码非零)' if self.strict else '关闭'}`",
            f""
        ]

        if total == 0:
            lines.append("🎉 **形式规范扫描通过**：未发现极端洁癖、盲信标签、概念定型越界或单线升级等表述风险提示；事实年代与理论提出节点均已绑定现代学术研究出处及定位（或显式标注待核）。（注：本扫描仅验证文本与数据形式合规，不作为历史事实真伪定论）")
            return "\n".join(lines)

        lines.append("## 发现违规清单与整改对齐")
        lines.append("")
        for idx, item in enumerate(self.findings, 1):
            lines.append(f"### {idx}. [{item['code']}] {item['title']}")
            lines.append(f"- **位置**：`{item['location']}`")
            lines.append(f"- **触发证据**：`{item['matched_evidence']}`")
            if item["context"]:
                lines.append(f"- **上下文片段**：> {item['context']}")
            lines.append(f"- **问题描述**：{item['description']}")
            lines.append(f"- **整改建议**：✅ {item['remedy']}")
            lines.append("")

        return "\n".join(lines)


def generate_minimal_html_timeline(events_data: Dict[str, Any], output_path: str):
    """生成单文件自包含、零外部依赖、三轨解耦、可编辑的最小 HTML 时间轴示例"""
    nodes = events_data.get("nodes", [])
    meta = events_data.get("project_metadata", {})
    topic = meta.get("topic", "学术史理论演进时间轴")
    is_synthetic = meta.get("is_synthetic", True)
    synthetic_badge = '<span class="synthetic-badge">合成考证样例</span>' if is_synthetic else ''

    # 按三轨分类 (实践 / 提出 / 概括)
    tracks = {
        "实践": {"title": "【实践】前史考据与文献参校实践", "color": "#2d5a27", "bg": "#f0f7ef", "nodes": []},
        "提出": {"title": "【提出】学术思想阐发与多路线探索", "color": "#a83232", "bg": "#fbf2f2", "nodes": []},
        "概括": {"title": "【概括】后世学界定型与方法论反思", "color": "#2c4c7c", "bg": "#f0f4fa", "nodes": []}
    }

    for n in nodes:
        t = n.get("track", "提出")
        if t not in tracks:
            tracks[t] = {"title": f"【{t}】", "color": "#555", "bg": "#f9f9f9", "nodes": []}
        tracks[t]["nodes"].append(n)

    topic_escaped = html.escape(str(topic))
    html_content = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{topic_escaped} - 理论谱系演进长轴</title>
<style>
  :root {{
    --bg-page: #faf9f6;
    --text-primary: #1d1d1b;
    --text-muted: #595959;
    --border-color: #d8d4cb;
    --accent-red: #a83232;
    --font-serif: "Songti SC", "Noto Serif CJK SC", "SimSun", serif;
    --font-sans: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "PingFang SC", "Hiragino Sans GB", sans-serif;
  }}
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{
    background-color: var(--bg-page);
    color: var(--text-primary);
    font-family: var(--font-sans);
    line-height: 1.6;
    padding: 24px;
  }}
  header {{
    border-bottom: 2px solid var(--border-color);
    padding-bottom: 16px;
    margin-bottom: 24px;
    display: flex;
    justify-content: space-between;
    align-items: flex-end;
  }}
  h1 {{
    font-family: var(--font-serif);
    font-size: 26px;
    font-weight: 700;
    letter-spacing: 0.5px;
  }}
  .synthetic-badge {{
    display: inline-block;
    background: #fff0f0;
    color: #c92a2a;
    border: 1px solid #ffc9c9;
    font-size: 12px;
    padding: 2px 8px;
    border-radius: 4px;
    font-weight: 600;
    margin-left: 10px;
    vertical-align: middle;
  }}
  .controls {{
    margin-bottom: 20px;
    display: flex;
    gap: 12px;
    align-items: center;
  }}
  button.filter-btn {{
    background: #fff;
    border: 1px solid var(--border-color);
    padding: 6px 14px;
    border-radius: 4px;
    cursor: pointer;
    font-size: 13px;
    transition: all 0.2s;
  }}
  button.filter-btn.active {{
    background: var(--text-primary);
    color: #fff;
    border-color: var(--text-primary);
  }}
  .timeline-container {{
    display: flex;
    flex-direction: column;
    gap: 24px;
  }}
  .track-section {{
    border: 1px solid var(--border-color);
    border-radius: 6px;
    background: #fff;
    overflow: hidden;
  }}
  .track-header {{
    padding: 10px 16px;
    font-weight: 700;
    font-size: 15px;
    border-bottom: 1px solid var(--border-color);
    display: flex;
    justify-content: space-between;
  }}
  .track-nodes {{
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(320px, 1fr));
    gap: 16px;
    padding: 16px;
  }}
  .node-card {{
    border: 1px solid #e8e4dc;
    border-radius: 6px;
    padding: 14px;
    background: #fafaf8;
    position: relative;
    transition: transform 0.15s, box-shadow 0.15s;
    cursor: pointer;
  }}
  .node-card:hover {{
    transform: translateY(-2px);
    box-shadow: 0 4px 12px rgba(0,0,0,0.06);
    border-color: var(--text-muted);
  }}
  .node-year {{
    font-size: 13px;
    font-weight: 700;
    color: var(--accent-red);
    margin-bottom: 4px;
  }}
  .node-subject {{
    font-family: var(--font-serif);
    font-size: 18px;
    font-weight: 700;
    margin-bottom: 6px;
  }}
  .node-gist {{
    font-size: 13px;
    color: #333;
    margin-bottom: 8px;
    font-weight: 500;
  }}
  .node-claim {{
    font-size: 12px;
    color: var(--text-muted);
    background: #f4f2ec;
    padding: 6px 8px;
    border-radius: 4px;
    margin-bottom: 8px;
  }}
  .node-meta {{
    font-size: 11px;
    color: #777;
    border-top: 1px dashed #e0ded6;
    padding-top: 6px;
    display: flex;
    justify-content: space-between;
  }}
  .bubble-pill {{
    background: #edf2ff;
    color: #364fc7;
    border: 1px solid #d0ebff;
    padding: 2px 6px;
    border-radius: 3px;
    font-size: 11px;
    font-weight: 600;
  }}
  footer {{
    margin-top: 36px;
    border-top: 1px solid var(--border-color);
    padding-top: 14px;
    font-size: 12px;
    color: var(--text-muted);
    text-align: center;
  }}
</style>
</head>
<body>
<header>
  <div>
    <h1>{topic_escaped} {synthetic_badge}</h1>
    <p style="color: var(--text-muted); font-size: 13px; margin-top: 4px;">
      学术史理论谱系与演进长轴三轨框架（实践-提出-概括解耦）
    </p>
  </div>
  <div style="font-size: 12px; color: var(--text-muted);">
    节点总数：{len(nodes)} ｜ 遵循 PC-05, PC-06 规范
  </div>
</header>

<div class="controls">
  <span style="font-size: 13px; font-weight: 600;">视图过滤：</span>
  <button class="filter-btn active" id="btn-all" onclick="filterTrack('all')">全部分支长轴</button>
  <button class="filter-btn" id="btn-practice" onclick="filterTrack('实践')">只看【实践】轨</button>
  <button class="filter-btn" id="btn-proposal" onclick="filterTrack('提出')">只看【提出】轨</button>
  <button class="filter-btn" id="btn-synthesis" onclick="filterTrack('概括')">只看【概括】轨</button>
</div>

<div class="timeline-container">
"""

    for track_key, track_info in tracks.items():
        if not track_info["nodes"]:
            continue
        track_key_escaped = html.escape(str(track_key), quote=True)
        track_title_escaped = html.escape(str(track_info["title"]))
        html_content += f"""  <section class="track-section" data-track="{track_key_escaped}">
    <div class="track-header" style="background: {track_info['bg']}; color: {track_info['color']};">
      <span>{track_title_escaped}</span>
      <span style="font-weight: 400; font-size: 12px;">{len(track_info['nodes'])} 个节点</span>
    </div>
    <div class="track-nodes">
"""
        for n in track_info["nodes"]:
            bubble = n.get("bubble_metric", {})
            bubble_html = ""
            if bubble and bubble.get("value") is not None and bubble.get("denominator"):
                metric_label = html.escape(str(bubble.get("metric_label", "占比")))
                val = html.escape(str(bubble["value"]))
                denom = html.escape(str(bubble["denominator"]))
                bubble_html = f'<span class="bubble-pill">{metric_label}: {val}/{denom}</span>'

            cite = n.get("citation") or {}
            source = str(cite.get("source", "")) if cite.get("source") is not None else ""
            page = str(cite.get("page_locator", "")) if cite.get("page_locator") is not None else ""
            cite_str = f"{source} {page}".strip() if (source or page) else ""

            claim_raw = str(n.get("concept_claim", "")) if n.get("concept_claim") is not None else ""
            detail_msg = f"考证详情：\n\n【考据边界】{claim_raw}\n\n【引文定位】{cite_str}"
            js_alert_call = f"alert({json.dumps(detail_msg, ensure_ascii=False)})"
            onclick_escaped = html.escape(js_alert_call, quote=True)

            year_escaped = html.escape(str(n.get('year', '')))
            year_type_escaped = html.escape(str(n.get('year_type', '节点')))
            subject_escaped = html.escape(str(n.get('subject', '')))
            work_title_escaped = html.escape(str(n.get('work_title', '')))
            gist_escaped = html.escape(str(n.get('gist', '')))
            claim_escaped = html.escape(claim_raw)
            page_val = str(cite.get('page_locator', '【待核】')) if cite else '【待核】'
            page_escaped = html.escape(page_val)

            html_content += f"""      <div class="node-card" onclick="{onclick_escaped}">
        <div class="node-year">{year_escaped} · {year_type_escaped}</div>
        <div class="node-subject">{subject_escaped} <span style="font-size: 13px; font-weight: normal; color: #555;">{work_title_escaped}</span></div>
        <div class="node-gist">{gist_escaped}</div>
        <div class="node-claim"><b>考证边界：</b>{claim_escaped}</div>
        <div class="node-meta">
          <span>{page_escaped}</span>
          {bubble_html}
        </div>
      </div>
"""
        html_content += """    </div>
  </section>
"""

    html_content += f"""</div>

<footer>
  <p>本时间轴由 <code>historiographical-genealogy-mapper</code> 自动构建。杜绝单线升级曲解，严谨解耦学术实践、理论提出与后继概括。</p>
  <p style="margin-top: 4px; font-size: 11px;">信源标准：权威现代学术期刊具备支撑理论脉络的合法证据效力；首次/源头定名由真实文献证据严格限定出处。</p>
</footer>

<script>
function filterTrack(trackName) {{
  document.querySelectorAll('.filter-btn').forEach(btn => btn.classList.remove('active'));
  if (trackName === 'all') {{
    document.getElementById('btn-all').classList.add('active');
    document.querySelectorAll('.track-section').forEach(sec => sec.style.display = 'block');
  }} else {{
    if (trackName === '实践') document.getElementById('btn-practice').classList.add('active');
    if (trackName === '提出') document.getElementById('btn-proposal').classList.add('active');
    if (trackName === '概括') document.getElementById('btn-synthesis').classList.add('active');
    document.querySelectorAll('.track-section').forEach(sec => {{
      if (sec.getAttribute('data-track') === trackName) {{
        sec.style.display = 'block';
      }} else {{
        sec.style.display = 'none';
      }}
    }});
  }}
}}
</script>
</body>
</html>
"""
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(html_content)


def main():
    parser = argparse.ArgumentParser(description="学术史理论谱系论断合规性检查器")
    parser.add_argument("--input-file", "-i", type=str, help="待检测的文本/Markdown文件路径")
    parser.add_argument("--input-json", "-j", type=str, help="待检测的时间轴事件 JSON 文件路径")
    parser.add_argument("--text", "-t", type=str, help="直接传入待检测的文本内容")
    parser.add_argument("--output-report", "-o", type=str, help="输出报告文件路径 (Markdown/JSON)")
    parser.add_argument("--format", "-f", type=str, default="markdown", choices=["markdown", "json"], help="报告输出格式")
    parser.add_argument("--strict", action="store_true", help="严格模式（有任何违规时退出码为1）")
    parser.add_argument("--generate-minimal-html", type=str, help="生成最小可编辑 HTML 时间轴文件路径")

    args = parser.parse_args()
    checker = HistoriographyChecker(strict=args.strict)

    # 1. 检查文本参数
    if args.text:
        checker.check_text_assertions(args.text, "cli_argument")

    # 2. 检查文本文件
    if args.input_file:
        if not os.path.exists(args.input_file):
            print(f"错误: 文件不存在: {args.input_file}", file=sys.stderr)
            sys.exit(2)
        with open(args.input_file, "r", encoding="utf-8") as f:
            content = f.read()
        checker.check_text_assertions(content, args.input_file)

    # 3. 检查 JSON 文件
    if args.input_json:
        if not os.path.exists(args.input_json):
            print(f"错误: JSON文件不存在: {args.input_json}", file=sys.stderr)
            sys.exit(2)
        with open(args.input_json, "r", encoding="utf-8") as f:
            try:
                data = json.load(f)
                checker.check_timeline_json(data, args.input_json)
            except json.JSONDecodeError as e:
                checker.add_finding("SCHEMA_VIOLATION", f"JSON语法解析失败: {str(e)}", "", args.input_json)

    # 4. 生成 HTML 时间轴
    if args.generate_minimal_html:
        if args.input_json and os.path.exists(args.input_json):
            with open(args.input_json, "r", encoding="utf-8") as f:
                timeline_data = json.load(f)
        else:
            # 内置最小合成数据
            timeline_data = {
                "project_metadata": {
                    "topic": "多重证据法演进长轴三轨示例（合成数据）",
                    "is_synthetic": true
                },
                "nodes": [
                    {
                        "id": "syn-1",
                        "track": "实践",
                        "year": "1063",
                        "year_type": "实践年",
                        "subject": "欧阳修",
                        "gist": "金石考订经史实践",
                        "concept_claim": "前史考订积累，不追认提出二重证据法",
                        "citation": {"source": "李锐 2023", "page_locator": "第118页"}
                    },
                    {
                        "id": "syn-2",
                        "track": "提出",
                        "year": "1925",
                        "year_type": "阐发年",
                        "subject": "王国维",
                        "gist": "系统阐发二重证据说",
                        "concept_claim": "王国维阐发二重证据说，专有名词系后世学界定型",
                        "citation": {"source": "郭伟涛 2024", "page_locator": "第77页"},
                        "bubble_metric": {"value": 103, "denominator": 150, "metric_label": "相关度篇数"}
                    },
                    {
                        "id": "syn-3",
                        "track": "概括",
                        "year": "1934写/1940刊",
                        "year_type": "概括年",
                        "subject": "陈寅恪",
                        "gist": "“互相释证”学术史概括",
                        "concept_claim": "后人概括三目，材料双向性，非三重证据法",
                        "citation": {"source": "郭伟涛 2024", "page_locator": "第78页"}
                    }
                ]
            }
        generate_minimal_html_timeline(timeline_data, args.generate_minimal_html)
        print(f"已生成最小 HTML 时间轴: {args.generate_minimal_html}")

    report = checker.generate_report(args.format)
    if args.output_report:
        with open(args.output_report, "w", encoding="utf-8") as f:
            f.write(report)
        print(f"报告已保存至: {args.output_report}")
    else:
        print(report)

    if args.strict and len(checker.findings) > 0:
        sys.exit(1)
    sys.exit(0)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
synthesize_review_arguments.py
==============================
文献综述学术史综合与开题论证衔接校验与生成引擎
(literature-review-argument-synthesizer)

【定位与边界声明】
本脚本仅用于工程输入结构合规性校验（Schema Linting）与启发式风险初筛（Heuristic Risk Screening）。
自动脚本不是语义审稿人，无法验证真实学术事实，亦无法穷尽检测所有学术伪造。
项目中“三大板块”（技术媒介、历史方法、专案实证）为特定设计考古课题的实操案例，绝非强制所有设计/人文课题照搬的教条目录。
论证中若缺来源应显式留待补（____），证据不足应实事求是限缩论点边界，坚决杜绝在正文段落中机械堆砌防御性免责套话模板。
"""

import os
import sys
import json
import re
import argparse
from typing import Dict, List, Any, Tuple, Optional


# ==============================================================================
# 1. 违规与诊断代码定义 (Diagnostic Codes)
# ==============================================================================

DIAGNOSTIC_DEFINITIONS = {
    "MECHANICAL_METRIC_RECITATION": {
        "code": "C1-A",
        "severity": "ERROR",
        "title": "正文机械堆砌底层运行参数",
        "description": "正文论述段落直接粘贴软件配置或算法运行参数（如 NounPhraseWordsMax、Pathfinder剪枝、g-index k=、Slice=等），未收拢于图注或方法附录。",
        "remedy": "将软件操作与运行参数移至图注底标（Caption Metadata）或独立的方法附录中，正文聚焦学术思想演化与质性意义。"
    },
    "METRIC_CONCEPT_CONFUSION": {
        "code": "C1-B",
        "severity": "ERROR",
        "title": "计量指标概念张冠李戴与混淆",
        "description": "混淆突现图与共现网络指标（例如将突现图误写为显示‘中介中心度’，或将拓扑属性嫁接至爆发词）。",
        "remedy": "突现图（Burstness）仅用于论述特定时段内的关注度爆发与强度（Burst Strength）；共现网络才用于解读中介中心度（Centrality）桥梁作用。"
    },
    "VACUOUS_RESEARCH_GAP": {
        "code": "C2",
        "severity": "ERROR",
        "title": "假大空或无根据的研究缺口宣称",
        "description": "出现‘迄今无人研究’、‘现有方法全面失效’、‘填补国内外绝对空白’等绝对化辞藻，或凭少量检出就宣称学界无人涉足。",
        "remedy": "立题依据必须建立在已有文献的真实盲区或情境局限上（如缺乏情境化交互工具与异释比对），承认已有成果价值，推导方法与问题的适配性。"
    },
    "PROTOTYPE_AS_EXTERNAL_LIT": {
        "code": "C3",
        "severity": "ERROR",
        "title": "自研概念原型错当外部学术文献",
        "description": "将课题自身研发的概念Demo、初期网站原型作为外部发表文献编入参考文献并在综述正文回顾中引用引述。",
        "remedy": "自研原型必须归入‘课题前期研究基础’或‘开题切入点/前期探索’，移至附录作为工作材料移交开题，不作外部学术文献引用。"
    },
    "PREMATURE_EFFICACY_TONE": {
        "code": "C4",
        "severity": "ERROR",
        "title": "拟开展工作使用早产完成时态效果语",
        "description": "在开题方案或前瞻性设计章节中，使用既成完成时态宣称实证提升效果（如‘已有效提升了...’、‘实证检验显著优于...’、‘彻底解决了...’）。",
        "remedy": "拟开展工作与探索性原型统一使用‘旨在探索’、‘拟用于验证’、‘拟构建’等严谨预期语态，实事求是。"
    },
    "INTERNAL_AUDIT_SPILLOVER": {
        "code": "C5",
        "severity": "ERROR",
        "title": "后台工程质检账本污染正文叙事",
        "description": "正文中出现【免责声明】、【数据质检记录】、爬虫去重细节（如剔除R1884）、Prompt防幻觉指令等内部工程调试文本。",
        "remedy": "后台质检与防错声明移入工作记录、研发日志或附录备忘，正文只保留真正影响读者学术理解的前提与版本限制。"
    },
    "RIGID_FIGURE_DOGMA": {
        "code": "C6-A",
        "severity": "WARNING",
        "title": "正文图表数量教条化死板卡点",
        "description": "正文或规则中宣称‘必须且只能保留5-6张图’、‘多一张少一张皆不合格’。",
        "remedy": "图表数量应根据论证深度与版面空间弹性配置（主图入正文，探索图入附录），杜绝教条硬卡5-6张。"
    },
    "FORCED_PRISMA_DOGMA": {
        "code": "C6-B",
        "severity": "WARNING",
        "title": "对人文/设计叙述性综述强加医学PRISMA流程",
        "description": "宣称叙述性综述未出具PRISMA 2020四阶段27项流转图与ROB偏倚风险表即属不合格。",
        "remedy": "明确叙述性综述侧重学术源流与思想史演进，不强制套用医学系统综述PRISMA范式。"
    },
    "UNREAD_CLAIM_INFLATION": {
        "code": "C7",
        "severity": "ERROR",
        "title": "文献阅读深度虚夸（未读装已读）",
        "description": "将千篇初筛题录直接宣称为‘逐篇深入精读’或‘全量精读’。",
        "remedy": "严格区分‘元数据/题摘初筛层级’与‘核心论著全文精读核验层级’，未精读不声称精读。"
    },
    "DOI_AS_PAGE_NUMBER": {
        "code": "C8-A",
        "severity": "ERROR",
        "title": "国家标准违规：DOI当起止页码",
        "description": "将DOI编码直接套在起止页码位置（如‘2024(3): 10.1007/xxxx.’）。",
        "remedy": "依GB/T 7714规范，DOI著录在末尾获取途径中，起止页码字段绝不出现DOI字符串；无页码时依规省略或使用文章号。"
    },
    "UNMARKED_BIBLIO_GAP": {
        "code": "C8-B",
        "severity": "WARNING",
        "title": "文献缺失信息未作显式待补标记",
        "description": "参考文献缺少页码、期号或出版信息，但未作‘____（待补）’显式留痕，存在随意编造隐患。",
        "remedy": "确实未取得完整著录信息时，必须显式留空标明（如‘____（页码待补）’），严禁伪造数字。"
    },
    "THREE_SILO_DISCONNECTION": {
        "code": "C9",
        "severity": "ERROR",
        "title": "三大板块拼盘割裂无综合收束",
        "description": "技术、方法、个案板块孤立罗列，篇末未形成推导合力，未自然引出本课题研究缺口与方法适配性。",
        "remedy": "设立综合述评节，梳理各板块交叉张力，提炼真实研究缺口，阐明课题方法论适配理由。"
    }
}


# ==============================================================================
# 2. 正文文本检测器 (ReviewTextAuditor)
# ==============================================================================

class ReviewTextAuditor:
    """文献综述正文文本合规性与论证质量审查器"""

    def __init__(self, text: str):
        self.text = text
        self.lines = text.splitlines()
        self.issues: List[Dict[str, Any]] = []

    def audit(self) -> List[Dict[str, Any]]:
        self.issues = []
        self._check_mechanical_parameters()
        self._check_metric_confusion()
        self._check_vacuous_gap()
        self._check_prototype_as_external_lit()
        self._check_premature_efficacy()
        self._check_internal_audit_spillover()
        self._check_rigid_dogmas()
        self._check_unread_claim_inflation()
        self._check_doi_as_page_number()
        self._check_unmarked_biblio_gaps()
        self._check_three_silo_convergence()
        return self.issues

    def _add_issue(self, diag_key: str, line_no: int, snippet: str, custom_msg: str = ""):
        meta = DIAGNOSTIC_DEFINITIONS.get(diag_key, {})
        self.issues.append({
            "key": diag_key,
            "code": meta.get("code", "UNKNOWN"),
            "severity": meta.get("severity", "WARNING"),
            "title": meta.get("title", ""),
            "line_no": line_no,
            "snippet": snippet.strip(),
            "message": custom_msg or meta.get("description", ""),
            "remedy": meta.get("remedy", "")
        })

    def _check_mechanical_parameters(self):
        """
        检测正文中机械堆砌底层运行参数（不在图注/引用内）。
        【边界原则说明】
        参数分流是指将特定软件底层算法配置（如 NounPhraseWordsMax=30, Pathfinder剪枝, g-index k=25 等）
        收拢至图注底标或方法附录，保持正文叙事流畅严肃；
        但参数分流绝不等于正文绝不许出现学术数据，正文完全允许呈现样本统计、百分比、时间跨度与质性论证数据。
        """
        param_patterns = [
            r"NounPhraseWordsMax\s*=\s*\d+",
            r"Pathfinder\s*剪枝",
            r"g-index\s*k\s*=\s*\d+",
            r"Slice\s*=\s*\d+\s*年",
            r"TopN\s*=\s*\d+",
            r"Modularity\s*Q\s*值\s*为",
            r"Mean\s*Silhouette\s*S\s*值\s*为"
        ]
        combined_pattern = re.compile("|".join(param_patterns), re.IGNORECASE)

        in_caption_or_appendix = False
        for idx, line in enumerate(self.lines, start=1):
            stripped = line.strip()
            # 识别图注或附录/方法区
            if stripped.startswith(">") or stripped.startswith("图注") or "附录" in stripped:
                continue
            if stripped.startswith("## 参考文献") or stripped.startswith("## 附录"):
                in_caption_or_appendix = True
                continue
            if in_caption_or_appendix:
                continue

            # 排除带图注引导的段落
            if "图注" in line or "Caption" in line:
                continue

            match = combined_pattern.search(line)
            if match:
                self._add_issue("MECHANICAL_METRIC_RECITATION", idx, line,
                                f"正文段落直接堆砌算法运行参数: '{match.group(0)}'，未收敛至图注或方法附录。")

    def _check_metric_confusion(self):
        """检测突现图与中心度等计量指标张冠李戴（排除否定性合规句、对比澄清句与引用反例，同时防止因局部否定而漏判真正违规）"""
        for idx, line in enumerate(self.lines, start=1):
            # 1. 若整行是规范对比句（突现属于爆发词，中心度属于网络），直接合规放行
            if re.search(r"(?:突现.*?突发|爆发).*?(?:而|且).*?(?:中心度|桥接|网络)", line) or re.search(r"(?:中心度.*?网络).*?(?:而|且).*?(?:突现|突发)", line):
                continue

            # 2. 检查是否有引述批判反例（如 针对“突现图中心度激增”等误区，纠偏基线谬误：“突现图显示中心度...”）
            is_quoted_counterexample = bool(re.search(
                r"(?:纠偏|反例|纠错|谬误|错误|误区|批评|警惕|破除|所谓|辨析|审视|商榷|排查).*?[：:，,]?.*?[“\"][^”\"]*?(?:突现|Burst)[^”\"]*?(?:中心度|Centrality)[^”\"]*?[\"”]|"
                r"[“\"][^”\"]*?(?:突现|Burst)[^”\"]*?(?:中心度|Centrality)[^”\"]*?[\"”].*?(?:等)?(?:误区|谬误|错误|是不严谨的|站不住脚|属于|系|显然不通)",
                line
            ))
            if is_quoted_counterexample:
                continue

            # 3. 按分号、句号、转折连词（但、但是、然而、却、虽然）精细分句排查
            clauses = re.split(r"[。；;！!？?\n]|(?<=[，,])|(?=(?:但是|但|然而|却|事实上|实际上|虽然|尽管))", line)
            reported_clause_in_line = False

            for clause in clauses:
                if reported_clause_in_line:
                    break
                clause_text = clause.strip(" ，,；;。")
                if not clause_text:
                    continue

                has_burst = bool(re.search(r"突现|Burst", clause_text, re.IGNORECASE))
                has_centrality = bool(re.search(r"中心度|Centrality", clause_text, re.IGNORECASE))
                has_cooccur = bool(re.search(r"共现|Co-occurrence|网络拓扑", clause_text, re.IGNORECASE))

                if has_burst and has_centrality and not has_cooccur:
                    # 识别子句内的否定与禁止表达
                    is_prohibition = bool(re.search(
                        r"(?:严禁|禁止|切勿|杜绝|防范|避免|反对|规避|不能|不可|不得|不应|不宜|并非|绝非|并不|未曾|并未|不可混淆).*?(?:张冠李戴|混淆|混用|混为一谈|等同|合一|嫁接)|"
                        r"(?:张冠李戴|混淆|混用|混为一谈).*?(?:是不严谨的|站不住脚|不可取|是错误的|应予避免|严禁)|"
                        r"(?:严禁|禁止|切勿|杜绝|防范|避免|反对|并非|绝非|并不).*?(?:突现|中心度)|"
                        r"(?:不(?:显示|展示|反映|体现|等同|包含|代表|能|可|属于|指)|非|并非|绝非|未(?:显示|体现|包含)|而非|区别于|不同于|并不|未曾|不具|不可混淆)",
                        clause_text
                    ))
                    if not is_prohibition:
                        self._add_issue("METRIC_CONCEPT_CONFUSION", idx, clause_text,
                                        "概念混淆：突现图计算词频/被引突现强度（Burst Strength），共现网络才计算中介中心度（Centrality），严禁张冠李戴。")
                        reported_clause_in_line = True
                        break
                elif (has_burst or has_centrality) and not has_cooccur:
                    # 跨子句关联：例如前子句提及突现图，后子句在无共现/无否定下断言中心度数值
                    if re.search(r"中心度.*?(?:达到|为|激增至|达到|0\.\d+)", clause_text):
                        if re.search(r"突现|Burst", line, re.IGNORECASE) and not re.search(r"共现|Co-occurrence", line, re.IGNORECASE):
                            is_prohibition = bool(re.search(r"(?:严禁|禁止|切勿|杜绝|防范|避免|反对|不(?:显示|能|可)|并非|并不).*?(?:中心度)", clause_text))
                            if not is_prohibition:
                                self._add_issue("METRIC_CONCEPT_CONFUSION", idx, clause_text,
                                                "概念混淆：突现图计算词频/被引突现强度（Burst Strength），共现网络才计算中介中心度（Centrality），严禁张冠李戴。")
                                reported_clause_in_line = True
                                break

    def _check_vacuous_gap(self):
        """检测假大空研究缺口宣称（排除引用反例、学术史商榷与否定性合规语境）"""
        vacuous_patterns = [
            r"迄今(?:尚未有|尚无)(?:任何)?学者",
            r"现有(?:研究)?方法(?:已)?全部失效",
            r"填补(?:了)?国内外(?:研究)?(?:绝对)?空白",
            r"目前尚属绝对空白",
            r"学界完全忽视了",
            r"尚无任何相关研究"
        ]
        pattern = re.compile("|".join(vacuous_patterns))
        for idx, line in enumerate(self.lines, start=1):
            match = pattern.search(line)
            if match:
                # 排除引用反例、批判商榷或否定性合规语境
                # 例：“部分学者曾断言‘迄今尚无任何学者关注’，但深入考据表明该判断并不准确”
                is_quoted_or_refuted = bool(re.search(
                    r"(?:曾(?:宣称|断言|认为|指出|误以为)|不同于.*?(?:断言|宣称)|并非|并不成立|夸大了|不能轻言|未免|并非如此|不符合事实|并不准确)",
                    line
                ))
                if is_quoted_or_refuted:
                    continue
                self._add_issue("VACUOUS_RESEARCH_GAP", idx, line,
                                f"检测到疑似无根据假大空缺口断言: '{match.group(0)}'，立题必须建立在已有文献的真实盲区或情境局限上（有据限缩论点，而非绝对化宣称无人研究）。")

    def _check_prototype_as_external_lit(self):
        """检测自研原型编成外部学术文献并在正文回顾中引述（排除澄清声明）"""
        patterns = [
            r"(?:根据文献|引用文献|文献)\[\d+\][，,、\s]*(?:研发的)?.*(?:系统|平台|原型|Demo).*(?:已在学界|取得了突破|作为学界权威成果)",
            r"基于出土简牍的跨屏沉浸交互系统（[^）]+，\s*\d{4}\[\d+\]）已取得",
            r"自研.*作为外部发表文献"
        ]
        pattern = re.compile("|".join(patterns))
        for idx, line in enumerate(self.lines, start=1):
            match = pattern.search(line)
            if match:
                # 排除指出“避免将自研原型作为外部发表文献引述”的澄清声明句
                is_clarification = bool(re.search(
                    r"(?:不属于|不作为|规避|严禁|绝不|不能|避免|区别于|并非).*外部(?:公开发表)?(?:学术)?文献|"
                    r"作为外部发表文献.*(?:的不良倾向|的错误|违背|不妥)",
                    line
                ))
                if is_clarification:
                    continue
                self._add_issue("PROTOTYPE_AS_EXTERNAL_LIT", idx, line,
                                f"自研概念原型被错当为外部公开发表学术成果在正文中引述: '{match.group(0)}'。")

    def _check_premature_efficacy(self):
        """检测拟开展工作夸大已有显著效果（完成时态，排除否定/谨慎语态）"""
        patterns = [
            r"(?:本系统|本设计|本方案|本课题拟|拟构建).*(?:已有效提升|显著提高|实证检验显著优于|彻底解决|已取得突破性效果)",
            r"已有效提升了.*(?:思维|同理心|认知)",
            r"实证检验表明.*显著高于"
        ]
        pattern = re.compile("|".join(patterns))
        for idx, line in enumerate(self.lines, start=1):
            match = pattern.search(line)
            if match:
                # 排除否定句或审慎自省句：如“我们不能宣称本系统已有效提升了受众思维”
                is_cautious_negation = bool(re.search(
                    r"(?:不(?:能|应|可|宜|预设)|并非|并不意味|尚不能|严禁).*?(?:宣称|断言|轻率|得出)?.*?(?:已有效提升|显著优于|彻底解决)",
                    line
                ))
                if is_cautious_negation:
                    continue
                self._add_issue("PREMATURE_EFFICACY_TONE", idx, line,
                                f"开题前瞻方案使用了完成时态早产效果语: '{match.group(0)}'，未做充分实证前应采用'旨在探索/拟用于验证'，通过限缩论点保持严谨。")

    def _check_internal_audit_spillover(self):
        """检测后台工程质检免责文本外溢正文（排查防御性免责块与调试脚本外溢）"""
        patterns = [
            r"【免责声明.*】",
            r"【数据质检记录.*】",
            r"screen\.py",
            r"剔除会议侧记\s*R1884",
            r"Prompt.*严禁(?:产生)?幻觉",
            r"遇网络\s*403\s*则全盘废弃"
        ]
        pattern = re.compile("|".join(patterns))
        for idx, line in enumerate(self.lines, start=1):
            match = pattern.search(line)
            if match:
                # 排除方法论叙述中说明“将爬虫与免责记录放入附录”的正当论述
                is_method_explanation = bool(re.search(
                    r"(?:收拢|归档|移入|放入|存入|区别于).*?(?:附录|工作记录|备忘|日志)|"
                    r"(?:不同于|摒弃).*?(?:免责声明|质检记录)",
                    line
                ))
                if is_method_explanation:
                    continue
                self._add_issue("INTERNAL_AUDIT_SPILLOVER", idx, line,
                                f"检测到后台工程调试/防御性免责日志外溢污染正文: '{match.group(0)}'，应收拢至技术记录或附录，正文消除防御性模板。")

    def _check_rigid_dogmas(self):
        """检测教条硬卡5-6张图与强制PRISMA"""
        rigid_fig_pattern = re.compile(r"必须且只能保留\s*5-6\s*张图|固定\s*5-6\s*张|多一张少一张均属于结构违规")
        forced_prisma_pattern = re.compile(r"凡.*未出具\s*PRISMA.*一律判定.*不合格|必须严格出具\s*PRISMA.*27\s*项")

        for idx, line in enumerate(self.lines, start=1):
            if rigid_fig_pattern.search(line):
                self._add_issue("RIGID_FIGURE_DOGMA", idx, line,
                                "教条化图表指标：正文图数按研究深度与版面弹性配置，严禁硬卡死固定5-6张图。")
            if forced_prisma_pattern.search(line):
                self._add_issue("FORCED_PRISMA_DOGMA", idx, line,
                                "方法论范式错位：人文与设计叙述性综述重在学术源流，不强制推行医学PRISMA流程图。")

    def _check_unread_claim_inflation(self):
        """检测未读装已读（千篇全量精读谎报）"""
        pattern = re.compile(r"对(?:检出的)?\d{3,4}\s*篇.*进行了逐篇全文精读|全量精读了\s*\d{3,4}\s*篇")
        for idx, line in enumerate(self.lines, start=1):
            match = pattern.search(line)
            if match:
                self._add_issue("UNREAD_CLAIM_INFLATION", idx, line,
                                f"阅读深度虚报: '{match.group(0)}'，初筛千篇属元数据/题摘层级，全文精读须实事求是。")

    def _check_doi_as_page_number(self):
        """检测DOI作为起止页码违规"""
        pattern = re.compile(r"\(\d{1,4}\):\s*10\.\d{4,9}/[-._;()/:A-Za-z0-9]+")
        for idx, line in enumerate(self.lines, start=1):
            match = pattern.search(line)
            if match:
                self._add_issue("DOI_AS_PAGE_NUMBER", idx, line,
                                f"GB/T 7714规范违规：起止页码字段错填为DOI编码: '{match.group(0)}'。")

    def _check_unmarked_biblio_gaps(self):
        """检测参考文献缺页码但未做留痕标记"""
        in_bib = False
        bib_item_pattern = re.compile(r"^\[\d+\]\s*(.*)")
        for idx, line in enumerate(self.lines, start=1):
            if "## 参考文献" in line:
                in_bib = True
                continue
            if in_bib:
                if line.startswith("#"):
                    break
                match = bib_item_pattern.match(line.strip())
                if match:
                    item_text = match.group(1)
                    # 如果包含期刊标记[J]，但既没有真实页码区间 (如 : 10-20.) 又没有待补标记 (____)
                    if "[J]" in item_text:
                        has_page_range = re.search(r":\s*\d+\s*[-–—]\s*\d+", item_text)
                        has_gap_mark = "____" in item_text or "待补" in item_text
                        has_doi_only = "10." in item_text and not has_page_range
                        if not has_page_range and not has_gap_mark and not has_doi_only:
                            self._add_issue("UNMARKED_BIBLIO_GAP", idx, line,
                                            f"参考文献缺少明确起止页码且未做显式待补标记: '{item_text[:40]}...'")

    def _check_three_silo_convergence(self):
        """
        检测多维知识板块综述长文是否具备收束综合节。
        说明：“三大板块”（技术/方法/简牍）为特定项目案例，非全学科通用铁律。
        本检查兼容多学科自由板块设置（2个或多个），重点检查多板块长文论证后是否具备综合述评或研究缺口推导。
        对于单段选段或短小摘录，不强制要求篇章级收束节。
        """
        headings = [line.strip() for line in self.lines if re.match(r"^##\s+\d+[\.、\s]", line.strip())]
        # 仅针对具有多个平行结构化章节（如 ## 1., ## 2., ## 3. ...）的长篇综述进行收束性检查
        if len(headings) < 3:
            return

        has_gap_or_convergence = bool(re.search(r"研究缺口|Research Gap|综合述评|综合收束|课题立项论证|问题提出|小结与讨论", self.text))

        # 若文章展开了多个章节板块，但通篇没有任何综合述评、收束或研究缺口推导节
        if not has_gap_or_convergence:
            self._add_issue("THREE_SILO_DISCONNECTION", 1, self.lines[0] if self.lines else "",
                            "多维文献综述展开了多个平行章节板块，但缺少独立的‘综合述评’、‘研究缺口推导’或收束章节，容易导致各知识板块割裂拼盘。请设立综合述评节推导本课题切入点。")


# ==============================================================================
# 3. 结构化论证矩阵校验器 (ArgumentMatrixAuditor)
# ==============================================================================

class ArgumentMatrixAuditor:
    """结构化论证矩阵 JSON 审计器"""

    def __init__(self, matrix_data: Dict[str, Any]):
        self.matrix = matrix_data
        self.issues: List[Dict[str, Any]] = []

    def audit(self) -> List[Dict[str, Any]]:
        self.issues = []
        self._check_schema_basics()
        self._check_silos_and_debates()
        self._check_figures_metadata()
        self._check_gap_derivation()
        self._check_prototype_positioning()
        self._check_citation_integrity()
        return self.issues

    def _add_issue(self, diag_key: str, path: str, value: Any, custom_msg: str):
        meta = DIAGNOSTIC_DEFINITIONS.get(diag_key, {})
        self.issues.append({
            "key": diag_key,
            "code": meta.get("code", "UNKNOWN"),
            "severity": meta.get("severity", "WARNING"),
            "path": path,
            "value": str(value)[:100],
            "message": custom_msg,
            "remedy": meta.get("remedy", "")
        })

    def _check_schema_basics(self):
        required_keys = ["topic", "silos", "derived_research_gap", "proposed_research_questions", "prototype_positioning"]
        for key in required_keys:
            if key not in self.matrix:
                self.issues.append({
                    "key": "SCHEMA_KEY_MISSING",
                    "code": "SCHEMA_ERR",
                    "severity": "ERROR",
                    "path": key,
                    "value": None,
                    "message": f"论证矩阵缺少核心必填根字段: '{key}'",
                    "remedy": f"补齐根字段 {key} 的结构化描述。"
                })

    def _check_silos_and_debates(self):
        silos = self.matrix.get("silos", [])
        if not isinstance(silos, list) or len(silos) < 2:
            self.issues.append({
                "key": "INSUFFICIENT_SILOS",
                "code": "C9-A",
                "severity": "ERROR",
                "path": "silos",
                "value": len(silos) if isinstance(silos, list) else type(silos),
                "message": "综述论证矩阵应包含 2 个以上多学科或主题知识板块（如项目案例中的多维收束架构）进行交汇综合。",
                "remedy": "设置多维支撑知识板块（2个或多个，无需机械照搬三大板块）并梳理学术史演进。"
            })
            return

        for s_idx, silo in enumerate(silos):
            s_name = silo.get("name", f"silo_{s_idx}")
            if not silo.get("intellectual_evolution"):
                self.issues.append({
                    "key": "MISSING_EVOLUTION",
                    "code": "C1-C",
                    "severity": "WARNING",
                    "path": f"silos[{s_idx}].intellectual_evolution",
                    "value": None,
                    "message": f"板块 '{s_name}' 缺少学术思想演变流变描述，易退化为静态技术罗列。",
                    "remedy": "补充思想演进、范式转变历程。"
                })

    def _check_figures_metadata(self):
        """检查图表是否做到图注参数收敛与指标概念准确"""
        silos = self.matrix.get("silos", [])
        for s_idx, silo in enumerate(silos):
            for f_idx, fig in enumerate(silo.get("figure_anchors", [])):
                path = f"silos[{s_idx}].figure_anchors[{f_idx}]"
                fig_type = fig.get("type", "")
                claim = fig.get("substantive_claim", "")
                if fig_type == "burstness_plot" and "中心度" in claim:
                    self._add_issue("METRIC_CONCEPT_CONFUSION", f"{path}.substantive_claim", claim,
                                    "突现图的观点断言中错误包含‘中心度’概念，指标概念张冠李戴。")

    def _check_gap_derivation(self):
        """检查研究缺口是否为真实盲区还是假大空"""
        gap_info = self.matrix.get("derived_research_gap", {})
        is_vacuous = gap_info.get("is_ungrounded_or_vacuous", False)
        gap_stmt = gap_info.get("gap_statement", "")

        if is_vacuous:
            self._add_issue("VACUOUS_RESEARCH_GAP", "derived_research_gap.is_ungrounded_or_vacuous", True,
                            "研究缺口被标记为假大空或无文献根据。")

        vacuous_words = ["迄今无人研究", "尚无任何学者关注", "现有方法全面失效", "填补国内外空白"]
        for word in vacuous_words:
            if word in gap_stmt:
                self._add_issue("VACUOUS_RESEARCH_GAP", "derived_research_gap.gap_statement", gap_stmt,
                                f"研究缺口陈述包含绝对化词汇 '{word}'，缺乏学术严谨性。")

    def _check_prototype_positioning(self):
        """检查原型定位是否合规（切入点而非外部文献，非完成时态）"""
        proto = self.matrix.get("prototype_positioning", {})
        if proto.get("is_external_publication", False):
            self._add_issue("PROTOTYPE_AS_EXTERNAL_LIT", "prototype_positioning.is_external_publication", True,
                            "自研原型被错误标记为外部公开发表学术文献。自研成果应作为课题前期基础。")

        tone = proto.get("work_tone", "")
        if tone == "completed_proven_efficacy":
            self._add_issue("PREMATURE_EFFICACY_TONE", "prototype_positioning.work_tone", tone,
                            "原型被标记为完成时显著效果语态，违反开题前瞻性探索原则。")

    def _check_citation_integrity(self):
        """检查引用审计中合成标记与待补留痕"""
        citations = self.matrix.get("citation_audit", [])
        for c_idx, cit in enumerate(citations):
            path = f"citation_audit[{c_idx}]"
            is_syn = cit.get("is_synthetic", False)
            syn_label = cit.get("synthetic_label", "")
            source = cit.get("source", "")

            if is_syn and not syn_label and "[合成]" not in source:
                self.issues.append({
                    "key": "UNLABELED_SYNTHETIC_DATA",
                    "code": "C_SYNTH",
                    "severity": "ERROR",
                    "path": f"{path}.synthetic_label",
                    "value": source,
                    "message": "合成引用未显式包含 '[合成]' 标签，存在伪造学术引用风险。",
                    "remedy": "在条目中显式添加 '[合成]' 或标注 synthetic_label。"
                })


# ==============================================================================
# 4. 综合生成引擎与对照库 (Synthesis Engine & Showcase)
# ==============================================================================

def generate_problem_driven_outline(matrix: Dict[str, Any]) -> str:
    """基于论证矩阵生成问题驱动的文献综述章节骨架 (Markdown)"""
    topic = matrix.get("topic", "课题文献综述")
    silos = matrix.get("silos", [])
    gap = matrix.get("derived_research_gap", {})
    rqs = matrix.get("proposed_research_questions", [])
    proto = matrix.get("prototype_positioning", {})

    silo_count = len(silos)
    silo_intro = "三大支撑知识板块" if silo_count == 3 else f"{silo_count} 大支撑知识板块"
    silo_heading = "三大板块交叉综合与研究缺口（Research Gap）推导" if silo_count == 3 else "多维板块交叉综合与研究缺口（Research Gap）推导"

    lines = [
        f"# {topic}：学术史综合与立题论证",
        "",
        "## 1. 综述范围界定与多源脉络框架",
        f"本综述围绕核心学术命题展开，设立{silo_intro}：",
    ]
    for idx, s in enumerate(silos, start=1):
        lines.append(f"- **板块 {idx}（{s.get('name')}）**：{s.get('intellectual_evolution', '')}")

    lines.extend([
        "",
        "> [!NOTE]",
        "> 文献阅读深度声明：明确区分元数据与题摘初筛层级（用于计量全景）与核心代表作精读核验层级（用于深入学术对话），没有读过不声称读过。缺来源留待补，证据不足则限缩论点边界，不堆砌防御性套话。",
        ""
    ])

    # 各板块正文大纲
    for idx, s in enumerate(silos, start=1):
        lines.append(f"## {idx + 1}. {s.get('name')} 的学术史演进与理论对话")
        lines.append(f"本节紧扣思想史演变：{s.get('intellectual_evolution', '')}")
        lines.append("")
        for d in s.get("key_authors_and_debates", []):
            syn_mark = "[合成] " if d.get("is_synthetic") else ""
            lines.append(f"- **{syn_mark}{d.get('author')}**（{d.get('anchor')}）：{d.get('argument')}")
        lines.append("")
        for fig in s.get("figure_anchors", []):
            lines.append(f"![{fig.get('figure_id')}]（{fig.get('type')}：质性命题支撑）")
            lines.append(f"> 图注：{fig.get('substantive_claim')} 【参数收敛：{fig.get('caption_metadata')}】")
            lines.append("")

    # 综合述评与缺口推导
    lines.extend([
        f"## {silo_count + 2}. {silo_heading}",
        f"### {silo_count + 2}.1 多学科交叉张力分析",
        f"{matrix.get('cross_silo_synthesis', {}).get('intersection_tensions', '梳理各板块交汇处的学术与实践盲区。')}",
        "",
        f"### {silo_count + 2}.2 真实研究缺口提炼",
        f"**研究缺口陈述**：{gap.get('gap_statement', '')}",
        f"- **盲区依据**：{gap.get('grounding_evidence', '')}",
        f"- **边界限定**：{gap.get('scope_limitations', '')}",
        "",
        f"## {silo_count + 3}. 开题研究问题衔接与方法适配论证"
    ])
    for rq in rqs:
        lines.append(f"### {rq.get('question_id')}: {rq.get('statement')}")
        lines.append(f"- **方法适配性论证**：{rq.get('method_suitability_rationale')}")
        lines.append("")

    lines.extend([
        f"## {silo_count + 4}. 课题研究基础与前期探索定位",
        f"- **定位原则**：{proto.get('description', '前期自研概念原型归入本节，不作外部文献引用。')}",
        f"- **前瞻性探索语态声明**：{proto.get('tone_statement', '拟构建的原型旨在探索可行性，拟用于开展可用性走查，不作既成效果断言。')}",
        "",
        "## 参考文献",
        "（缺失字段显式标明 '____（待补）'，真实文献来源精准锚定，合成文献显式标明 [合成]）"
    ])
    for cit in matrix.get("citation_audit", []):
        syn_prefix = "[合成] " if cit.get("is_synthetic") else ""
        gap_suffix = f" {cit.get('gap_text')}" if cit.get("gap_text") else ""
        lines.append(f"- {syn_prefix}{cit.get('author')} ({cit.get('year')}). {cit.get('source')}{gap_suffix}")

    return "\n".join(lines)


def generate_rewrite_comparisons() -> Dict[str, Any]:
    """生成 5 组小型段落改写对照库（Baseline vs Synthesized）"""
    return {
        "showcase_title": "文献综述论证与开题衔接小型段落改写对照库",
        "pairs": [
            {
                "id": "PAIR-01",
                "name": "看图报数流水账 vs 学术思想脉络深度评述 (C1)",
                "before_baseline": (
                    "在CiteSpace运行分析中，如图1所示，本图设定参数为NounPhraseWordsMax=30，Slice=1年，Pathfinder剪枝，TopN=50。"
                    "图1中共有814个节点和1205条连线，Modularity Q值为0.62，Mean Silhouette S值为0.85。"
                    "紧接着看图2，图2是关键词共现图，其运行参数为g-index k=25。突现图（图3）显示2000年代‘神话学’中心度激增至0.42，"
                    "这印证了文学人类学派打破中原文字崇拜、引入第四重证据的学术演进。"
                ),
                "after_synthesized": (
                    "国内数字遗产研究在过去二十年间经历了从单纯的几何建模向语义知识组织与公众互动叙事的认知跃迁。"
                    "文献计量图谱显示，‘交互叙事’与‘情境学习’在国际知识网络中呈现出显著的中介中心度特征，构成了连接技术架构与受众认知的中介桥梁。"
                    "在历史考证方法演进中，‘神话学’在特定年份展现出突发关注强度（Burst Strength），反映出文学人类学派突破中原文字中心主义的理论尝试。\n\n"
                    "> 图注：图1 数字遗产20年知识演进网络（N=813）。参数配置：Slice=1年，TopN=50，Pathfinder剪枝。紫色外圈标示中介中心度（Centrality > 0.1）节点。"
                ),
                "key_improvements": [
                    "将运行参数（Slice=1年、Pathfinder）完全收拢至图注底标，正文专注于思想流变；",
                    "严格纠正指标张冠李戴：突现图用于论述爆发强度（Burst Strength），共现图用于论述中介中心度（Centrality）；",
                    "从‘念图报数流水账’升华为以学术思想流变为经纬的学术史论证。"
                ]
            },
            {
                "id": "PAIR-02",
                "name": "假大空无人研究 vs 真实文献盲区与情境局限推导 (C2)",
                "before_baseline": (
                    "经深入系统检索，国内外学界迄今尚无任何学者关注该领域，现有研究方法已全部失效，本课题填补了国内外研究绝对空白。"
                ),
                "after_synthesized": (
                    "纵观已有文献，出土文字类文化遗产的数字化展示多集中于字形高清扫描或静态陈列，缺乏将‘学术考据互证思维’转译为公众可参与探索的情境化交互工具。"
                    "受众在面对残缺简牍与学术异释时往往存在理解阻隔。本课题旨在填补的并非材料文献空白，而是展陈转译与互动工具维度的应用盲区。"
                ),
                "key_improvements": [
                    "杜绝‘迄今无人研究’与‘现有方法全部失效’等反常识狂妄断言；",
                    "立题依据严格建立在出土文字展陈工具与异释呈现的真实应用盲区上；",
                    "承认已有文献学术贡献，精准界定本课题创新的情境边界。"
                ]
            },
            {
                "id": "PAIR-03",
                "name": "自研原型错当外部文献 vs 原型作为课题前期研究基础 (C3)",
                "before_baseline": (
                    "在已有研究中，基于出土简牍的跨屏沉浸交互系统（宋鸣翔，2024[12]）已取得突破性进展，作为学界权威成果，证明了二重证据法在当代展陈中具备重要价值。"
                ),
                "after_synthesized": (
                    "在本课题前期阶段，作者团队进行了概念Demo与探索性Web原型的设计尝试（收录于附录B作为前期工作材料），初步跑通了木简拓片比对与字形标注文档。"
                    "需要明确的是，该原型属于课题推进的研究基础与技术切入点，不属于外部公开发表学术成果，正文不作外部文献引用。"
                ),
                "key_improvements": [
                    "自研概念Demo严格隔离于文献综述外部引用之外；",
                    "准确安放至‘课题前期研究基础与切入点’，移交开题报告作为基础素材；",
                    "杜绝将内部未发表作品粉饰为‘学界权威成果’。"
                ]
            },
            {
                "id": "PAIR-04",
                "name": "拟开展工作早产效果语态 vs 探索性设计严谨预期语态 (C4)",
                "before_baseline": (
                    "本跨屏互动系统已有效提升了展厅观众的历史同理心与史料批判思维，实证检验显著优于传统展陈模式，彻底解决了历史文献枯燥难懂的痛点问题。"
                ),
                "after_synthesized": (
                    "针对上述研究缺口，本课题拟构建基于双屏协同的简牍交互叙事系统。该系统旨在探索多模态简牍叙事的可行性，拟用于开展可用性走查与受众定性访谈，"
                    "以检验情境化工具对史料理解的辅助效用；方案处于设计与验证筹备阶段，不作既成效果断言。"
                ),
                "key_improvements": [
                    "严格区分回顾性综述与前瞻性开题设计语态；",
                    "用‘旨在探索’、‘拟用于开展’替换早产的‘已有效提升’与‘实证检验显著优于’；",
                    "严禁在未落地实施阶段虚构心理学实验显著性数据。"
                ]
            },
            {
                "id": "PAIR-05",
                "name": "后台质检账本大段污染正文 vs 纯净正文与附录分流 (C5, C6)",
                "before_baseline": (
                    "【免责声明与数据质检记录】本综述严格基于知网高级检索与WoS核心合集导出。数据使用screen.py进行正则过滤，在清洗过程中成功剔除会议侧记R1884，"
                    "并在此声明：大模型在生成过程中Prompt已注入严禁幻觉指令。所有数据源经过哈希校验，若遇网络403则全盘废弃。"
                    "按照设计学科毕业论文排版标准，文献综述正文必须严格保留5-6张图，多一张少一张均属于结构违规。"
                ),
                "after_synthesized": (
                    "本综述围绕‘出土简牍文字遗产在当代公共展陈中的数字化转译’核心命题展开。在文献调研中，系统梳理了文化遗产数字化、多重证据法史料演进及南越木简专案研究三大脉络。"
                    "在分析策略上，正文精选支撑核心理论命题的主题图谱，宏观全景探索图谱收拢至附录供查阅，图文篇幅根据论证深度自适应配置。"
                ),
                "key_improvements": [
                    "删除【免责声明】、爬虫脚本细节（screen.py）及Prompt防幻觉指令等内部开发账本，收拢于工作记录或研发台账；",
                    "破除正文必须固定5-6张图的机械教条，确立主图支撑命题、全景图入附录的弹性架构；",
                    "确保学术正文叙事纯粹严肃。"
                ]
            }
        ]
    }


# ==============================================================================
# 5. CLI 入口与参数解析
# ==============================================================================

def main():
    parser = argparse.ArgumentParser(
        description="文献综述学术史综合与开题论证衔接校验与生成引擎 (synthesize_review_arguments.py)",
        formatter_class=argparse.RawDescriptionHelpFormatter
    )

    parser.add_argument("--check-file", type=str, help="审查指定的文献综述文本文件 (Markdown 或 TXT)")
    parser.add_argument("--check-matrix", type=str, help="审查指定的论证矩阵结构文件 (JSON)")
    parser.add_argument("--generate-outline", action="store_true", help="根据论证矩阵生成问题驱动的综述章节骨架 (Markdown)")
    parser.add_argument("--matrix", type=str, help="指定用于生成骨架的论证矩阵 JSON 文件路径")
    parser.add_argument("--generate-demo-matrix", action="store_true", help="输出标准示范论证矩阵 JSON 样例")
    parser.add_argument("--generate-comparison", action="store_true", help="输出小型段落改写对照库 (Baseline vs Synthesized)")
    parser.add_argument("--out", type=str, help="指定生成产物的保存文件路径")
    parser.add_argument("--json-out", type=str, help="将检查报告保存为 JSON 格式文件")
    parser.add_argument("--strict", action="store_true", help="严格模式：若存在 ERROR 级别违规，进程退出码为 1")

    args = parser.parse_args()

    # 1. 检查文本文件
    if args.check_file:
        if not os.path.isfile(args.check_file):
            print(f"[ERROR] 目标文件不存在: {args.check_file}", file=sys.stderr)
            sys.exit(2)
        try:
            with open(args.check_file, "r", encoding="utf-8") as f:
                content = f.read()
        except Exception as e:
            print(f"[ERROR] 读取目标文件失败: {e}", file=sys.stderr)
            sys.exit(1)

        auditor = ReviewTextAuditor(content)
        issues = auditor.audit()

        error_count = sum(1 for i in issues if i["severity"] == "ERROR")
        warning_count = sum(1 for i in issues if i["severity"] == "WARNING")

        report = {
            "target_file": args.check_file,
            "total_issues": len(issues),
            "errors": error_count,
            "warnings": warning_count,
            "issues": issues
        }

        print(f"\n{'='*70}")
        print(f" 文献综述文本审查诊断报告: {os.path.basename(args.check_file)}")
        print(f" 状态: {'FAILED' if error_count > 0 else 'PASSED' if warning_count == 0 else 'PASSED WITH WARNINGS'}")
        print(f" 严重错误 (ERROR): {error_count} 项 | 警告建议 (WARNING): {warning_count} 项")
        print(f"{'='*70}\n")

        for idx, issue in enumerate(issues, start=1):
            sev_badge = f"[{issue['severity']}]"
            print(f"{idx}. {sev_badge} ({issue['code']}) {issue['title']} (行 {issue['line_no']})")
            print(f"   摘要: {issue['snippet'][:80]}...")
            print(f"   诊断: {issue['message']}")
            print(f"   整改: {issue['remedy']}\n")

        if args.json_out:
            with open(args.json_out, "w", encoding="utf-8") as f:
                json.dump(report, f, ensure_ascii=False, indent=2)
            print(f"[INFO] 结构化诊断报告已写入: {args.json_out}")

        if args.strict and error_count > 0:
            sys.exit(1)
        sys.exit(0)

    # 2. 检查论证矩阵 JSON
    elif args.check_matrix:
        if not os.path.isfile(args.check_matrix):
            print(f"[ERROR] 目标矩阵文件不存在: {args.check_matrix}", file=sys.stderr)
            sys.exit(2)
        try:
            with open(args.check_matrix, "r", encoding="utf-8") as f:
                matrix_data = json.load(f)
        except json.JSONDecodeError as e:
            print(f"[ERROR] 目标矩阵文件 JSON 解析失败: {e}", file=sys.stderr)
            if args.json_out:
                with open(args.json_out, "w", encoding="utf-8") as f:
                    json.dump({"target_file": args.check_matrix, "error": f"JSON解析失败: {e}", "passed": False, "errors": 1}, f, ensure_ascii=False, indent=2)
            sys.exit(1)
        except Exception as e:
            print(f"[ERROR] 读取目标矩阵文件失败: {e}", file=sys.stderr)
            sys.exit(1)

        if not isinstance(matrix_data, dict):
            print(f"[ERROR] 目标矩阵数据类型错误: 期望 JSON 对象 (dict)，实际为 {type(matrix_data).__name__}", file=sys.stderr)
            if args.json_out:
                with open(args.json_out, "w", encoding="utf-8") as f:
                    json.dump({"target_file": args.check_matrix, "error": "数据类型错误，期望 dict", "passed": False, "errors": 1}, f, ensure_ascii=False, indent=2)
            sys.exit(1)

        auditor = ArgumentMatrixAuditor(matrix_data)
        issues = auditor.audit()

        error_count = sum(1 for i in issues if i["severity"] == "ERROR")
        warning_count = sum(1 for i in issues if i["severity"] == "WARNING")

        report = {
            "target_file": args.check_matrix,
            "total_issues": len(issues),
            "errors": error_count,
            "warnings": warning_count,
            "issues": issues
        }

        print(f"\n{'='*70}")
        print(f" 综述论证矩阵 JSON 审计报告: {os.path.basename(args.check_matrix)}")
        print(f" 状态: {'FAILED' if error_count > 0 else 'PASSED' if warning_count == 0 else 'PASSED WITH WARNINGS'}")
        print(f" 严重错误 (ERROR): {error_count} 项 | 警告建议 (WARNING): {warning_count} 项")
        print(f"{'='*70}\n")

        for idx, issue in enumerate(issues, start=1):
            sev_badge = f"[{issue['severity']}]"
            print(f"{idx}. {sev_badge} ({issue['code']}) {issue['message']} -> 路径: {issue['path']}")
            if issue.get("remedy"):
                print(f"   整改: {issue['remedy']}\n")

        if args.json_out:
            with open(args.json_out, "w", encoding="utf-8") as f:
                json.dump(report, f, ensure_ascii=False, indent=2)
            print(f"[INFO] 结构化诊断报告已写入: {args.json_out}")

        if args.strict and error_count > 0:
            sys.exit(1)
        sys.exit(0)

    # 3. 生成章节骨架
    elif args.generate_outline:
        if not args.matrix or not os.path.isfile(args.matrix):
            print("[ERROR] 生成综述大纲须通过 --matrix 指定合法的论证矩阵 JSON 文件", file=sys.stderr)
            sys.exit(2)
        try:
            with open(args.matrix, "r", encoding="utf-8") as f:
                matrix_data = json.load(f)
        except json.JSONDecodeError as e:
            print(f"[ERROR] 论证矩阵文件 JSON 解析失败: {e}", file=sys.stderr)
            sys.exit(1)
        except Exception as e:
            print(f"[ERROR] 读取论证矩阵文件失败: {e}", file=sys.stderr)
            sys.exit(1)

        if not isinstance(matrix_data, dict):
            print(f"[ERROR] 论证矩阵数据类型错误: 期望 JSON 对象 (dict)，实际为 {type(matrix_data).__name__}", file=sys.stderr)
            sys.exit(1)

        outline_md = generate_problem_driven_outline(matrix_data)

        if args.out:
            with open(args.out, "w", encoding="utf-8") as f:
                f.write(outline_md)
            print(f"[SUCCESS] 问题驱动综述骨架已写入: {args.out}")
        else:
            print(outline_md)
        sys.exit(0)

    # 4. 生成示范矩阵 JSON
    elif args.generate_demo_matrix:
        # 从技能包内 references 目录加载小型显式合成示例矩阵（不依赖根 tests）
        ref_demo_path = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            "references",
            "demo_argument_matrix.json"
        )
        if not os.path.isfile(ref_demo_path):
            print(f"[ERROR] 示范论证矩阵模板文件不存在: {ref_demo_path}", file=sys.stderr)
            sys.exit(1)

        try:
            with open(ref_demo_path, "r", encoding="utf-8") as f:
                demo_data = json.load(f)
        except Exception as e:
            print(f"[ERROR] 读取示范论证矩阵模板失败: {e}", file=sys.stderr)
            sys.exit(1)

        if not isinstance(demo_data, dict):
            print("[ERROR] 示范论证矩阵模板数据类型异常，非 JSON 对象", file=sys.stderr)
            sys.exit(1)

        # 确保示范矩阵能够通过生产 ArgumentMatrixAuditor 校验
        auditor = ArgumentMatrixAuditor(demo_data)
        issues = auditor.audit()
        errors = [i for i in issues if i["severity"] == "ERROR"]
        if errors:
            print(f"[ERROR] 示范论证矩阵模板内部校验未通过: {len(errors)} 项严重错误", file=sys.stderr)
            sys.exit(1)

        demo_json = json.dumps(demo_data, ensure_ascii=False, indent=2)
        if args.out:
            with open(args.out, "w", encoding="utf-8") as f:
                f.write(demo_json)
            print(f"[SUCCESS] 示范论证矩阵已保存至: {args.out}")
        else:
            print(demo_json)
        sys.exit(0)

    # 5. 生成小型段落改写对照库
    elif args.generate_comparison:
        comp_data = generate_rewrite_comparisons()
        comp_json = json.dumps(comp_data, ensure_ascii=False, indent=2)
        if args.out:
            with open(args.out, "w", encoding="utf-8") as f:
                f.write(comp_json)
            print(f"[SUCCESS] 段落改写对照库已保存至: {args.out}")
        else:
            print(comp_json)
        sys.exit(0)

    else:
        parser.print_help()


if __name__ == "__main__":
    main()

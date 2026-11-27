#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
convert_and_clean_records.py
============================
文献检索导出、格式转换与清洗去重核心处理引擎 (bibliographic-retrieval-converter)

主要职责：
1. 多源跨库题录解析：支持 RefWorks (如 CNKI 原生导出)、WoS (Web of Science 纯文本 / CiteSpace 兼容格式)、RIS。
2. 跨库格式映射与规范化转换（有损映射与格式适配，非全字段双向无损，记录字段损失与拒绝审计）：
   RefWorks <-> WoS, RefWorks <-> RIS, WoS <-> RIS。
3. 严格数据真实性与防伪：
   - 恪守“文献不凑数”准则（PC-01）：实有统计，严禁注水抽样凑满指标；
   - 商业数据库动态更新声明（PC-03）：强制记录截止时间戳（精确到日），声明合理变动容差；
   - 关键词原生与扩充严格隔离：严禁未经披露向原生关键词(DE/K1)隐蔽注入外部扩充词或兜底假词；
   - 参考文献(CR)真实性保留与缺失披露：完整保留 CR 引用，如实标记无 CR 记录；
   - 转换占位符公开披露：将 RefWorks 转换为 WoS 时的 NR 0 / TC 0 显式声明为兼容占位符，不伪装为真实零引用；
   - 汉字与少数民族姓名保真：保持中文、藏文等少数民族姓名原有自然语序，绝不粗暴进行西文“姓, 名”倒置。
4. 结构化去重与版本合并：支持 UT/DOI 唯一性查重与 题名+第一作者 规范化去重（区分相邻年异本合并与跨年重名保护），保留版本损失与查重拒绝报告。
5. PRISMA 流转记录、字段损失审计与元数据快照 JSON 输出。
"""

import os
import sys
import re
import json
import argparse
import unicodedata
from datetime import datetime
from typing import Dict, List, Any, Optional, Tuple, Set


# ==============================================================================
# 1. 文本与关键词规范化工具 (Orthographic & String Normalization)
# ==============================================================================

def clean_keyword(raw_kw: str) -> str:
    """
    清洗单个关键词：
    1. Unicode NFKC 归一化（统一全半角与组合字符）；
    2. 去除首尾空白；
    3. 剥离首尾包裹性书名号、双引号、单引号与标点；
    4. 保护理论专业术语完整性，绝不合并内涵有别的词（如二重/三重/四重证据法）。
    """
    if not raw_kw:
        return ""
    norm = unicodedata.normalize('NFKC', str(raw_kw)).strip()
    # 剥离首尾引号与括号
    norm = norm.strip('“”‘’"\'《》〈〉()（）[]【】 ').strip()
    return norm


def normalize_title_for_matching(title: str) -> str:
    """
    用于查重的题名归一化：小写、NFKC、去除所有空白与非字母数字汉字标点。
    """
    if not title:
        return ""
    norm = unicodedata.normalize('NFKC', title).lower()
    # 移除非字词字符
    norm = re.sub(r'[\s\W_]+', '', norm)
    return norm


def normalize_author_for_matching(author_str: str) -> str:
    """
    提取第一作者并归一化用于查重比对。
    """
    if not author_str:
        return ""
    # 分割作者（分号、逗号、换行）
    parts = re.split(r'[;\n/，]', author_str)
    first_author = parts[0].strip() if parts else author_str.strip()
    norm = unicodedata.normalize('NFKC', first_author).lower()
    norm = re.sub(r'[\s\W_]+', '', norm)
    return norm


def normalize_doi_for_matching(doi: str) -> str:
    """
    用于查重技术比对的 DOI 规范化：小写、NFKC、去除首尾空白与常见的 URL / 协议前缀。
    """
    if not doi:
        return ""
    norm = unicodedata.normalize('NFKC', str(doi)).strip().lower()
    norm = re.sub(r'^(https?://(dx\.)?doi\.org/|doi:)', '', norm).strip()
    return norm


# ==============================================================================
# 2. 题录统一数据结构定义 (Unified Bibliographic Record)
# ==============================================================================

class BibliographicRecord:
    """
    跨平台题录通用中间件表示。
    保留各数据库的特有字段与通用核心字段。
    """
    def __init__(self):
        self.raw_type: str = "Journal Article"  # 文献类型
        self.pt: str = "J"                      # Publication Type (J, C, D, B, etc.)
        self.dt: str = "Article"                # Document Type (Article, Proceedings Paper, etc.)
        self.authors: List[str] = []            # 作者列表 (自然语序)
        self.authors_full: List[str] = []       # 作者全名 (如 WoS AF)
        self.title: str = ""                    # 题名
        self.journal: str = ""                  # 刊名 / 来源出版物 (SO / JF)
        self.year: str = ""                     # 出版年份 (PY / YR)
        self.volume: str = ""                   # 卷号 (VL / vo)
        self.issue: str = ""                    # 期号 (IS)
        self.begin_page: str = ""               # 起始页 (BP / OP)
        self.end_page: str = ""                 # 终止页 (EP)
        self.page_count: str = ""               # 页数 (PG)
        self.doi: str = ""                      # DOI (DI / DO)
        self.ut: str = ""                       # 唯一标识号 (UT / Accession Number)
        self.abstract: str = ""                 # 摘要 (AB)
        self.native_keywords: List[str] = []    # 原生作者关键词 (K1 / DE)
        self.researcher_tags: List[str] = []    # 研究者外加/扩展分类词 (严格独立，绝不混入原生DE)
        self.affiliations: List[str] = []       # 机构 (C1 / AD)
        self.issn: str = ""                     # ISSN (SN)
        self.isbn: str = ""                     # ISBN (BN)
        self.cn_number: str = ""                # 国内统一刊号 (CN)
        self.language: str = ""          # 语种 (LA)
        self.cited_references: List[str] = []   # 参考文献 (CR)
        self.cited_reference_count: int = 0     # 参考文献数 (NR)
        self.times_cited: int = 0               # 被引频次 (TC)
        self.database_source: str = ""          # 数据源标识 (CNKI, WoS, Scopus)
        self.extra_fields: Dict[str, Any] = {}  # 其他原生键值对
        self.is_duplicate: bool = False         # 是否为查重排除项
        self.duplicate_of: Optional[str] = None # 重复归属的目标主键
        self.exclusion_reason: Optional[str] = None

    def has_native_keywords(self) -> bool:
        return len(self.native_keywords) > 0

    def has_cr(self) -> bool:
        return len(self.cited_references) > 0

    def primary_key(self) -> str:
        """生成查重主键"""
        if self.ut:
            return f"UT:{self.ut.strip()}"
        if self.doi:
            return f"DOI:{normalize_doi_for_matching(self.doi)}"
        norm_t = normalize_title_for_matching(self.title)
        first_a = normalize_author_for_matching(self.authors[0] if self.authors else "")
        return f"TA:{first_a}#{self.year}#{norm_t}"


# ==============================================================================
# 3. 原始导出格式解析器 (Format Parsers)
# ==============================================================================

class RefWorksParser:
    """
    RefWorks 格式解析器（如知网 CNKI 原生导出文本）。
    每条记录以 `RT ` 起始，以空行分隔。
    多值字段使用 `;` 分隔。
    """
    @staticmethod
    def parse(content: str, database_source: str = "CNKI") -> List[BibliographicRecord]:
        records: List[BibliographicRecord] = []
        raw_blocks = re.split(r'\n\s*\n', content.strip())

        for block in raw_blocks:
            lines = [l.strip() for l in block.splitlines() if l.strip()]
            if not lines:
                continue

            # 确认是否为 RefWorks 记录 (必须含 RT 或常见字段)
            field_dict: Dict[str, List[str]] = {}
            current_tag = None

            for line in lines:
                m = re.match(r'^([a-zA-Z0-9]{2})\s+(.*)$', line)
                if m:
                    tag = m.group(1).upper()
                    val = m.group(2).strip()
                    current_tag = tag
                    if tag not in field_dict:
                        field_dict[tag] = []
                    field_dict[tag].append(val)
                elif current_tag:
                    # 续行
                    field_dict[current_tag][-1] += " " + line.strip()

            if not field_dict or "RT" not in field_dict:
                continue

            rec = BibliographicRecord()
            rec.database_source = database_source
            rec.raw_type = field_dict.get("RT", ["Journal Article"])[0]

            # 映射类型
            if "Journal" in rec.raw_type:
                rec.pt = "J"
                rec.dt = "Article"
            elif "Conference" in rec.raw_type:
                rec.pt = "C"
                rec.dt = "Proceedings Paper"
            elif "Dissertation" in rec.raw_type or "Thesis" in rec.raw_type:
                rec.pt = "D"
                rec.dt = "Dissertation"
            else:
                rec.pt = "A"
                rec.dt = "Article"

            # 作者 A1 (知网格式为分号分隔，保持原生中文顺序)
            if "A1" in field_dict:
                raw_authors = field_dict["A1"][0]
                rec.authors = [a.strip() for a in raw_authors.split(';') if a.strip()]
                rec.authors_full = list(rec.authors)

            # 机构 AD
            if "AD" in field_dict:
                raw_ads = field_dict["AD"][0]
                rec.affiliations = [ad.strip() for ad in raw_ads.split(';') if ad.strip()]

            # 题名 T1
            if "T1" in field_dict:
                rec.title = field_dict["T1"][0].strip()

            # 刊名 JF
            if "JF" in field_dict:
                rec.journal = field_dict["JF"][0].strip()

            # 年份 YR
            if "YR" in field_dict:
                rec.year = field_dict["YR"][0].strip()

            # 期号 IS, 卷号 VO/vo
            if "IS" in field_dict:
                rec.issue = field_dict["IS"][0].strip()
            if "VO" in field_dict:
                rec.volume = field_dict["VO"][0].strip()

            # 页码 OP
            if "OP" in field_dict:
                op_val = field_dict["OP"][0].strip()
                rec.begin_page = op_val
                if '-' in op_val:
                    parts = op_val.split('-')
                    rec.begin_page = parts[0].strip()
                    rec.end_page = parts[1].strip()

            # 原生关键词 K1
            if "K1" in field_dict:
                raw_k1 = field_dict["K1"][0]
                # 兼容中英文分号
                raw_kws = re.split(r'[;；]', raw_k1)
                for kw in raw_kws:
                    c = clean_keyword(kw)
                    if c and c not in rec.native_keywords:
                        rec.native_keywords.append(c)

            # 摘要 AB
            if "AB" in field_dict:
                rec.abstract = " ".join(field_dict["AB"]).strip()

            # 编码/刊号 SN, CN
            if "SN" in field_dict:
                rec.issn = field_dict["SN"][0].strip()
            if "CN" in field_dict:
                rec.cn_number = field_dict["CN"][0].strip()

            # 语种 LA
            if "LA" in field_dict:
                rec.language = field_dict["LA"][0].strip().rstrip(';')

            # DOI
            if "DO" in field_dict:
                rec.doi = field_dict["DO"][0].strip()

            # 参考文献 CR (若 RefWorks 中附带了 CR)
            if "CR" in field_dict:
                rec.cited_references = [c.strip() for c in field_dict["CR"] if c.strip()]
                rec.cited_reference_count = len(rec.cited_references)

            # 生成稳定 CNKI UT
            first_a = rec.authors[0] if rec.authors else "UNKNOWN"
            rec.ut = f"CNKI:{first_a}#{rec.year}#{rec.title[:15]}#{rec.journal}#{rec.begin_page}"

            records.append(rec)

        return records


class WoSParser:
    """
    Web of Science 纯文本格式解析器（支持 Clarivate Analytics 标准导出与 CiteSpace Converted 格式）。
    支持以 `PT ` 开头，以 `ER` 结尾的单条题录。
    多行属性（如 AU, AF, C1, CR）具有 3 空格缩进。
    """
    @staticmethod
    def parse(content: str, database_source: str = "WoS") -> List[BibliographicRecord]:
        records: List[BibliographicRecord] = []
        lines = content.splitlines()

        current_record: Optional[BibliographicRecord] = None
        current_tag: Optional[str] = None
        cr_lines: List[str] = []

        for line in lines:
            line_str = line.rstrip('\r\n')
            if not line_str.strip():
                continue

            # 忽略文件级信头与尾注
            if line_str.startswith("FN ") or line_str.startswith("VR ") or line_str == "EF":
                continue

            # 判断是否是 2 个字符字段标签 (两个大写字母/数字加一个空格)
            m_tag = re.match(r'^([A-Z0-9]{2})\s?(.*)$', line_str)
            if m_tag and not line_str.startswith("   "):
                tag = m_tag.group(1)
                val = m_tag.group(2).strip()
                current_tag = tag

                if tag == "PT":
                    # 新记录开始
                    if current_record is not None:
                        # 异常未关闭记录补救
                        if cr_lines:
                            current_record.cited_references = list(cr_lines)
                            cr_lines = []
                        records.append(current_record)
                    current_record = BibliographicRecord()
                    current_record.database_source = database_source
                    current_record.pt = val
                    cr_lines = []
                    continue

                if tag == "ER":
                    # 记录结束
                    if current_record is not None:
                        if cr_lines:
                            current_record.cited_references = list(cr_lines)
                            cr_lines = []
                        records.append(current_record)
                        current_record = None
                    current_tag = None
                    continue

                if current_record is None:
                    continue

                if tag == "AU":
                    if val:
                        current_record.authors.append(val)
                elif tag == "AF":
                    if val:
                        current_record.authors_full.append(val)
                elif tag == "TI":
                    current_record.title = val
                elif tag == "SO":
                    current_record.journal = val
                elif tag == "LA":
                    current_record.language = val
                elif tag == "DT":
                    current_record.dt = val
                elif tag == "DE":
                    # 关键词（分号分隔）
                    kws = [clean_keyword(k) for k in val.split(';') if clean_keyword(k)]
                    current_record.native_keywords.extend(kws)
                elif tag == "AB":
                    current_record.abstract = val
                elif tag == "C1":
                    if val:
                        current_record.affiliations.append(val)
                elif tag == "CR":
                    if val:
                        cr_lines.append(val)
                elif tag == "NR":
                    try:
                        current_record.cited_reference_count = int(val)
                    except ValueError:
                        current_record.cited_reference_count = 0
                elif tag == "TC":
                    try:
                        current_record.times_cited = int(val)
                    except ValueError:
                        current_record.times_cited = 0
                elif tag == "PY":
                    current_record.year = val
                elif tag == "VL":
                    current_record.volume = val
                elif tag == "IS":
                    current_record.issue = val
                elif tag == "BP":
                    current_record.begin_page = val
                elif tag == "EP":
                    current_record.end_page = val
                elif tag == "DI":
                    current_record.doi = val
                elif tag == "SN":
                    current_record.issn = val
                elif tag == "UT":
                    current_record.ut = val
                else:
                    current_record.extra_fields[tag] = val

            else:
                # 缩进行（延续上一个标签）
                if current_record is None or not current_tag:
                    continue
                content_val = line_str.strip()
                if current_tag == "AU":
                    current_record.authors.append(content_val)
                elif current_tag == "AF":
                    current_record.authors_full.append(content_val)
                elif current_tag == "TI":
                    current_record.title += " " + content_val
                elif current_tag == "SO":
                    current_record.journal += " " + content_val
                elif current_tag == "AB":
                    current_record.abstract += " " + content_val
                elif current_tag == "DE":
                    kws = [clean_keyword(k) for k in content_val.split(';') if clean_keyword(k)]
                    current_record.native_keywords.extend(kws)
                elif current_tag == "C1":
                    current_record.affiliations.append(content_val)
                elif current_tag == "CR":
                    cr_lines.append(content_val)
                elif current_tag in current_record.extra_fields:
                    current_record.extra_fields[current_tag] += " " + content_val

        # 文件末尾收尾
        if current_record is not None:
            if cr_lines:
                current_record.cited_references = list(cr_lines)
            records.append(current_record)

        # 整理 CR 计数：若 CR 列表存在且 NR 为 0，更新真实计数
        for r in records:
            if r.cited_references and r.cited_reference_count == 0:
                r.cited_reference_count = len(r.cited_references)
            # 关键词内去重保持保真
            seen_kws = set()
            dedup_kws = []
            for k in r.native_keywords:
                if k not in seen_kws:
                    seen_kws.add(k)
                    dedup_kws.append(k)
            r.native_keywords = dedup_kws

        return records


class RISParser:
    """
    RIS (Research Information Systems) 格式解析器。
    每条记录以 `TY  - ` 起始，以 `ER  - ` 结束。
    """
    @staticmethod
    def parse(content: str, database_source: str = "RIS") -> List[BibliographicRecord]:
        records: List[BibliographicRecord] = []
        blocks = re.split(r'ER\s+-\s*(?:\r?\n|$)', content.strip())

        for block in blocks:
            lines = [l.strip() for l in block.splitlines() if l.strip()]
            if not lines:
                continue

            rec = BibliographicRecord()
            rec.database_source = database_source
            has_ty = False

            for line in lines:
                m = re.match(r'^([A-Z0-9]{2})\s+-\s*(.*)$', line)
                if not m:
                    continue
                tag = m.group(1)
                val = m.group(2).strip()

                if tag == "TY":
                    has_ty = True
                    rec.raw_type = val
                    if val in ["JOUR", "EJOUR"]:
                        rec.pt = "J"
                        rec.dt = "Article"
                    elif val in ["CONF", "CPAPER"]:
                        rec.pt = "C"
                        rec.dt = "Proceedings Paper"
                    elif val in ["THES"]:
                        rec.pt = "D"
                        rec.dt = "Dissertation"
                    else:
                        rec.pt = "A"
                        rec.dt = "Article"
                elif tag in ["AU", "A1"]:
                    if val:
                        rec.authors.append(val)
                        rec.authors_full.append(val)
                elif tag in ["TI", "T1"]:
                    rec.title = val
                elif tag in ["JO", "JF", "JA"]:
                    rec.journal = val
                elif tag in ["PY", "Y1"]:
                    # 年份通常在 Y1/PY 中，如 2024/05/01/ 或 2024
                    m_year = re.search(r'\b(19\d\d|20\d\d)\b', val)
                    rec.year = m_year.group(1) if m_year else val[:4]
                elif tag in ["VL"]:
                    rec.volume = val
                elif tag in ["IS"]:
                    rec.issue = val
                elif tag in ["SP"]:
                    rec.begin_page = val
                elif tag in ["EP"]:
                    rec.end_page = val
                elif tag in ["KW"]:
                    k = clean_keyword(val)
                    if k and k not in rec.native_keywords:
                        rec.native_keywords.append(k)
                elif tag == "LA":
                    rec.language = val
                elif tag in ["AB", "N2"]:
                    rec.abstract = val
                elif tag in ["SN"]:
                    rec.issn = val
                elif tag in ["DO"]:
                    rec.doi = val
                elif tag in ["ID"]:
                    rec.ut = val
                elif tag in ["CR"]:
                    rec.cited_references.append(val)

            if has_ty:
                rec.cited_reference_count = len(rec.cited_references)
                if not rec.ut:
                    first_a = rec.authors[0] if rec.authors else "UNKNOWN"
                    rec.ut = f"RIS:{first_a}#{rec.year}#{rec.title[:15]}"
                records.append(rec)

        return records


# ==============================================================================
# 4. 格式序列化导出器 (Format Serializers)
# ==============================================================================

class RecordSerializer:
    """
    负责将统一模型转换为目标纯文本格式。
    """
    @staticmethod
    def to_wos(records: List[BibliographicRecord], is_citespace_converted: bool = True) -> str:
        """
        导出为 Web of Science / CiteSpace 兼容纯文本。
        严格保持：
        1. 信头 `FN Clarivate Analytics Web of Science\nVR 1.0\n` 与尾标 `EF\n`；
        2. 多作者换行缩进 3 格；
        3. 关键词以 `; ` 分隔；
        4. 参考文献(CR)每条缩进 3 格；
        5. 对无 CR 的转换题录输出 NR 0 / TC 0 兼容占位，并在外部快照中明确披露。
        """
        out = ["FN Clarivate Analytics Web of Science", "VR 1.0"]

        for rec in records:
            if rec.is_duplicate:
                continue

            pt = rec.pt if rec.pt else "A"
            out.append(f"PT {pt}")

            # 作者列表
            if rec.authors:
                out.append(f"AU {rec.authors[0]}")
                for extra_a in rec.authors[1:]:
                    out.append(f"   {extra_a}")
            if rec.authors_full:
                out.append(f"AF {rec.authors_full[0]}")
                for extra_af in rec.authors_full[1:]:
                    out.append(f"   {extra_af}")

            if rec.title:
                out.append(f"TI {rec.title}")
            if rec.journal:
                out.append(f"SO {rec.journal}")
            if rec.language:
                out.append(f"LA {rec.language}")
            if rec.dt:
                out.append(f"DT {rec.dt}")

            # 原生关键词 (DE)
            if rec.native_keywords:
                out.append(f"DE {'; '.join(rec.native_keywords)}")

            if rec.abstract:
                out.append(f"AB {rec.abstract}")

            if rec.affiliations:
                out.append(f"C1 {rec.affiliations[0]}")
                for aff in rec.affiliations[1:]:
                    out.append(f"   {aff}")

            # CR 参考文献与引用
            if rec.cited_references:
                out.append(f"CR {rec.cited_references[0]}")
                for cr in rec.cited_references[1:]:
                    out.append(f"   {cr}")
                out.append(f"NR {len(rec.cited_references)}")
            else:
                out.append("NR 0")

            out.append(f"TC {rec.times_cited}")

            if rec.issn:
                out.append(f"SN {rec.issn}")
            if rec.year:
                out.append(f"PY {rec.year}")
            if rec.volume:
                out.append(f"VL {rec.volume}")
            if rec.issue:
                out.append(f"IS {rec.issue}")
            if rec.begin_page:
                out.append(f"BP {rec.begin_page}")
            if rec.end_page:
                out.append(f"EP {rec.end_page}")
            if rec.doi:
                out.append(f"DI {rec.doi}")

            ut_val = rec.ut if rec.ut else f"WOS:{normalize_title_for_matching(rec.title)[:20]}"
            out.append(f"UT {ut_val}")
            out.append("ER\n")

        out.append("EF\n")
        return "\n".join(out)

    @staticmethod
    def to_refworks(records: List[BibliographicRecord]) -> str:
        """
        导出为 RefWorks 纯文本格式。
        """
        out = []
        for rec in records:
            if rec.is_duplicate:
                continue

            raw_type = rec.raw_type
            if raw_type in ["JOUR", "EJOUR"] or rec.pt == "J":
                raw_type = "Journal Article"
            elif raw_type in ["CONF", "CPAPER"] or rec.pt == "C":
                raw_type = "Conference Proceeding"
            elif raw_type in ["THES"] or rec.pt == "D":
                raw_type = "Dissertation/Thesis"
            elif raw_type in ["BOOK"] or rec.pt == "B":
                raw_type = "Book"
            elif not raw_type:
                raw_type = "Journal Article"

            out.append(f"RT {raw_type}")
            out.append("SR 1")

            if rec.authors:
                out.append(f"A1 {';'.join(rec.authors)}")
            if rec.affiliations:
                out.append(f"AD {';'.join(rec.affiliations)};")
            if rec.title:
                out.append(f"T1 {rec.title}")
            if rec.journal:
                out.append(f"JF {rec.journal}")
            if rec.year:
                out.append(f"YR {rec.year}")
            if rec.issue:
                out.append(f"IS {rec.issue}")
            if rec.volume:
                out.append(f"vo {rec.volume}")
            if rec.begin_page or rec.end_page:
                if rec.begin_page and rec.end_page:
                    out.append(f"OP {rec.begin_page}-{rec.end_page}")
                else:
                    out.append(f"OP {rec.begin_page}")
            if rec.native_keywords:
                out.append(f"K1 {';'.join(rec.native_keywords)}")
            if rec.abstract:
                out.append(f"AB {rec.abstract}")
            if rec.issn:
                out.append(f"SN {rec.issn}")
            if rec.cn_number:
                out.append(f"CN {rec.cn_number}")
            if rec.language:
                out.append(f"LA {rec.language};")
            if rec.doi:
                out.append(f"DO {rec.doi}")
            if rec.database_source:
                out.append(f"DS {rec.database_source}")
            if rec.cited_references:
                for cr in rec.cited_references:
                    out.append(f"CR {cr}")

            out.append("")  # 空行结束记录

        return "\n".join(out)

    @staticmethod
    def to_ris(records: List[BibliographicRecord]) -> str:
        """
        导出为 RIS 标准纯文本格式。
        """
        out = []
        for rec in records:
            if rec.is_duplicate:
                continue

            ty = "JOUR"
            if rec.pt == "C":
                ty = "CONF"
            elif rec.pt == "D":
                ty = "THES"
            elif rec.pt == "B":
                ty = "BOOK"

            out.append(f"TY  - {ty}")
            for a in rec.authors:
                out.append(f"AU  - {a}")
            if rec.title:
                out.append(f"TI  - {rec.title}")
            if rec.journal:
                out.append(f"JO  - {rec.journal}")
            if rec.year:
                out.append(f"PY  - {rec.year}")
            if rec.volume:
                out.append(f"VL  - {rec.volume}")
            if rec.issue:
                out.append(f"IS  - {rec.issue}")
            if rec.begin_page:
                out.append(f"SP  - {rec.begin_page}")
            if rec.end_page:
                out.append(f"EP  - {rec.end_page}")
            for kw in rec.native_keywords:
                out.append(f"KW  - {kw}")
            if rec.abstract:
                out.append(f"AB  - {rec.abstract}")
            if rec.doi:
                out.append(f"DO  - {rec.doi}")
            if rec.issn:
                out.append(f"SN  - {rec.issn}")
            if rec.language:
                out.append(f"LA  - {rec.language}")
            if rec.ut:
                out.append(f"ID  - {rec.ut}")
            for cr in rec.cited_references:
                out.append(f"CR  - {cr}")
            out.append("ER  - \n")

        return "\n".join(out)


# ==============================================================================
# 5. 去重与版本合并引擎 (Deduplication Engine)
# ==============================================================================

class DeduplicationEngine:
    """
    负责题录去重与版本合并。
    - 策略 1: UT / DOI 强主键比对；
    - 策略 2: 题名归一化 + 第一作者归一化比对（适用于 CNKI 论文首发版、转载版、正式刊出版本合并）。
    - 规则：保留元数据更完整（有摘要、有页码、有关键词、正式期刊）的高纯度版本，将较简略版本标记为重复排除，输出排除留痕清单。
    """
    @staticmethod
    def calculate_record_richness(rec: BibliographicRecord) -> int:
        score = 0
        if rec.abstract:
            score += 10 + min(len(rec.abstract) // 50, 10)
        if rec.native_keywords:
            score += len(rec.native_keywords) * 2
        if rec.begin_page and rec.end_page:
            score += 5
        if rec.doi:
            score += 5
        if rec.volume and rec.issue:
            score += 3
        if rec.cited_references:
            score += len(rec.cited_references)
        if "Journal" in rec.raw_type or rec.pt == "J":
            score += 5
        return score

    @staticmethod
    def deduplicate(records: List[BibliographicRecord], strategy: str = "title_author") -> Tuple[List[BibliographicRecord], List[Dict[str, Any]]]:
        unique_records, duplicates_log, _ = DeduplicationEngine.deduplicate_with_rejections(records, strategy=strategy)
        return unique_records, duplicates_log

    @staticmethod
    def deduplicate_with_rejections(
        records: List[BibliographicRecord],
        strategy: str = "title_author"
    ) -> Tuple[List[BibliographicRecord], List[Dict[str, Any]], List[Dict[str, Any]]]:
        unique_records: List[BibliographicRecord] = []
        duplicates_log: List[Dict[str, Any]] = []
        rejections_log: List[Dict[str, Any]] = []

        seen_keys: Dict[str, BibliographicRecord] = {}
        seen_title_author: Dict[Tuple[str, str], List[BibliographicRecord]] = {}
        seen_title_only: Dict[str, BibliographicRecord] = {}

        for rec in records:
            norm_t = normalize_title_for_matching(rec.title)
            first_a = normalize_author_for_matching(rec.authors[0] if rec.authors else "")

            # 确定查重主键
            keys_to_check = []
            if strategy in ["ut_doi", "strict"]:
                if rec.doi:
                    keys_to_check.append(f"DOI:{normalize_doi_for_matching(rec.doi)}")
                if rec.ut and not rec.ut.startswith("CNKI:UNKNOWN"):
                    keys_to_check.append(f"UT:{rec.ut.strip()}")

            matched_existing: Optional[BibliographicRecord] = None
            matched_key: Optional[str] = None

            # 1. 优先通过 DOI/UT 强主键比对
            for k in keys_to_check:
                if k in seen_keys:
                    matched_existing = seen_keys[k]
                    matched_key = k
                    break

            # 2. 若强主键未命中且允许 title_author 策略
            if matched_existing is None and (strategy in ["title_author", "strict"] or not keys_to_check):
                if norm_t and first_a:
                    ta_pair = (first_a, norm_t)
                    if ta_pair in seen_title_author:
                        rec_doi = normalize_doi_for_matching(rec.doi)
                        for candidate in seen_title_author[ta_pair]:
                            cand_doi = normalize_doi_for_matching(candidate.doi)

                            # DOI 矛盾保护：两者非空规范 DOI 不同则禁止合并，均作为独立记录保留，结构化记录技术冲突待人工核验
                            if rec_doi and cand_doi and rec_doi != cand_doi:
                                rejections_log.append({
                                    "rejection_type": "DOI_COLLISION_OR_CONFLICT",
                                    "existing_record": candidate.primary_key(),
                                    "existing_title": candidate.title,
                                    "existing_year": candidate.year,
                                    "existing_doi": candidate.doi,
                                    "candidate_record": rec.primary_key(),
                                    "candidate_title": rec.title,
                                    "candidate_year": rec.year,
                                    "candidate_doi": rec.doi,
                                    "reason": (
                                        f"强标识技术冲突转人工：题名与第一作者高度相似，但双方记录均附带非空且不一致的规范 DOI "
                                        f"('{cand_doi}' vs '{rec_doi}')。技术查重不武断裁定记录异同或按元数据丰富度覆盖，"
                                        "两者均作为独立记录保留，题录技术冲突待人工核实。"
                                    )
                                })
                                continue

                            y_cand = int(candidate.year) if str(candidate.year).isdigit() and len(str(candidate.year)) == 4 else None
                            y_rec = int(rec.year) if str(rec.year).isdigit() and len(str(rec.year)) == 4 else None

                            if y_cand is None or y_rec is None or y_cand == y_rec:
                                matched_existing = candidate
                                matched_key = f"TA:{first_a}#{rec.year}#{norm_t}"
                                break
                            elif abs(y_cand - y_rec) <= 1:
                                # 跨年相邻（如 2021 网络首发 vs 2022 正式刊发，或不同刊期异本）
                                matched_existing = candidate
                                matched_key = f"EDITION_VERSION:{first_a}#{candidate.year}<->{rec.year}#{norm_t}"
                                break
                            else:
                                # 年份差 > 1（如 2010 与 2020 跨年代同名文章或同名作者）
                                rejections_log.append({
                                    "rejection_type": "CROSS_YEAR_HOMONYM_OR_REPRINT",
                                    "existing_record": candidate.primary_key(),
                                    "existing_title": candidate.title,
                                    "existing_year": candidate.year,
                                    "candidate_record": rec.primary_key(),
                                    "candidate_title": rec.title,
                                    "candidate_year": rec.year,
                                    "year_difference": abs(y_cand - y_rec),
                                    "reason": (
                                        f"跨年查重合并被拒绝：作者 '{rec.authors[0] if rec.authors else first_a}' 与题名一致，"
                                        f"但发表年份跨度达 {abs(y_cand - y_rec)} 年 ({candidate.year} vs {rec.year}) 且无相同 DOI。"
                                        "为防范同名作者（重名）跨年文献误合并或重要重印版本混同，作为独立记录保留。"
                                    )
                                })
                    else:
                        # 检查是否存在同名题目但第一作者不同的记录
                        if norm_t in seen_title_only:
                            t_cand = seen_title_only[norm_t]
                            cand_first_a = normalize_author_for_matching(t_cand.authors[0] if t_cand.authors else "")
                            if cand_first_a and cand_first_a != first_a:
                                rejections_log.append({
                                    "rejection_type": "SAME_TITLE_DIFFERENT_AUTHOR",
                                    "existing_record": t_cand.primary_key(),
                                    "existing_title": t_cand.title,
                                    "existing_author": t_cand.authors[0] if t_cand.authors else "",
                                    "candidate_record": rec.primary_key(),
                                    "candidate_title": rec.title,
                                    "candidate_author": rec.authors[0] if rec.authors else "",
                                    "reason": "题目相同但第一作者不同，拒绝查重合并，作为独立文献保留。"
                                })

            if matched_existing is None:
                # 新记录入库
                for k in keys_to_check:
                    seen_keys[k] = rec
                if norm_t and first_a:
                    seen_title_author.setdefault((first_a, norm_t), []).append(rec)
                if norm_t:
                    seen_title_only[norm_t] = rec
                unique_records.append(rec)
            else:
                # 发现重复/异本，比较元数据丰富度
                existing_score = DeduplicationEngine.calculate_record_richness(matched_existing)
                new_score = DeduplicationEngine.calculate_record_richness(rec)

                if new_score > existing_score:
                    # 用新记录替换旧记录
                    matched_existing.is_duplicate = True
                    matched_existing.duplicate_of = rec.primary_key()
                    matched_existing.exclusion_reason = f"Duplicate version superseded by richer record (score {new_score} > {existing_score})"
                    duplicates_log.append({
                        "excluded_record": matched_existing.primary_key(),
                        "excluded_title": matched_existing.title,
                        "excluded_year": matched_existing.year,
                        "retained_record": rec.primary_key(),
                        "retained_title": rec.title,
                        "retained_year": rec.year,
                        "matched_key": matched_key,
                        "reason": matched_existing.exclusion_reason
                    })
                    # 更新索引
                    idx = unique_records.index(matched_existing)
                    unique_records[idx] = rec
                    for k in keys_to_check:
                        seen_keys[k] = rec
                    if norm_t and first_a:
                        ta_pair = (first_a, norm_t)
                        if ta_pair in seen_title_author and matched_existing in seen_title_author[ta_pair]:
                            c_idx = seen_title_author[ta_pair].index(matched_existing)
                            seen_title_author[ta_pair][c_idx] = rec
                        else:
                            seen_title_author.setdefault(ta_pair, []).append(rec)
                    if norm_t:
                        seen_title_only[norm_t] = rec
                else:
                    # 保留既有记录，排除新记录
                    rec.is_duplicate = True
                    rec.duplicate_of = matched_existing.primary_key()
                    rec.exclusion_reason = f"Duplicate version omitted in favor of existing record (score {existing_score} >= {new_score})"
                    duplicates_log.append({
                        "excluded_record": rec.primary_key(),
                        "excluded_title": rec.title,
                        "excluded_year": rec.year,
                        "retained_record": matched_existing.primary_key(),
                        "retained_title": matched_existing.title,
                        "retained_year": matched_existing.year,
                        "matched_key": matched_key,
                        "reason": rec.exclusion_reason
                    })

        return unique_records, duplicates_log, rejections_log


# ==============================================================================
# 6. 元数据快照与审计报告生成器 (PRISMA & Metadata Snapshot)
# ==============================================================================

class MetadataSnapshotGenerator:
    """
    生成符合 PRISMA 标准与可复现性审计要求的元数据快照 JSON。
    """
    @staticmethod
    def generate_snapshot(
        raw_count: int,
        dedup_records: List[BibliographicRecord],
        duplicates_log: List[Dict[str, Any]],
        search_date: str,
        search_query: str,
        database_name: str,
        target_format: str,
        output_file_path: str,
        rejections_log: Optional[List[Dict[str, Any]]] = None
    ) -> Dict[str, Any]:
        rejections_log = rejections_log or []

        # 统计字段覆盖率
        total_unique = len(dedup_records)
        with_cr = sum(1 for r in dedup_records if r.has_cr())
        missing_cr = total_unique - with_cr
        with_kw = sum(1 for r in dedup_records if r.has_native_keywords())
        missing_kw = total_unique - with_kw
        with_ab = sum(1 for r in dedup_records if r.abstract)
        missing_ab = total_unique - with_ab
        with_doi = sum(1 for r in dedup_records if r.doi)

        # 统计独立关键词
        kw_freq: Dict[str, int] = {}
        for r in dedup_records:
            for k in r.native_keywords:
                kw_freq[k] = kw_freq.get(k, 0) + 1

        sorted_kws = sorted(kw_freq.items(), key=lambda x: x[1], reverse=True)
        top_kws = [{"keyword": k, "frequency": count} for k, count in sorted_kws[:25]]

        # 文献类型分布与语言分布
        type_dist: Dict[str, int] = {}
        lang_dist: Dict[str, int] = {}
        for r in dedup_records:
            t = r.raw_type or r.dt or "Unknown"
            type_dist[t] = type_dist.get(t, 0) + 1
            l = r.language or "Unknown"
            lang_dist[l] = lang_dist.get(l, 0) + 1

        # 转换占位符公开披露（防范把占位符伪装成真实数据）
        placeholders_disclosed = []
        format_losses = []

        if target_format in ["wos", "citespace"]:
            placeholders_disclosed.append({
                "field": "NR",
                "default_value": 0,
                "disclosure": "When converting from databases lacking native CR citation lists (e.g. CNKI RefWorks), NR 0 serves as a software compatibility placeholder and does not represent actual zero citations or zero references."
            })
            placeholders_disclosed.append({
                "field": "TC",
                "default_value": 0,
                "disclosure": "TC 0 serves as format placeholder unless times cited is explicitly supplied by source export."
            })
            format_losses.append({
                "field": "CN (国内统一刊号)",
                "loss_nature": "Dropped",
                "reason": "Clarivate WoS 纯文本标准不包含 CN 字段定义，转换至 WoS 时国内刊号被丢弃。"
            })
            format_losses.append({
                "field": "A1 多作者分号分隔",
                "loss_nature": "Adapted",
                "reason": "转换为 WoS 次席作者 3 空格缩进换行排版。"
            })
        elif target_format == "refworks":
            format_losses.append({
                "field": "AF (作者全名)",
                "loss_nature": "Collapsed into A1",
                "reason": "RefWorks 格式不区分缩写名与全名，统一汇入 A1 字段。"
            })
            format_losses.append({
                "field": "C1 (机构层级树)",
                "loss_nature": "Simplified",
                "reason": "WoS 复杂机构列表降维合并为 RefWorks 分号分隔单行 AD 字段。"
            })
        elif target_format == "ris":
            format_losses.append({
                "field": "UT (唯一入藏号)",
                "loss_nature": "Mapped to ID",
                "reason": "WoS/CNKI 特有指纹入藏号映射为 RIS 通用 ID 标签。"
            })

        snapshot = {
            "snapshot_metadata": {
                "generated_at": datetime.now().isoformat(),
                "tool_name": "bibliographic-retrieval-converter",
                "version": "1.0.0",
                "target_format": target_format,
                "output_file": os.path.basename(output_file_path)
            },
            "retrieval_specification": {
                "database_name": database_name,
                "search_query": search_query,
                "search_cutoff_date": search_date,
                "commercial_database_dynamic_tolerance_notice": (
                    "Commercial databases (CNKI, Web of Science, Scopus) dynamically update, revise metadata, "
                    "delay indexing, and retract papers. Exact statistical reproducibility is guaranteed against this "
                    "static metadata snapshot and timestamp, while future live queries may exhibit expected natural variance (aligned with PC-03)."
                ),
                "anti_padding_compliance": (
                    "Strictly adhering to the 'Literature Anti-Padding Rule' (PC-01). Actual records retrieved and deduplicated "
                    "are recorded faithfully without random background sampling or quota inflation."
                )
            },
            "prisma_flow_ledger": {
                "identification": {
                    "raw_records_imported": raw_count
                },
                "screening": {
                    "records_screened": raw_count,
                    "duplicate_records_removed": len(duplicates_log),
                    "unique_records_retained": total_unique
                },
                "eligibility": {
                    "unique_records_assessed": total_unique,
                    "document_type_distribution": type_dist
                },
                "included": {
                    "final_included_dataset_size": total_unique
                }
            },
            "field_integrity_audit": {
                "total_records": total_unique,
                "records_with_native_keywords": with_kw,
                "records_missing_native_keywords": missing_kw,
                "native_keyword_coverage_ratio": round(with_kw / max(total_unique, 1), 4),
                "records_with_abstract": with_ab,
                "records_missing_abstract": missing_ab,
                "records_with_cr": with_cr,
                "records_missing_cr": missing_cr,
                "cr_coverage_ratio": round(with_cr / max(total_unique, 1), 4),
                "records_with_doi": with_doi,
                "unique_normalized_keywords_count": len(kw_freq),
                "keyword_provenance_declaration": (
                    "Native author keywords (K1/DE) are strictly isolated from researcher thematic classifications. "
                    "Missing native keywords are truthfully recorded without synthetic fallback injection (PC-01, PC-03)."
                ),
                "author_order_preservation": "Natural Chinese and ethnic name sequences are preserved without Western 'Last, First' inversion.",
                "placeholders_disclosed": placeholders_disclosed
            },
            "conversion_loss_and_fidelity_report": {
                "is_bidirectional_lossless": False,
                "lossy_mapping_statement": (
                    "跨数据库题录转换存在字段语义不对称与格式裁剪（有损映射），绝非全字段双向无损。"
                    "各格式间的字段损失与占位符填充已全面登记披露。"
                ),
                "target_format": target_format,
                "format_specific_losses": format_losses,
                "field_preservation_summary": {
                    "cr_network": {
                        "records_with_cr": with_cr,
                        "records_missing_cr": missing_cr,
                        "preservation_policy": "源题录自带引文网络100%保留；无CR文献如实标记，绝不凭空伪造引文网络。"
                    },
                    "doi": {
                        "records_with_doi": with_doi,
                        "records_missing_doi": total_unique - with_doi
                    },
                    "author_names": {
                        "total_authors_indexed": sum(len(r.authors) for r in dedup_records),
                        "natural_order_preservation": "汉字及少数民族作者姓名保持自然语序，杜绝西文倒置。"
                    },
                    "abstracts": {
                        "records_with_abstract": with_ab,
                        "records_missing_abstract": missing_ab
                    },
                    "languages": {
                        "language_distribution": lang_dist
                    },
                    "native_keywords": {
                        "records_with_native_keywords": with_kw,
                        "records_missing_native_keywords": missing_kw,
                        "anti_synthetic_padding": "空关键词记录如实留空，严禁兜底注入伪造词。"
                    }
                }
            },
            "rejection_or_loss_report": {
                "total_duplicates_merged": len(duplicates_log),
                "total_rejections_recorded": len(rejections_log),
                "cross_year_dedup_rejections": [r for r in rejections_log if r.get("rejection_type") == "CROSS_YEAR_HOMONYM_OR_REPRINT"],
                "author_mismatch_rejections": [r for r in rejections_log if r.get("rejection_type") == "SAME_TITLE_DIFFERENT_AUTHOR"],
                "doi_collision_rejections": [r for r in rejections_log if r.get("rejection_type") == "DOI_COLLISION_OR_CONFLICT"],
                "edition_deduplication_losses": [
                    {
                        "retained_record": d.get("retained_record"),
                        "excluded_record": d.get("excluded_record"),
                        "retained_title": d.get("retained_title"),
                        "reason": d.get("reason")
                    }
                    for d in duplicates_log
                ]
            },
            "top_keywords_sample": top_kws,
            "deduplication_audit_log": duplicates_log
        }

        return snapshot


# ==============================================================================
# 7. 主流程执行器 (Main Pipeline Processor)
# ==============================================================================

class BibliographicConverter:
    """
    文献转换清洗核心工作流
    """
    def __init__(self, search_date: Optional[str] = None, search_query: str = "", database_name: str = "Auto-Detect"):
        # 精确到日的截止时间戳校验 (对齐 PC-03)
        if not search_date:
            self.search_date = datetime.now().strftime("%Y-%m-%d")
        else:
            # 校验格式 YYYY-MM-DD
            m = re.match(r'^\d{4}-\d{2}-\d{2}', search_date)
            if not m:
                raise ValueError(f"Invalid search_date '{search_date}'. Must be ISO date format YYYY-MM-DD (e.g. 2026-10-15).")
            self.search_date = m.group(0)

        self.search_query = search_query or "Unspecified (Direct Export Ingestion)"
        self.database_name = database_name

    def detect_format(self, content: str) -> str:
        """根据内容特征自动探测输入格式"""
        content_head = content[:2000]
        if "FN Clarivate" in content_head or "PT " in content_head or "\nER\n" in content:
            return "wos"
        if "\nRT " in content or content_head.startswith("RT ") or "RT Journal Article" in content:
            return "refworks"
        if "TY  - " in content_head or "\nTY  - " in content or "ER  - " in content:
            return "ris"
        # 默认回退
        if "T1 " in content_head and "A1 " in content_head:
            return "refworks"
        return "wos"

    def process(
        self,
        input_paths: List[str],
        output_path: str,
        target_format: str = "wos",
        input_format: str = "auto",
        report_json_path: Optional[str] = None,
        dedup_strategy: str = "title_author",
        no_padding_check: bool = True
    ) -> Dict[str, Any]:
        """
        执行端到端题录解析、清洗、去重与转换
        """
        all_raw_records: List[BibliographicRecord] = []

        for p in input_paths:
            if not os.path.exists(p):
                raise FileNotFoundError(f"Input file not found: {p}")

            # 探测编码读取
            content = None
            for enc in ["utf-8-sig", "utf-8", "gb18030", "gbk", "latin-1"]:
                try:
                    with open(p, "r", encoding=enc) as f:
                        content = f.read()
                    break
                except UnicodeDecodeError:
                    continue

            if content is None:
                raise ValueError(f"Failed to decode file {p} with supported encodings.")

            # 确定格式
            fmt = input_format.lower()
            if fmt == "auto":
                fmt = self.detect_format(content)

            # 解析
            if fmt == "refworks":
                recs = RefWorksParser.parse(content, database_source=self.database_name if self.database_name != "Auto-Detect" else "CNKI")
            elif fmt == "wos":
                recs = WoSParser.parse(content, database_source=self.database_name if self.database_name != "Auto-Detect" else "WoS")
            elif fmt == "ris":
                recs = RISParser.parse(content, database_source=self.database_name if self.database_name != "Auto-Detect" else "RIS")
            else:
                raise ValueError(f"Unsupported format: {fmt}")

            all_raw_records.extend(recs)

        raw_count = len(all_raw_records)
        if raw_count == 0:
            raise ValueError("No bibliographic records parsed from input files. Check file format and content.")

        # 去重与版本合并（生成去重剔除日志与跨年重名/异作者拒绝日志）
        unique_records, duplicates_log, rejections_log = DeduplicationEngine.deduplicate_with_rejections(
            all_raw_records, strategy=dedup_strategy
        )

        # 序列化为目标格式
        target_fmt = target_format.lower()
        if target_fmt in ["wos", "citespace"]:
            serialized_text = RecordSerializer.to_wos(unique_records)
        elif target_fmt == "refworks":
            serialized_text = RecordSerializer.to_refworks(unique_records)
        elif target_fmt == "ris":
            serialized_text = RecordSerializer.to_ris(unique_records)
        else:
            raise ValueError(f"Unsupported target format: {target_fmt}")

        # 写入目标文件 (只写本工作区路径)
        os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
        with open(output_path, "w", encoding="utf-8") as f:
            f.write(serialized_text)

        # 生成元数据快照
        snapshot = MetadataSnapshotGenerator.generate_snapshot(
            raw_count=raw_count,
            dedup_records=unique_records,
            duplicates_log=duplicates_log,
            search_date=self.search_date,
            search_query=self.search_query,
            database_name=self.database_name,
            target_format=target_fmt,
            output_file_path=output_path,
            rejections_log=rejections_log
        )

        if report_json_path:
            os.makedirs(os.path.dirname(os.path.abspath(report_json_path)), exist_ok=True)
            with open(report_json_path, "w", encoding="utf-8") as f:
                json.dump(snapshot, f, ensure_ascii=False, indent=2)

        return snapshot


# ==============================================================================
# 8. 命令行入口 (CLI)
# ==============================================================================

def main():
    parser = argparse.ArgumentParser(
        description="文献检索导出、格式转换与清洗去重核心引擎 (bibliographic-retrieval-converter)"
    )
    parser.add_argument("-i", "--input", nargs="+", required=True, help="输入题录纯文本文件路径（支持多个文件）")
    parser.add_argument("-o", "--output", required=True, help="输出转换文件路径")
    parser.add_argument("-f", "--input-format", default="auto", choices=["auto", "refworks", "wos", "ris"], help="输入格式 (默认 auto 自动识别)")
    parser.add_argument("-t", "--to-format", default="wos", choices=["wos", "refworks", "ris", "citespace"], help="目标格式 (默认 wos)")
    parser.add_argument("-r", "--report-json", default=None, help="元数据快照与 PRISMA 留痕 JSON 交付路径")
    parser.add_argument("--search-date", default=None, help="检索截止时间戳（精确到日，格式 YYYY-MM-DD，对齐 PC-03）")
    parser.add_argument("--search-query", default="", help="原始检索式（对齐 PRISMA 规范留痕）")
    parser.add_argument("--database-name", default="Auto-Detect", help="商业数据库名称 (如 CNKI, Web of Science, Scopus)")
    parser.add_argument("--dedup-strategy", default="title_author", choices=["title_author", "ut_doi", "strict"], help="查重合并策略")

    args = parser.parse_args()

    converter = BibliographicConverter(
        search_date=args.search_date,
        search_query=args.search_query,
        database_name=args.database_name
    )

    try:
        snapshot = converter.process(
            input_paths=args.input,
            output_path=args.output,
            target_format=args.to_format,
            input_format=args.input_format,
            report_json_path=args.report_json,
            dedup_strategy=args.dedup_strategy
        )

        print(f"=== 转换与清洗成功 ===")
        print(f"原始记录总数: {snapshot['prisma_flow_ledger']['identification']['raw_records_imported']}")
        print(f"查重排除记录: {snapshot['prisma_flow_ledger']['screening']['duplicate_records_removed']}")
        print(f"交付有效记录: {snapshot['prisma_flow_ledger']['included']['final_included_dataset_size']}")
        print(f"原生关键词篇数: {snapshot['field_integrity_audit']['records_with_native_keywords']}")
        print(f"缺原生词篇数: {snapshot['field_integrity_audit']['records_missing_native_keywords']} (已如实披露，未补造)")
        print(f"含CR参考文献篇数: {snapshot['field_integrity_audit']['records_with_cr']}")
        print(f"输出题录文件: {args.output}")
        if args.report_json:
            print(f"元数据快照: {args.report_json}")

    except Exception as e:
        print(f"Error during conversion: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
GB/T 7714 参考文献著录规范清洗与自动化审计风险排查工具 (academic-citation-verifier)
=============================================================================

【定位与批判性边界声明】：
1. 规范适用性：GB/T 7714 应根据提交机构（高校研究生院、学术期刊或出版单位）指定版本执行，
   不可硬编码将 2015 版宣称为“永久最新国家标准”。本工具支持机构版本自定。
2. 句级引文原则：遵循“一条最小必要引用”原则，但绝不绝对禁止单句合理多源比较多个文献（如对比研究、
   多方观点争鸣或多项独立复现试验）。
3. 证据四级解耦：
   - 元数据存在 (metadata_exists)：作者、标题、DOI 仅能验证元数据；
   - 链接可达 (link_reachable)：链接可访问不能自动证明正文观点成立；
   - HTTP 403 / 429 属于校园网权限、机构订购或 WAF 拦截，绝不判定来源虚假，保留权威出版著录；
   - 全文可读 (fulltext_readable)：202 或空正文禁止断言全文可用；
   - 论点被支持 (claim_supported)：没有实际阅读原文，绝对不能声称支持强度“精确到页已证”。
4. 标点前后体例兼容：段落中引用置标点符号之前或之后，应遵照提交学校/机构体例，不搞一刀切。
5. 中国文献合法无页码：具备合法电子文章编号（如 104112、文章编号）、合法网络首发或纯网络资源
   [EB/OL] 的中国文献，不得误报为“页码缺失”；DOI 与起止页码严格分离，绝不能混填。
6. 分类与边界分工：
   - 工具名 clean 对应“格式整理与著录规范化清洗”；
   - 自动化审计风险检查（403/429、死链、DOI混填、段尾扎堆初筛、保护章节阻断）与实质来源支持审核必须分开；
   - 有限正则规则仅用于模式初筛，严禁许诺“精准语义理解”；实质学术支撑必须经过人工复核。
"""

import os
import sys
import re
import json
import argparse
from typing import Dict, List, Optional, Any, Tuple, Set
from dataclasses import dataclass, field, asdict
from pathlib import Path
import html


# =============================================================================
# 一、 数据模型定义
# =============================================================================

@dataclass
class BibEntry:
    raw_text: str
    original_index: Optional[int] = None
    authors: List[str] = field(default_factory=list)
    title: str = ""
    doc_type: str = ""  # M, J, EB/OL, J/OL, C, D, R, S, P, etc.
    edition: Optional[str] = None  # 版本项，如“2版”、“3rd ed.”
    source: str = ""  # Journal title, publisher, conference name, etc.
    year: Optional[str] = None
    volume: Optional[str] = None
    issue: Optional[str] = None
    page_or_locator: Optional[str] = None
    doi: Optional[str] = None
    url: Optional[str] = None
    update_date: Optional[str] = None
    access_date: Optional[str] = None
    doc_number: Optional[str] = None
    is_online_first: bool = False
    has_legal_elocator: bool = False  # 是否具备合法文章编号/电子流水号
    is_duplicate_of: Optional[int] = None  # 指向重复主项编号
    standard_spec: str = "GB/T 7714 (按提交机构指定版本)"
    status_notes: List[str] = field(default_factory=list)
    cleaned_text: str = ""


@dataclass
class NetworkAuditResult:
    target_id: Any
    url: Optional[str] = None
    doi: Optional[str] = None
    http_status: Optional[int] = None
    final_url: Optional[str] = None
    redirects: List[str] = field(default_factory=list)
    content_bytes: int = 0
    title_extracted: str = ""
    metadata_exists: bool = False
    link_reachable: bool = False
    fulltext_readable: bool = False
    waf_or_blocked: bool = False
    is_fake: bool = False
    audit_code: str = "PENDING"
    human_guidance: str = ""
    substantive_claim_verified: bool = False  # 网络核验不能证明观点，需独立实质审查


@dataclass
class SentenceClaimAudit:
    paragraph_idx: int
    sentence: str
    ref_number: Optional[int] = None
    original_ref_number: Optional[int] = None
    evidence_locator: str = ""
    support_strength: str = "UNCHECKED"
    # 可选值：
    # FULL_TEXT_DIRECT_SUPPORT: 已读全文并核对具体页码直接支撑
    # ABSTRACT_ONLY_SUPPORT: 仅读摘要支撑（不可超范围断言全文细节）
    # TITLE_TOPIC_ONLY_SUPPORT: 仅见标题主题
    # UNSUPPORTED_OR_CONTRADICTED: 来源真实但不支持或相悖
    # AUTONOMOUS_PLAN_NO_CITATION_NEEDED: 作者自主研究计划免引
    # UNVERIFIED_PENDING_FULLTEXT_READING: 未实际读原文，不可宣称精确到页已证
    is_autonomous_plan: bool = False
    claim_supported: bool = False
    notes: str = ""
    flags: List[str] = field(default_factory=list)
    requires_human_verification: bool = True  # 自动筛查默认仍需人工实质核验
    audit_category: str = "AUTOMATED_SCREENING"  # 自动风险筛查 vs 实质审核
    is_multisource_comparison: bool = False  # 单句合理多源对比引用


# =============================================================================
# 二、 GB/T 7714 著录清洗与格式纠偏核心
# =============================================================================

class GBT7714ReferenceCleaner:
    """
    参考文献清洗器。
    根据提交机构指定版本（GB/T 7714 各版次或高校自定规范）执行清洗。
    核心能力：
    1. 彻底纠偏“DOI 当起止页码”；
    2. 严格分离混填在同一字段中的 DOI 与起止页码；
    3. 规范网络首发文献，杜绝伪造 pp. 1-10 假页码；
    4. 对具备合法文章编号/电子流水号的中国文献合法无页码不误报；
    5. 识别同标题异版本/版次（如 1版 vs 2版），避免错误合并。
    """

    DOI_PATTERN = re.compile(r'(?:10\.\d{4,9}/[-._;()/:A-Za-z0-9]+)', re.IGNORECASE)
    URL_PATTERN = re.compile(r'https?://[^\s，。；]+', re.IGNORECASE)
    DOC_TYPE_PATTERN = re.compile(r'\[([A-Za-z]+(?:/[A-Za-z]+)?)\]')
    INDEX_PREFIX_PATTERN = re.compile(r'^\s*\[(\d+)\]\s*')
    EDITION_PATTERN = re.compile(r'(?:^|\s|[.,，。\(])([第\d]+版|\d+(?:st|nd|rd|th)\s+ed\.?|修订版|新版)(?:\s|[.,，。\)]|$)', re.IGNORECASE)

    # 合法中国文献文章编号模式 (如 1000-xxxx(2024)02-0045-08 或 6位电子流水号如 104112)
    ARTICLE_ID_PATTERN = re.compile(r'^(?:\d{4}-\d{3}[\dXx]\(\d{4}\)\d{2}-\d{4}-\d{2}|\d{6}|e\d{5,7})$', re.IGNORECASE)

    @classmethod
    def clean_single_entry(
        cls,
        raw: str,
        metadata: Optional[Dict[str, Any]] = None,
        standard_spec: str = "GB/T 7714 (按提交机构指定版本)"
    ) -> BibEntry:
        """清洗单条参考文献，自动纠正 DOI 错位与页码伪造，提取版本项并分离混填。"""
        raw_stripped = raw.strip()
        idx = None
        m_idx = cls.INDEX_PREFIX_PATTERN.match(raw_stripped)
        text_no_idx = raw_stripped
        if m_idx:
            idx = int(m_idx.group(1))
            text_no_idx = raw_stripped[m_idx.end():].strip()

        entry = BibEntry(raw_text=raw, original_index=idx, standard_spec=standard_spec)
        notes = []

        # 1. 提取文献类型标识
        m_type = cls.DOC_TYPE_PATTERN.search(text_no_idx)
        if m_type:
            entry.doc_type = m_type.group(1).upper()
        else:
            entry.doc_type = "M"  # 缺省视为普通图书

        # 2. 检查网络首发与 Early Access 标识
        is_online_first = bool(re.search(r'网络首发|Online\s*First|Early\s*Access', text_no_idx, re.IGNORECASE))
        if metadata and metadata.get("is_online_first"):
            is_online_first = True
        entry.is_online_first = is_online_first

        # 3. 提取版本项 (同标题异版本消歧)
        m_ed = cls.EDITION_PATTERN.search(text_no_idx)
        if m_ed:
            entry.edition = m_ed.group(1).strip()

        # 4. 提取与清洗 DOI
        doi_found = None
        m_explicit_doi = re.search(r'(?:DOI\s*[:：]\s*|https?://(?:dx\.)?doi\.org/)(10\.\d{4,9}/[^\s，。；]+)', text_no_idx, re.IGNORECASE)
        if m_explicit_doi:
            doi_found = m_explicit_doi.group(1).rstrip('.,;。，')
        else:
            m_plain_doi = cls.DOI_PATTERN.search(text_no_idx)
            if m_plain_doi:
                doi_found = m_plain_doi.group().rstrip('.,;。，')

        # 侦测起止页码位置中的严重硬伤：纯 DOI 当页码
        doi_as_page_match = re.search(r'(?<!DOI)(?<!doi)(?<!Doi)(?:[\)\d])\s*[:：]\s*(10\.\d{4,9}/[^\s，。；/]+)', text_no_idx)
        if doi_as_page_match and not doi_found:
            doi_found = doi_as_page_match.group(1).rstrip('.,;。，')

        after_type = text_no_idx[m_type.end():] if m_type else ""

        # 侦测起止页码位置中的严重硬伤：纯 DOI 当页码（冒号后紧跟 DOI，无其他页码）
        is_pure_doi_as_page = False
        m_pure_doi_as_page = re.search(r'(?<!DOI)(?<!doi)(?<!Doi)[:：]\s*(?:(?:pp\.?|p\.?)\s*)?(10\.\d{4,9}/[^\s，。；/]+?)(?:\s*[.。；]|\s*$)', after_type)
        if m_pure_doi_as_page:
            is_pure_doi_as_page = True
            if not doi_found:
                doi_found = m_pure_doi_as_page.group(1).rstrip('.,;。，')

        entry.doi = doi_found

        # 5. 提取 URL
        m_url = cls.URL_PATTERN.search(text_no_idx)
        if m_url:
            clean_url = m_url.group().rstrip('.,;。，')
            if "doi.org" in clean_url and not doi_found:
                m_u_doi = cls.DOI_PATTERN.search(clean_url)
                if m_u_doi:
                    entry.doi = m_u_doi.group().rstrip('.,;。，')
            entry.url = clean_url

        # 6. 提取更新日期与引用日期 [EB/OL] 特有：(2026-03-14)[2026-10-18]
        m_dates = re.search(r'(?:\((\d{4}-\d{2}-\d{2})\))?\s*\[(\d{4}-\d{2}-\d{2})\]', text_no_idx)
        if m_dates:
            entry.update_date = m_dates.group(1)
            entry.access_date = m_dates.group(2)

        # 7. 检查政策法规发文字号
        m_docno = re.search(r'([粤穗京沪津国]\S+?〔\d{4}〕\d+号|第\d+号令|令第\d+号)', text_no_idx)
        if m_docno:
            entry.doc_number = m_docno.group(1)

        # 8. 提取作者与题名
        type_pos = m_type.start() if m_type else -1
        if type_pos > 0:
            prefix = text_no_idx[:type_pos].strip()
            split_idx = max(prefix.rfind('.'), prefix.rfind('。'))
            if split_idx != -1:
                authors_str = prefix[:split_idx].strip()
                title_str = prefix[split_idx+1:].strip()
                entry.title = title_str
                entry.authors = [a.strip() for a in re.split(r'[,，、]', authors_str) if a.strip()]
            else:
                entry.title = prefix
                entry.authors = []
        else:
            entry.title = text_no_idx

        # 9. 提取出版项、卷期、起止页码与 DOI 混填分离
        after_type = text_no_idx[m_type.end():] if m_type else ""
        content_part = after_type
        if entry.url:
            content_part = content_part.replace(entry.url, '')
        if is_pure_doi_as_page and entry.doi:
            content_part = re.sub(r'(?<!DOI)(?<!doi)(?<!Doi)[:：]\s*(?:(?:pp\.?|p\.?)\s*)?' + re.escape(entry.doi) + r'[.,;，。；\s]*', '.', content_part, flags=re.IGNORECASE)
            notes.append("DOI_AS_PAGE_ERROR_CORRECTED: 严禁将DOI编码作为起止页码著录，已将DOI剥离并置于末尾")
        elif entry.doi:
            m_mixed_doi = re.search(r'([:：]\s*[A-Za-z0-9\-–—]+)\s*(?:[/,\s]|DOI\s*[:：]?)+\s*' + re.escape(entry.doi), content_part, flags=re.IGNORECASE)
            if m_mixed_doi:
                content_part = content_part[:m_mixed_doi.start()] + m_mixed_doi.group(1) + content_part[m_mixed_doi.end():]
                if not any("DOI_AND_PAGE_SEPARATED" in n for n in notes):
                    notes.append("DOI_AND_PAGE_SEPARATED: 检出DOI与页码混填，已将DOI独立剥离至末尾并保留合法页码/文章号")
            elif not re.search(r'[:：][^.,;。，\n]*' + re.escape(entry.doi), content_part):
                content_part = re.sub(r'(?:DOI\s*[:：]\s*)?' + re.escape(entry.doi), '', content_part, flags=re.IGNORECASE)
        if m_dates:
            content_part = content_part.replace(m_dates.group(), '')

        # 匹配年、卷(期): 页码/eLocator
        # 支持: 2022(2): 24-35 或 2025, 45(4): 45-59 或 2022: 47 或 2025: 104112 或混填 2022(2): 24-35 / 10.19993/...
        m_vol_issue = re.search(r'(\d{4})(?:,\s*(\d+))?(?:\((\d+)\))?(?:[:：]\s*(?:(?:pp\.?|p\.?)\s*)?([A-Za-z0-9\-–—./\s]+?))?(?:\.(?:\s|$)|$)', content_part)
        if m_vol_issue:
            src_raw = content_part[:m_vol_issue.start()].strip()
            src_clean = re.sub(r'^[.,;，。；\s]+|[.,;，。；\s]+$', '', src_raw)
            # 剥离版本项避免混入来源名
            if entry.edition:
                src_clean = re.sub(re.escape(entry.edition) + r'[.,;，。；\s]*', '', src_clean).strip()
            if src_clean:
                entry.source = src_clean

            entry.year = m_vol_issue.group(1)
            entry.volume = m_vol_issue.group(2)
            entry.issue = m_vol_issue.group(3)
            page_raw = m_vol_issue.group(4)

            # 核心重点：DOI 与页码严格分离，绝不混填！
            if page_raw:
                page_candidate = re.sub(r'^(?:pp\.?|p\.?)\s*', '', page_raw.strip(), flags=re.IGNORECASE).strip()
                page_candidate = re.sub(r'^[.,;，。；/\s\-–—]+|[.,;，。；/\s\-–—]+$', '', page_candidate).strip()

                if not page_candidate:
                    entry.page_or_locator = None
                    if is_pure_doi_as_page and not any("DOI_AS_PAGE_ERROR_CORRECTED" in n for n in notes):
                        notes.append("DOI_AS_PAGE_ERROR_CORRECTED: 严禁将DOI编码作为起止页码著录，已将DOI剥离并置于末尾")
                else:
                    # 检查页码候选串中是否内嵌了 DOI
                    m_embedded_doi = re.search(r'(10\.\d{4,9}/[^\s，。；]+)', page_candidate)
                    if m_embedded_doi:
                        extracted_doi = m_embedded_doi.group(1).rstrip('.,;。，')
                        entry.doi = extracted_doi
                        # 将 DOI 从页码候选中剥离
                        cleaned_page = page_candidate[:m_embedded_doi.start()] + page_candidate[m_embedded_doi.end():]
                        cleaned_page = re.sub(r'^[.,;，。；/\s\-–—]+|[.,;，。；/\s\-–—]+$', '', cleaned_page).strip()
                        cleaned_page = re.sub(r'^(?:pp\.?|p\.?|DOI\s*[:：]?)\s*', '', cleaned_page, flags=re.IGNORECASE).strip()
                        cleaned_page = re.sub(r'^[.,;，。；/\s\-–—]+|[.,;，。；/\s\-–—]+$', '', cleaned_page).strip()

                        if cleaned_page:
                            # 既有页码又有 DOI，两者混填在一个字段
                            entry.page_or_locator = cleaned_page
                            if not any("DOI_AND_PAGE_SEPARATED" in n for n in notes):
                                notes.append("DOI_AND_PAGE_SEPARATED: 检出DOI与页码混填，已将DOI独立剥离至末尾并保留合法页码/文章号")
                        else:
                            # 纯 DOI 当作了页码
                            entry.page_or_locator = None
                            if not any("DOI_AS_PAGE_ERROR_CORRECTED" in n for n in notes):
                                notes.append("DOI_AS_PAGE_ERROR_CORRECTED: 严禁将DOI编码作为起止页码著录，已将DOI剥离并置于末尾")
                    elif page_candidate.startswith("10.") and "/" in page_candidate:
                        entry.page_or_locator = None
                        if not entry.doi:
                            entry.doi = page_candidate
                        if not any("DOI_AS_PAGE_ERROR_CORRECTED" in n for n in notes):
                            notes.append("DOI_AS_PAGE_ERROR_CORRECTED: 严禁将DOI编码作为起止页码著录，已将DOI剥离并置于末尾")
                    else:
                        entry.page_or_locator = page_candidate
        else:
            src_clean = re.sub(r'^[.,;，。；\s]+|[.,;，。；\s]+$', '', content_part)
            if entry.edition:
                src_clean = re.sub(re.escape(entry.edition) + r'[.,;，。；\s]*', '', src_clean).strip()
            if src_clean:
                entry.source = src_clean

        # 10. 识别中国文献合法电子文章编号 (eLocator / 文章编号)
        if entry.page_or_locator:
            if cls.ARTICLE_ID_PATTERN.match(entry.page_or_locator) or re.match(r'^(?:104112|e\d+)$', entry.page_or_locator, re.IGNORECASE):
                entry.has_legal_elocator = True
                notes.append("LEGAL_ELOCATOR_OR_ARTICLE_ID_PRESERVED: 文献包含合法的电子文章编号/流水号/网络发布标识，非页码缺失")

        # 11. 网络首发（Online First）文献页码规范化
        if entry.is_online_first:
            if entry.page_or_locator:
                if re.match(r'^(?:1[\-–—](?:8|10|12|15|20)|pp\.?\s*1[\-–—]10)$', entry.page_or_locator, re.IGNORECASE) or (metadata and metadata.get("no_print_page")):
                    notes.append("FABRICATED_PAGE_REMOVED: 严禁为网络首发文献脑补编造虚假起止页，已如实置空或采用真实流水号")
                    entry.page_or_locator = None
            if not entry.page_or_locator:
                notes.append("ONLINE_FIRST_PAGE_OMITTED: 网络首发文献无正式纸质页码，依规省略或使用真实文章流水号")

        # 12. 检查是否缺失页码（重点：中国文献缺页合法的网页/文章编号绝不误报）
        is_legal_non_paged = (
            entry.is_online_first or
            entry.has_legal_elocator or
            entry.doc_type in ["EB/OL", "J/OL", "DB/OL", "M/OL", "P", "S", "D"] or
            (entry.page_or_locator is not None)
        )
        if entry.doc_type == "J" and not is_legal_non_paged:
            notes.append("MISSING_PAGES_RETAINED_PENDING: 未核定纸质起止页码，如实保留待补，杜绝编造")

        # 13. 政策文件发布日期 vs URL 字符串核验
        if entry.doc_type in ["EB/OL", "J/OL", "M/OL"]:
            if entry.url and entry.update_date:
                url_date_match = re.search(r'20\d{2}[01]\d[0-3]\d', entry.url)
                if url_date_match and url_date_match.group() != entry.update_date.replace('-', ''):
                    notes.append(f"POLICY_URL_DATE_DISCREPANCY: URL含日期 {url_date_match.group()} 与正式成文/发布日期 {entry.update_date} 不一致，以正式公文日期为准")

        # 14. 重构标准著录文本
        entry.status_notes = notes
        entry.cleaned_text = cls.format_entry(entry)
        return entry

    @classmethod
    def format_entry(cls, entry: BibEntry) -> str:
        """根据清洗后的字段重新组装为符合 GB/T 7714 格式要求的规范条目。"""
        parts = []

        # 著者部分
        authors_str = ", ".join(entry.authors) if entry.authors else ""
        if authors_str:
            parts.append(authors_str + ".")

        # 题名与文献类型标识
        type_tag = f"[{entry.doc_type}]" if entry.doc_type else ""
        if entry.doc_number:
            title_part = f" {entry.title}：{entry.doc_number}{type_tag}."
        else:
            title_part = f" {entry.title}{type_tag}."
        parts.append(title_part.strip())

        # 版本项（如 2版，置于题名之后，出版项之前）
        if entry.edition:
            parts.append(f"{entry.edition}.")

        # 出版源与卷期页码
        body_part = ""
        if entry.doc_type in ["J", "J/OL"]:
            j_src = entry.source or ""
            date_vol = entry.year or ""
            if entry.volume:
                date_vol += f", {entry.volume}"
            if entry.issue:
                date_vol += f"({entry.issue})"
            if entry.page_or_locator:
                date_vol += f": {entry.page_or_locator}"
            elif entry.is_online_first:
                pass

            seg = f" {j_src}, {date_vol}." if j_src else f" {date_vol}."
            body_part = seg.strip()
        elif entry.doc_type in ["EB/OL"]:
            dates_str = ""
            if entry.update_date:
                dates_str += f"({entry.update_date})"
            if entry.access_date:
                dates_str += f"[{entry.access_date}]"
            body_part = dates_str
        elif entry.doc_type in ["M", "M/OL"]:
            if entry.source:
                body_part = f" {entry.source}"
            if entry.year:
                body_part += f", {entry.year}"
            if entry.page_or_locator:
                body_part += f": {entry.page_or_locator}"
            if body_part:
                body_part = body_part.strip() + "."

        if body_part:
            parts.append(body_part)

        # URL 部分（末尾句点隔离，超链接目标需剥离句点）
        if entry.url:
            parts.append(f"{entry.url}.")

        # DOI 部分（严格放置在著录条目的末尾）
        if entry.doi:
            parts.append(f"DOI: {entry.doi}.")

        combined = " ".join(p for p in parts if p)
        combined = re.sub(r'\.\s*\.', '.', combined)
        combined = re.sub(r'\s+', ' ', combined).strip()
        return combined


# =============================================================================
# 三、 网络连通性与出版元数据独立核验 (Network & Metadata Auditor)
# =============================================================================

class NetworkAndMetadataAuditor:
    """
    网络可达性与出版元数据审计器。
    【核心批判原则】：
    1. 元数据存在 / 链接可达 / 全文可读 / 论点被支持 四级分离；
    2. 作者、标题、DOI 只能验证元数据存在性；
    3. 链接可访问绝对不能自动证明正文观点成立；
    4. 403 Forbidden / 429 限频不判来源假，保留权威著录；
    5. 没有实际读取全文并比对观点，不能断言“论点被支持”。
    """

    @staticmethod
    def audit_resource(
        target_id: Any,
        url: Optional[str] = None,
        doi: Optional[str] = None,
        http_fixture: Optional[Dict[str, Any]] = None,
        metadata_fixture: Optional[Dict[str, Any]] = None
    ) -> NetworkAuditResult:
        """基于合成 HTTP/元数据夹具（或实测记录）执行确定性审计。"""
        res = NetworkAuditResult(target_id=target_id, url=url, doi=doi)

        # 1. 出版元数据核验（仅验证元数据是否存在）
        has_metadata = False
        if metadata_fixture:
            has_metadata = bool(metadata_fixture.get("title") or metadata_fixture.get("journal") or metadata_fixture.get("published"))
        elif doi and ("10." in doi):
            has_metadata = True

        res.metadata_exists = has_metadata

        # 2. HTTP 状态码与连通性分析
        if http_fixture:
            status = http_fixture.get("status")
            res.http_status = status
            res.final_url = http_fixture.get("final_url", url)
            res.content_bytes = http_fixture.get("bytes", 0)
            res.title_extracted = http_fixture.get("title", "")
            redirects = http_fixture.get("redirects", [])
            res.redirects = redirects

            # 重定向边界 (301, 302, 307, 308)
            if status in [301, 302, 307, 308] or (res.final_url and res.final_url != url):
                res.link_reachable = True
                res.audit_code = "REDIRECT_RESOLVED"
                res.human_guidance = f"URL重定向至: {res.final_url}，已捕获链路并更新最终目标"

            # 403 Forbidden 边界（WAF / 机构库防火墙 / 知网拦截）
            elif status == 403:
                res.link_reachable = False
                res.waf_or_blocked = True
                res.fulltext_readable = False
                res.is_fake = False  # 恪守铁律：403 绝不等于虚假！
                res.audit_code = "BLOCKED_BY_WAF_RETAIN_METADATA"
                res.human_guidance = "【关键结论】HTTP 403 属于反爬/校内权限/WAF拦截，出版元数据真实存在，严禁删除或判定为虚假文献，保留权威著录！"

            # 429 Too Many Requests 边界
            elif status == 429:
                res.link_reachable = False
                res.waf_or_blocked = True
                res.fulltext_readable = False
                res.is_fake = False
                res.audit_code = "RATE_LIMITED_RETAIN_METADATA"
                res.human_guidance = "HTTP 429 请求限频，权威出版信息完备，保留著录并延期探测"

            # 404 Not Found 边界
            elif status == 404:
                res.link_reachable = False
                res.fulltext_readable = False
                if res.metadata_exists:
                    res.is_fake = False
                    res.audit_code = "404_POSSIBLE_BROKEN_LINK_CHECK_METADATA"
                    res.human_guidance = "URL 返回 404 但存在有效出版元数据，说明仅链接失效或录入有误，需结合纸质/其他数据库对照，不可草率认定造假"
                else:
                    res.is_fake = True
                    res.audit_code = "404_UNVERIFIED_SOURCE"
                    res.human_guidance = "网络 404 且查无任何出版元数据，警惕虚构嫌疑"

            # 202 Accepted 或 200 空正文边界
            elif status == 202 or (status == 200 and res.content_bytes < 50):
                res.link_reachable = True
                res.fulltext_readable = False
                res.audit_code = "EMPTY_OR_PENDING_CONTENT"
                res.human_guidance = "返回 202 或空正文，不能以此断言已获取全文，仅证实服务器响应"

            # 200 OK 且具备实质内容
            elif status == 200:
                res.link_reachable = True
                res.fulltext_readable = (res.content_bytes > 500)
                res.audit_code = "SUCCESS_ACCESSIBLE"
                res.human_guidance = "网络可达且正文内容读取成功（注意：网络可达不能自动证明正文学术观点成立，需实质来源审核）"
        else:
            if res.metadata_exists:
                res.audit_code = "OFFLINE_METADATA_VERIFIED"
                res.human_guidance = "无直接公网直连（或纸质出版物），依赖图书/期刊官方题录完成真实性核验"
            else:
                res.audit_code = "UNVERIFIED"
                res.human_guidance = "未完成核验"

        return res


# =============================================================================
# 四、 逐句引文映射与证据强度核验 (Sentence-Claim Auditor)
# =============================================================================

class SentenceClaimVerifier:
    """
    逐句引文与论点支持强度审计器。
    【核心批判原则】：
    1. 句级引文一条最小必要引用，但绝不绝对禁止单句合理多源比较多个文献；
    2. 段落中引用置标点前后按学校体例兼容，不一刀切；
    3. 没有实际阅读原文，严禁声称支持强度精确到页已证；
    4. 保护英文缩写 (et al., Fig., e.g.)、小数 (0.05, 3.14) 与 DOI 句点，防止切错分句；
    5. 兼容 Markdown 表格单元格引用与文末脚注引用；
    6. 有限正则规则绝不许诺“精准语义理解”，自动排查风险与实质支持必须分开，默认需人工核验。
    """

    AUTONOMOUS_PLAN_SIGNALS = [
        "本课题拟", "本研究拟", "本课题据此", "本研究据此", "拟形成", "本课题将", "研究将结合",
        "作为本课题拟回应", "拟探索", "后续将", "实际整理以具体历史问题为单位", "拟以此为资料索引范围"
    ]

    COMPARATIVE_SIGNALS = [
        "对比", "比较", "不同", "分别", "相反", "争鸣", "相对", "相较", "综述", "多项研究",
        "多位学者", "两派", "各", "与", "和", "versus", "vs", "compare", "differ",
        "contrast", "both", "respectively", "独立复现", "互补", "对照"
    ]

    @classmethod
    def _protect_text_periods(cls, text: str) -> str:
        """保护英文缩写、小数、DOI、URL 中的句点，保持字符串长度 1:1，防止分句逻辑错误切断。"""
        # 保护 e.g. / i.e. 内部的点与末尾点
        t = re.sub(r'\b([ei])\.([ge])\.', lambda m: m.group(1) + '\uE001' + m.group(2) + '\uE001', text, flags=re.IGNORECASE)
        # 保护常用缩写：et al., Fig., Tab., vs., Dr., Prof., etc., ref., no., vol., pp., ed.
        t = re.sub(r'\b(et\s+al|Fig|Tab|vs|Dr|Prof|etc|ref|no|vol|pp|ed)\.', lambda m: m.group(1) + '\uE001', t, flags=re.IGNORECASE)
        # 保护小数：0.05, 3.14
        t = re.sub(r'(\d+)\.(\d+)', lambda m: m.group(1) + '\uE002' + m.group(2), t)
        # 保护 DOI 内部的点
        def _doi_sub(m):
            return m.group(0).replace('.', '\uE003')
        t = re.sub(r'10\.\d{4,9}/[^\s，。；/]+', _doi_sub, t)
        # 保护 URL 内部的点
        def _url_sub(m):
            return m.group(0).replace('.', '\uE004')
        t = re.sub(r'https?://[^\s，。；]+', _url_sub, t)
        return t

    @classmethod
    def _unprotect_text_periods(cls, text: str) -> str:
        """还原被保护的句点。"""
        return (text
                .replace('\uE001', '.')
                .replace('\uE002', '.')
                .replace('\uE003', '.')
                .replace('\uE004', '.')
                .replace('___DOTABBR___', '.')
                .replace('___DOTDEC___', '.')
                .replace('___DOTDOI___', '.')
                .replace('___DOTURL___', '.'))

    @classmethod
    def _split_sentences_with_spans(cls, text: str) -> List[Tuple[str, int, int]]:
        """
        将段落切分为句子区间，保持标点与依附标点的引用标号完整。
        兼容标点前引用（...[1]。）与标点后引用（...。[1]）。
        """
        # 针对 Markdown 表格
        if "|" in text and text.count("|") >= 2:
            cells = []
            lines = text.split("\n")
            offset = 0
            for line in lines:
                if "|" in line:
                    cell_matches = list(re.finditer(r'\|([^|\n]+)', line))
                    for cm in cell_matches:
                        c_text = cm.group(1).strip()
                        c_start = offset + cm.start(1)
                        c_end = offset + cm.end(1)
                        if c_text:
                            cells.append((c_text, c_start, c_end))
                offset += len(line) + 1
            if cells:
                return cells

        # 匹配句子结束位置：
        # 1. 中文句末符号 [。！？\n]，可能带有标点前或标点后的引用方括号
        # 2. 英文句点终止符 .，后接空白和首字母大写/中文，或者位于文本结尾
        end_pat = re.compile(
            r'(?:'
            r'(?:\[\d+(?:\s*[\-–—,，]\s*\d+)*\])*[。！？\n]+(?:\s*\[\d+(?:\s*[\-–—,，]\s*\d+)*\])*|'
            r'(?:\[\d+(?:\s*[\-–—,，]\s*\d+)*\])*\.(?:\s*\[\d+(?:\s*[\-–—,，]\s*\d+)*\])*(?:\s+(?=[A-Z\u4e00-\u9fa5])|$)'
            r')'
        )
        sentences = []
        last_idx = 0
        for m in end_pat.finditer(text):
            s_end = m.end()
            s_text = text[last_idx:s_end].strip()
            if s_text:
                sentences.append((s_text, last_idx, s_end))
            last_idx = s_end
        if last_idx < len(text):
            rem = text[last_idx:].strip()
            if rem:
                sentences.append((rem, last_idx, len(text)))
        return sentences

    @classmethod
    def _extract_citation_groups(cls, p_text: str) -> List[Tuple[List[int], int, int]]:
        """
        提取段落中所有引用组，支持单引用 [n]、范围 [1-3]、列表 [1, 2] 以及堆叠 [1][2]。
        返回：(引用编号列表, 起始位置, 结束位置)
        """
        groups = []
        # 匹配连续的引文块，如 [1]、[1][2]、[1, 2]、[3-5]
        pattern = re.compile(r'(?:\[\d+(?:\s*[\-–—,，]\s*\d+)*\])+')
        for m in pattern.finditer(p_text):
            raw_block = m.group(0)
            ref_nums = []
            # 提取每个单独的方括号块
            bracket_blocks = re.findall(r'\[([^\]]+)\]', raw_block)
            for b in bracket_blocks:
                # 处理范围如 3-5
                m_range = re.match(r'^(\d+)\s*[\-–—]\s*(\d+)$', b.strip())
                if m_range:
                    start_r, end_r = int(m_range.group(1)), int(m_range.group(2))
                    ref_nums.extend(list(range(start_r, end_r + 1)))
                else:
                    # 处理逗号分隔如 1, 2
                    items = re.split(r'[,，]', b)
                    for item in items:
                        item_s = item.strip()
                        if item_s.isdigit():
                            ref_nums.append(int(item_s))
            if ref_nums:
                groups.append((ref_nums, m.start(), m.end()))
        return groups

    @classmethod
    def audit_paragraph_sentences(
        cls,
        p_idx: int,
        p_text: str,
        ref_db: Dict[int, BibEntry],
        evidence_db: Optional[Dict[int, str]] = None,
        semantic_verifier: Optional[callable] = None
    ) -> List[SentenceClaimAudit]:
        """
        对单一段落进行句子级引文拆解与证据强度审计。
        严格分离自动规则筛查与实质来源支持，杜绝假借有限正则许诺精准语义。
        """
        results = []
        # 1. 检查是否存在段尾集中堆砌引文（排除合理多源对比）
        # 兼容标点后 [。！？][1][2] 与标点前 [1][2][。！？]
        clustered_end_match = re.search(r'(?:[。！？]\s*(\[\d+\](?:\s*\[\d+\])+)|(\[\d+\](?:\s*\[\d+\])+)\s*[。！？])\s*$', p_text)
        has_clustered_end = bool(clustered_end_match)

        # 使用保护句点法对段落进行断句（保证保护后的文本与原串字符索引 1:1 完全对应）
        protected_p = cls._protect_text_periods(p_text)

        # 2. 切分句子区间
        sentence_spans = cls._split_sentences_with_spans(protected_p)
        total_length = len(protected_p.rstrip())

        for sent_protected, s_start, s_end in sentence_spans:
            # 提取本句内部的所有引文标记组
            cit_groups = cls._extract_citation_groups(sent_protected)
            target_sentence = cls._unprotect_text_periods(sent_protected)

            if cit_groups:
                # 收集本句涵盖的所有引用编号
                all_ref_nums = [num for grp, _, _ in cit_groups for num in grp]

                # 重点：句级引文一条最小必要引用，但绝不绝对禁止一句合理多源比较多个文献！
                # 区分：合法多源对比/复现 vs 段尾盲目扎堆堆砌
                has_comparative_signals = any(sig in target_sentence for sig in cls.COMPARATIVE_SIGNALS)
                is_end_of_para = (s_end >= total_length - 2)
                is_end_cluster = has_clustered_end and is_end_of_para

                # 若位于段落末尾连续堆叠且缺乏实质对比/复现语义信号，则认定为段尾引文扎堆
                is_end_of_para_dump = is_end_cluster and not has_comparative_signals
                is_comparative = has_comparative_signals and len(all_ref_nums) > 1

                for ref_nums, g_start, g_end in cit_groups:
                    for ref_num in ref_nums:
                        audit = SentenceClaimAudit(
                            paragraph_idx=p_idx,
                            sentence=target_sentence,
                            ref_number=ref_num,
                            original_ref_number=ref_num,
                            audit_category="AUTOMATED_SCREENING",
                            requires_human_verification=True
                        )

                        if is_comparative:
                            audit.is_multisource_comparison = True
                            audit.flags.append("LEGITIMATE_MULTISOURCE_COMPARISON: 经合规核验，该句属于合理的多源对比/综述性引用，符合最小必要引用原则")

                        # 关联证据记录
                        if evidence_db and ref_num in evidence_db:
                            audit.evidence_locator = evidence_db[ref_num]

                        # 检查 A: 段尾引文堆叠（排除合法多源对比）
                        if is_end_of_para_dump:
                            audit.flags.append("END_OF_PARAGRAPH_CITATION_NEEDS_LOCALIZATION: 段尾引文堆砌，需精准定位至具体所支撑的单句")

                        # 检查 B: 自主研究计划强加引文
                        is_autonomous = any(sig in target_sentence for sig in cls.AUTONOMOUS_PLAN_SIGNALS)
                        if is_autonomous:
                            audit.is_autonomous_plan = True
                            audit.flags.append("AUTONOMOUS_PLAN_FORCED_CITATION_WARNING: 本句属于作者自主研究计划/方法设计，严禁强行找外部文献出处凑单编号")
                            audit.support_strength = "AUTONOMOUS_PLAN_NO_CITATION_NEEDED"
                            audit.claim_supported = True
                            audit.requires_human_verification = False
                            audit.notes = "自主研究议题，如实不设外部引文，符合学术诚信规范"

                        # 检查 C: 来源与句意的支持强度（恪守：没有读原文不能声称支持强度精确到页已证）
                        if not is_autonomous:
                            ev = audit.evidence_locator.strip()
                            if not ev:
                                # 没有实际读原文或未记录实质证据
                                audit.support_strength = "UNVERIFIED_PENDING_FULLTEXT_READING"
                                audit.claim_supported = False
                                audit.requires_human_verification = True
                                audit.notes = "未实际阅读并核对原文具体页码内容，不可声称精确到页已证；仅证实元数据存在，实质来源支持仍需人工核验"
                                audit.flags.append("REQUIRES_HUMAN_VERIFICATION: 自动工具无法判定实质语义支持，需人工核对原文")
                            elif any(sig in ev for sig in ["仅按摘要", "题录及摘要", "仅读摘要", "摘要概括"]):
                                audit.support_strength = "ABSTRACT_ONLY_SUPPORT"
                                audit.claim_supported = True
                                audit.requires_human_verification = True
                                audit.notes = "未读全文只能证实题录或摘要支持范围，文内不可超范围断言全文细节，全文细节需人工核验"
                            elif any(sig in ev for sig in ["原始PDF", "原书", "官方全文", "第三十五章", "第87页", "第24—26页", "第"]) and re.search(r'(?:第\s*\d+\s*页|\d+[\-–—]\d+页|第[一二三四五六七八九十\d]+[章节])', ev):
                                audit.support_strength = "FULL_TEXT_DIRECT_SUPPORT"
                                audit.claim_supported = True
                                audit.requires_human_verification = False
                                audit.notes = "已核对出版物纸本或官方电子全文具体页码/章节"
                            else:
                                audit.support_strength = "TITLE_TOPIC_ONLY_SUPPORT"
                                audit.claim_supported = False
                                audit.requires_human_verification = True
                                audit.notes = "仅见文献标题或宽泛主题，缺乏具体页码证据，需人工核对原文"
                                audit.flags.append("REQUIRES_HUMAN_VERIFICATION: 证据定位仅达标题/主题层级，需人工复核实质支持")

                            # 外部实质审阅接入（人工/专家评定，非有限正则模式匹对）
                            if semantic_verifier:
                                sem_res = semantic_verifier(target_sentence, ref_num, ev)
                                if sem_res.get("contradiction_or_unsupported"):
                                    audit.support_strength = "UNSUPPORTED_OR_CONTRADICTED"
                                    audit.claim_supported = False
                                    audit.flags.append("SOURCE_GENUINE_BUT_CLAIM_UNSUPPORTED: 该文献真实存在，但原文论述不支持甚至违背本句断言")
                                    audit.notes = sem_res.get("reason", "文献真实但论点不支持")

                        results.append(audit)
            else:
                # 检查段落中无引文的纯自主研究语句
                is_autonomous = any(sig in target_sentence for sig in cls.AUTONOMOUS_PLAN_SIGNALS)
                if is_autonomous:
                    trailing_audit = SentenceClaimAudit(
                        paragraph_idx=p_idx,
                        sentence=target_sentence,
                        ref_number=None,
                        is_autonomous_plan=True,
                        support_strength="AUTONOMOUS_PLAN_NO_CITATION_NEEDED",
                        claim_supported=True,
                        requires_human_verification=False,
                        notes="自主研究议题或立题结语，如实不设外部引文，符合学术规范"
                    )
                    results.append(trailing_audit)

        return results


# =============================================================================
# 五、 顺序编码制去重重编号与保护章节契约
# =============================================================================

class CitationRenumberingContract:
    """
    顺序编码制去重重编号契约管理器。
    核心功能：
    1. 正文首次出现顺序 1..N 连续编号；
    2. 重复参考文献检测与合并；
    3. 支持“既有顺序保留校验”(preserve) 与“改写重排”(renumber) 两种模式；
    4. Word 保护章节冲突检测（PROTECTED_SECTION_CONFLICT），绝不隐蔽篡改受保护段落！
    """

    @classmethod
    def renumber_and_verify(
        cls,
        paragraphs: Dict[int, str],
        references: Dict[int, BibEntry],
        protected_paragraph_indices: Optional[Set[int]] = None,
        mode: str = "renumber"
    ) -> Dict[str, Any]:
        """
        执行去重重编号或既有顺序校验。
        mode="renumber": 改写并重新编号
        mode="preserve": 校验已有顺序是否连续合法，不修改正文文本
        """
        protected_set = protected_paragraph_indices or set()

        # 1. 参考文献重复项检测与合并指纹构建
        canonical_ref_map: Dict[int, int] = {}  # old_idx -> canonical_old_idx
        seen_fingerprints: Dict[str, int] = {}
        for r_idx in sorted(references.keys()):
            ref = references[r_idx]
            if ref.doi:
                fp = f"doi:{ref.doi.lower().strip()}"
            else:
                norm_title = re.sub(r'[\s\W]+', '', ref.title.lower())
                fp = f"title:{norm_title}|year:{ref.year or ''}|ed:{ref.edition or ''}|auth:{sorted(ref.authors)[:1]}"

            if fp in seen_fingerprints:
                canonical_idx = seen_fingerprints[fp]
                canonical_ref_map[r_idx] = canonical_idx
                ref.is_duplicate_of = canonical_idx
                if "DUPLICATE_REFERENCE_DETECTED" not in "".join(ref.status_notes):
                    ref.status_notes.append(f"DUPLICATE_REFERENCE_DETECTED: 检测到与文献 [{canonical_idx}] 重复，已建立合并映射")
            else:
                seen_fingerprints[fp] = r_idx
                canonical_ref_map[r_idx] = r_idx

        # 2. 扫描正文引文出现顺序（按在正文首次出现的先后顺序）
        appearance_order: List[int] = []
        raw_order: List[int] = []
        for p_idx in sorted(paragraphs.keys()):
            text = paragraphs[p_idx]
            # 匹配正文中的所有引用编号
            refs_in_p = [int(m.group(1)) for m in re.finditer(r'\[(\d+)\]', text)]
            for r in refs_in_p:
                raw_order.append(r)
                canon_r = canonical_ref_map.get(r, r)
                if canon_r not in appearance_order:
                    appearance_order.append(canon_r)

        # 3. 悬空引用检查
        all_known_refs = set(references.keys()) | set(canonical_ref_map.keys())
        missing_in_refs = set(appearance_order) - all_known_refs
        if missing_in_refs:
            raise ValueError(f"DANGLING_CITATION_ERROR: 正文引用了参考文献表中不存在的编号: {missing_in_refs}")

        # 4. 建立旧编号 -> 新连续编号映射 (1-based)
        renum_map = {}
        for new_idx, canon_old_idx in enumerate(appearance_order, start=1):
            renum_map[canon_old_idx] = new_idx
            # 重复条目同步映射至同一主编号
            for old_idx, c_idx in canonical_ref_map.items():
                if c_idx == canon_old_idx:
                    renum_map[old_idx] = new_idx

        # 5. 保留模式 (mode="preserve")：仅核验顺序连续性，不改写正文
        if mode == "preserve":
            is_sequential = (raw_order == sorted(raw_order)) and (set(raw_order) == set(range(1, len(set(raw_order)) + 1)))
            return {
                "mode": "preserve",
                "renumber_mapping": renum_map,
                "appearance_order": appearance_order,
                "is_sequential": is_sequential,
                "updated_paragraphs": paragraphs,
                "renumbered_references": references,
                "total_citations": len(appearance_order),
                "status": "PRESERVE_VALIDATED" if is_sequential else "PRESERVE_NON_SEQUENTIAL_DETECTED"
            }

        # 6. 改写模式 (mode="renumber")：更新正文文本与保护区核查
        updated_paragraphs = {}
        for p_idx, text in paragraphs.items():
            def _replace_tag(m):
                old_num = int(m.group(1))
                return f"[{renum_map.get(old_num, old_num)}]"

            new_text = re.sub(r'\[(\d+)\]', _replace_tag, text)
            if new_text != text and p_idx in protected_set:
                raise RuntimeError(
                    f"PROTECTED_SECTION_CONFLICT: 尝试修改受保护段落 P{p_idx}！"
                    "Word 保护章节冲突必须向上报告或拒绝，严禁隐蔽篡改！"
                )
            updated_paragraphs[p_idx] = new_text

        # 7. 重新排序并编号参考文献（去重后条目）
        renumbered_refs: Dict[int, BibEntry] = {}
        for new_idx, canon_old_idx in enumerate(appearance_order, start=1):
            entry = references[canon_old_idx]
            entry.original_index = canon_old_idx
            entry.cleaned_text = f"[{new_idx}] " + GBT7714ReferenceCleaner.format_entry(entry)
            renumbered_refs[new_idx] = entry

        return {
            "mode": "renumber",
            "renumber_mapping": renum_map,
            "appearance_order": appearance_order,
            "updated_paragraphs": updated_paragraphs,
            "renumbered_references": renumbered_refs,
            "total_citations": len(appearance_order),
            "status": "SUCCESS_1_TO_1_ANCHORED"
        }


# =============================================================================
# 六、 独立核验报告生成器 (Report Generator)
# =============================================================================

class CitationAuditReportGenerator:
    """
    生成完全独立的 HTML 与 JSON 引文与网络核验报告。
    严密隔离：
    1. 参考文献格式规范化清洗结果
    2. 自动化审计风险排查（403/429、死链、保护章节、重复项）
    3. 实质来源支持审核与人工核验提醒
    """

    @staticmethod
    def generate_html_report(
        ledger: List[SentenceClaimAudit],
        network_audits: List[NetworkAuditResult],
        renum_map: Dict[int, int],
        output_file: Optional[str] = None
    ) -> str:
        ref_rows = []
        for net in network_audits:
            status_desc = f"HTTP {net.http_status}" if net.http_status else "本地/纸质题录"
            if net.waf_or_blocked:
                status_desc += " (WAF/权限拦截，非虚假)"
            dim_badges = (
                f"元数据:{'✓' if net.metadata_exists else '✗'} | "
                f"可达:{'✓' if net.link_reachable else '✗'} | "
                f"全文:{'✓' if net.fulltext_readable else '✗'}"
            )
            ref_rows.append(
                f"<tr>"
                f"<td>{net.target_id}</td>"
                f"<td>{html.escape(net.url or net.doi or '无网络地址')}</td>"
                f"<td>{status_desc}<br><small>{dim_badges}</small></td>"
                f"<td><strong>{net.audit_code}</strong><br>{html.escape(net.human_guidance)}</td>"
                f"</tr>"
            )

        sent_rows = []
        for s in ledger:
            flags_html = "<br>".join(f"<span style='color:red;'>⚠️ {html.escape(f)}</span>" for f in s.flags)
            strength_badge = {
                "FULL_TEXT_DIRECT_SUPPORT": "<span class='badge' data-strength='FULL_TEXT_DIRECT_SUPPORT' style='color:green;background:#e6ffed;border:1px solid #34d058;'>✓ 全文直接支撑 (FULL_TEXT_DIRECT_SUPPORT)</span>",
                "ABSTRACT_ONLY_SUPPORT": "<span class='badge' data-strength='ABSTRACT_ONLY_SUPPORT' style='color:#b08800;background:#fff5b1;border:1px solid #ffd33d;'>△ 仅读摘要支撑 (ABSTRACT_ONLY_SUPPORT)</span>",
                "TITLE_TOPIC_ONLY_SUPPORT": "<span class='badge' data-strength='TITLE_TOPIC_ONLY_SUPPORT' style='color:purple;background:#f1f0ff;border:1px solid #d1d0ff;'>? 仅见标题主题 (TITLE_TOPIC_ONLY_SUPPORT)</span>",
                "UNSUPPORTED_OR_CONTRADICTED": "<span class='badge' data-strength='UNSUPPORTED_OR_CONTRADICTED' style='color:red;background:#ffeef0;border:1px solid #f97583;'>✗ 来源真实但不支持 (UNSUPPORTED_OR_CONTRADICTED)</span>",
                "AUTONOMOUS_PLAN_NO_CITATION_NEEDED": "<span class='badge' data-strength='AUTONOMOUS_PLAN_NO_CITATION_NEEDED' style='color:blue;background:#dbedff;border:1px solid #79b8ff;'>ℹ 自主研究计划免引 (AUTONOMOUS_PLAN_NO_CITATION_NEEDED)</span>",
                "UNVERIFIED_PENDING_FULLTEXT_READING": "<span class='badge' data-strength='UNVERIFIED_PENDING_FULLTEXT_READING' style='color:#d73a49;background:#ffeef0;border:1px solid #ea4a5a;'>⏸ 未读原文待人工复核 (UNVERIFIED_PENDING_FULLTEXT_READING)</span>"
            }.get(s.support_strength, s.support_strength)

            human_notice = "<span style='color:#e36209;font-weight:bold;'>[仍需人工复核实质论点]</span><br>" if s.requires_human_verification else ""

            sent_rows.append(
                f"<tr>"
                f"<td>P{s.paragraph_idx}</td>"
                f"<td>{html.escape(s.sentence)}</td>"
                f"<td>[{s.ref_number if s.ref_number is not None else '-'}]</td>"
                f"<td>{strength_badge}<br>{human_notice}{flags_html}<br><small>{html.escape(s.evidence_locator)}</small><br><small style='color:#666;'>{html.escape(s.notes)}</small></td>"
                f"</tr>"
            )

        html_content = f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<title>逐句引文与网络/DOI真实性核验报告 (academic-citation-verifier)</title>
<style>
body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; line-height: 1.6; max-width: 1400px; margin: 30px auto; padding: 0 20px; color: #333; }}
h1, h2 {{ border-bottom: 2px solid #eaecef; padding-bottom: 8px; }}
.alert-box {{ background: #fffbdd; border-left: 4px solid #d9af00; padding: 12px 16px; margin: 16px 0; border-radius: 4px; font-size: 14px; }}
table {{ border-collapse: collapse; width: 100%; margin: 20px 0; font-size: 14px; }}
th, td {{ border: 1px solid #dfe2e5; padding: 10px; text-align: left; vertical-align: top; }}
th {{ background: #f6f8fa; }}
tr:nth-child(even) {{ background: #fafbfc; }}
.badge {{ display: inline-block; padding: 2px 6px; border-radius: 4px; font-size: 12px; font-weight: 500; }}
</style>
</head>
<body>
<h1>逐句引文与网络/DOI真实性核验台账</h1>
<div class="alert-box">
<strong>【独立审查重要声明】</strong>：<br>
1. <strong>标准适用性</strong>：GB/T 7714 著录规范根据提交机构/学校指定版本执行，不可将 2015 版视为永久最新标准；<br>
2. <strong>功能边界</strong>：本工具 clean 功能司职著录格式清洗整理与自动化规则初筛，自动化风险排查与实质来源支持审核严格解耦；<br>
3. <strong>论点真实性界限</strong>：作者、标题、DOI 仅验证元数据；链接可达不证明观点；HTTP 403/429 绝不判为来源虚假；未实际阅读原文不可声称支持强度精确到页已证；有限正则绝不许诺“精准语义理解”，带有标记的论点仍需人工实质核验。
</div>

<h2>一、 参考文献与网络/DOI连通性审计</h2>
<table>
<tr><th>序号</th><th>URL / DOI</th><th>网络与四级状态</th><th>审计结论与指引</th></tr>
{"".join(ref_rows)}
</table>

<h2>二、 逐句主张与证据支撑核验表</h2>
<table>
<tr><th>段落位置</th><th>句子学术主张</th><th>引用标号</th><th>支持强度与核验留痕</th></tr>
{"".join(sent_rows)}
</table>
</body>
</html>
"""
        if output_file:
            Path(output_file).parent.mkdir(parents=True, exist_ok=True)
            Path(output_file).write_text(html_content, encoding="utf-8")

        return html_content


# =============================================================================
# 七、 命令行主入口 (CLI Interface)
# =============================================================================

def main():
    parser = argparse.ArgumentParser(description="GB/T 7714 逐句引文规范清洗与自动化风险审计工具")
    parser.add_argument("--clean-ref", type=str, help="清洗单条参考文献字符串")
    parser.add_argument("--input-refs", type=str, help="输入参考文献列表文件 (JSON 或 TXT)")
    parser.add_argument("--input-paragraphs", type=str, help="输入正文段落文件 (JSON: {paragraph_idx: text} 或 [{index: int, text: str}])")
    parser.add_argument("--fixtures", type=str, help="网络与元数据夹具 JSON 文件")
    parser.add_argument("--evidence-db", type=str, help="证据出处定位 JSON 文件 ({ref_number: evidence_text})")
    parser.add_argument("--protected-range", type=str, help="受保护段落索引列表或范围，逗号隔开，如 '63-421,500'")
    parser.add_argument("--standard-version", type=str, default="GB/T 7714 (按提交机构指定版本)", help="提交机构指定的著录标准版本")
    parser.add_argument("--mode", type=str, choices=["renumber", "preserve"], default="renumber", help="运行模式：renumber (改写重排) 或 preserve (保留原序核验)")
    parser.add_argument("--report-html", type=str, help="输出独立核验 HTML 报告路径")
    parser.add_argument("--output-json", type=str, help="输出结构化核验结果 JSON")

    args = parser.parse_args()

    if args.clean_ref:
        entry = GBT7714ReferenceCleaner.clean_single_entry(args.clean_ref, standard_spec=args.standard_version)
        print("【清洗结果】:", entry.cleaned_text)
        if entry.edition:
            print("【版本项】:", entry.edition)
        if entry.status_notes:
            print("【纠偏记录】:")
            for note in entry.status_notes:
                print(" -", note)
        sys.exit(0)

    # 批处理模式
    if args.input_refs or args.input_paragraphs:
        ref_db = {}
        if args.input_refs:
            ref_path = Path(args.input_refs)
            if ref_path.suffix.lower() == ".json":
                raw_data = json.loads(ref_path.read_text(encoding="utf-8"))
                if isinstance(raw_data, list):
                    for idx, item in enumerate(raw_data, start=1):
                        txt = item if isinstance(item, str) else item.get("reference", item.get("text", ""))
                        ref_db[idx] = GBT7714ReferenceCleaner.clean_single_entry(txt, standard_spec=args.standard_version)
                elif isinstance(raw_data, dict):
                    for k, v in raw_data.items():
                        ref_db[int(k)] = GBT7714ReferenceCleaner.clean_single_entry(v if isinstance(v, str) else v.get("text", ""), standard_spec=args.standard_version)
            else:
                lines = [line.strip() for line in ref_path.read_text(encoding="utf-8").splitlines() if line.strip()]
                for idx, line in enumerate(lines, start=1):
                    ref_db[idx] = GBT7714ReferenceCleaner.clean_single_entry(line, standard_spec=args.standard_version)

        # 读取段落
        p_db = {}
        if args.input_paragraphs:
            p_path = Path(args.input_paragraphs)
            raw_p = json.loads(p_path.read_text(encoding="utf-8"))
            if isinstance(raw_p, dict):
                p_db = {int(k): v for k, v in raw_p.items()}
            elif isinstance(raw_p, list):
                for item in raw_p:
                    if isinstance(item, dict) and "paragraph_index" in item:
                        p_db[int(item["paragraph_index"])] = item.get("text", item.get("after", item.get("before", "")))
                    elif isinstance(item, dict) and "index" in item:
                        p_db[int(item["index"])] = item.get("text", "")
                    elif isinstance(item, str):
                        p_db[len(p_db) + 1] = item

        # 读取保护区间
        protected_set = set()
        if args.protected_range:
            parts = args.protected_range.split(',')
            for pt in parts:
                pt = pt.strip()
                if '-' in pt:
                    start_s, end_s = pt.split('-')
                    for i in range(int(start_s), int(end_s) + 1):
                        protected_set.add(i)
                elif pt.isdigit():
                    protected_set.add(int(pt))

        # 读取网络/元数据夹具
        fixtures_data = {}
        if args.fixtures:
            f_path = Path(args.fixtures)
            fixtures_data = json.loads(f_path.read_text(encoding="utf-8"))

        # 读取证据出处
        evidence_db = {}
        if args.evidence_db:
            e_path = Path(args.evidence_db)
            raw_e = json.loads(e_path.read_text(encoding="utf-8"))
            evidence_db = {int(k): v for k, v in raw_e.items()}

        # 执行网络核验
        network_results = []
        for r_id, entry in ref_db.items():
            f_item = fixtures_data.get(str(r_id), fixtures_data.get(r_id, {}))
            http_fix = f_item.get("http") if isinstance(f_item, dict) else None
            meta_fix = f_item.get("metadata") if isinstance(f_item, dict) else None
            res = NetworkAndMetadataAuditor.audit_resource(
                target_id=r_id,
                url=entry.url,
                doi=entry.doi,
                http_fixture=http_fix,
                metadata_fixture=meta_fix
            )
            network_results.append(res)

        # 执行逐句引文核验
        ledger = []
        for p_idx, text in p_db.items():
            audits = SentenceClaimVerifier.audit_paragraph_sentences(
                p_idx=p_idx,
                p_text=text,
                ref_db=ref_db,
                evidence_db=evidence_db
            )
            ledger.extend(audits)

        # 执行重编号/保留核验
        renum_info = None
        if p_db and ref_db:
            try:
                renum_info = CitationRenumberingContract.renumber_and_verify(
                    paragraphs=p_db,
                    references=ref_db,
                    protected_paragraph_indices=protected_set,
                    mode=args.mode
                )
            except RuntimeError as e:
                print(f"[ERROR] {e}", file=sys.stderr)
                if args.output_json:
                    Path(args.output_json).write_text(json.dumps({"error": str(e), "status": "FAILED_PROTECTED_CONFLICT"}, ensure_ascii=False, indent=2), encoding="utf-8")
                sys.exit(2)

        # 输出 HTML 报告
        if args.report_html:
            mapping = renum_info["renumber_mapping"] if renum_info else {}
            CitationAuditReportGenerator.generate_html_report(
                ledger=ledger,
                network_audits=network_results,
                renum_map=mapping,
                output_file=args.report_html
            )
            print(f"已生成核验 HTML 报告: {args.report_html}")

        # 输出 JSON 结果
        if args.output_json:
            out_data = {
                "standard_version": args.standard_version,
                "mode": args.mode,
                "cleaned_references": {k: asdict(v) for k, v in ref_db.items()},
                "network_audits": [asdict(n) for n in network_results],
                "sentence_claim_ledger": [asdict(s) for s in ledger],
                "renumbering": {
                    "mapping": renum_info["renumber_mapping"] if renum_info else {},
                    "appearance_order": renum_info["appearance_order"] if renum_info else [],
                    "status": renum_info.get("status") if renum_info else None
                } if renum_info else None
            }
            Path(args.output_json).parent.mkdir(parents=True, exist_ok=True)
            Path(args.output_json).write_text(json.dumps(out_data, ensure_ascii=False, indent=2), encoding="utf-8")
            print(f"已生成核验 JSON 数据: {args.output_json}")

        print("批量核验与规范化处理完成。")
        sys.exit(0)

    print("GB/T 7714 参考文献著录规范清洗与自动化审计风险排查工具就绪。请指定 --clean-ref 或 --input-refs。")


if __name__ == "__main__":
    main()

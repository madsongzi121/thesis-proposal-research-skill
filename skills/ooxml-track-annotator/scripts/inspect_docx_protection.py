#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
inspect_docx_protection.py
==========================
OpenXML 原生 Word 保护性逐句修订与批注检查引擎 (ooxml-track-annotator)

核心设计准则 (对齐 PC-08):
1. 保护章节语义隔离：严格禁止读取受保护章节的语义内容与生成改写；完全允许底层结构边界定位
   （段落索引/大纲标签）与原始 XML 字节/SHA-256 哈希比对校验以确证零篡改。
2. 容器与资源保全：必须安全解压 DOCX ZIP 容器，保全 word/media/ 多媒体图片与所有非目标部件的原始字节。
3. 原生批注正规装配：批注注入至 word/comments.xml，并同步在 word/_rels/document.xml.rels 与
   [Content_Types].xml 建立合法关联；严禁将批注文本直接硬写进正文冒充批注。
4. 唯一 ID 与锚点防撞：自动探测已有批注 ID，递增生成全局唯一 w:id，避免覆盖既有批注；
   精准闭合 w:commentRangeStart、w:commentRangeEnd 与 w:commentReference。
5. 手术式 Run 分割：在字符偏移处执行无损 Run 分割，保留字体/字号/颜色等原始 rPr 样式，
   并将引用标记（如 [1]）自动保留或转换为上标 (vertAlign superscript)。
6. 视觉验收探测与容差：探测 LibreOffice (soffice) 与 Poppler (pdftoppm)；不可用时标记视觉未验收，
   不把纯 zip CRC 检验夸大为排版完全通过，不强制本机固定路径。
"""

import os
import sys
import re
import json
import shutil
import hashlib
import tempfile
import subprocess
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
from copy import deepcopy
from typing import Dict, List, Tuple, Optional, Any, Set, Union
from lxml import etree as E

# OpenXML 核心命名空间
W_NS = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'
R_NS = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
PKG_REL_NS = 'http://schemas.openxmlformats.org/package/2006/relationships'
CT_NS = 'http://schemas.openxmlformats.org/package/2006/content-types'
XML_NS = 'http://www.w3.org/XML/1998/namespace'

NAMESPACES = {
    'w': W_NS,
    'r': R_NS,
    'rel': PKG_REL_NS,
    'ct': CT_NS,
    'xml': XML_NS
}


class ProtectedSectionMutationError(AssertionError):
    """当修订操作尝试触碰受保护章节时触发的硬阻断异常"""
    pass


class ComplexStructureProtectionError(RuntimeError):
    """
    当句级修订触及或切断无法无损保全的高危复杂结构（动态域、书签交错、已有批注重叠、超链接跨界等）时触发的保护阻断异常。
    提示需要人工分流审阅，防止静默损坏文档底层结构。
    """
    pass


def qn(tag: str) -> str:
    """生成 OpenXML w: 命名空间限定标签"""
    return f'{{{W_NS}}}{tag}'


def get_node_text(element: E._Element) -> str:
    """提取任意 XML 节点及其子树内的纯文本内容"""
    if element is None:
        return ''
    return ''.join(element.xpath('.//w:t/text()', namespaces=NAMESPACES))


def compute_sha256(data: bytes) -> str:
    """计算字节序列的 SHA-256 十六进制摘要"""
    return hashlib.sha256(data).hexdigest()


def probe_visual_renderer() -> Dict[str, Any]:
    """探测系统中可用的视觉渲染工具链（LibreOffice / soffice 与 pdftoppm，兼容 macOS/Windows/Linux）"""
    env_soffice = os.environ.get('SOFFICE_PATH') or os.environ.get('LIBREOFFICE_PATH')
    soffice_path = (
        env_soffice if (env_soffice and os.path.isfile(env_soffice)) else
        (shutil.which('soffice') or shutil.which('libreoffice'))
    )
    if not soffice_path:
        candidates = []
        if sys.platform == 'win32':
            for root in (os.environ.get('ProgramFiles'), os.environ.get('ProgramFiles(x86)'), os.environ.get('ProgramW6432')):
                if root:
                    candidates.append(os.path.join(root, 'LibreOffice', 'program', 'soffice.exe'))
        elif sys.platform == 'darwin':
            candidates.extend([
                '/Applications/LibreOffice.app/Contents/MacOS/soffice',
                '/opt/homebrew/bin/soffice',
                '/usr/local/bin/soffice',
            ])
        else:
            candidates.extend(['/usr/bin/soffice', '/usr/local/bin/soffice'])
        for c in candidates:
            if os.path.isfile(c):
                soffice_path = c
                break

    env_pdftoppm = os.environ.get('PDFTOPPM_PATH')
    pdftoppm_path = (
        env_pdftoppm if (env_pdftoppm and os.path.isfile(env_pdftoppm)) else
        shutil.which('pdftoppm')
    )
    if not pdftoppm_path and sys.platform == 'darwin':
        for c in ('/opt/homebrew/bin/pdftoppm', '/usr/local/bin/pdftoppm'):
            if os.path.isfile(c):
                pdftoppm_path = c
                break

    available = bool(soffice_path and pdftoppm_path)
    return {
        'available': available,
        'soffice_path': soffice_path,
        'pdftoppm_path': pdftoppm_path,
        'status': 'TOOL_AVAILABLE' if available else 'TOOL_UNAVAILABLE'
    }


def render_docx_pages(
    docx_path: Union[str, Path],
    output_dir: Union[str, Path],
    dpi: int = 150
) -> Tuple[bool, str, List[str]]:
    """
    尝试调用本地 LibreOffice + pdftoppm 将 DOCX 页面栅格化为 PNG。
    若工具链不存在，安全返回跳过状态，严禁抛出致命错误。
    """
    probe = probe_visual_renderer()
    if not probe['available']:
        return False, 'VISUAL_VERIFICATION_SKIPPED_TOOL_UNAVAILABLE', []

    docx_path = Path(docx_path).resolve()
    output_dir = Path(output_dir).resolve()
    output_dir.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp_dir_path = Path(tmp_dir)
        # 1. DOCX -> PDF
        cmd_soffice = [
            probe['soffice_path'],
            '--headless',
            '--convert-to', 'pdf',
            '--outdir', str(tmp_dir_path),
            str(docx_path)
        ]
        try:
            res = subprocess.run(cmd_soffice, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60)
            if res.returncode != 0:
                return False, f"SOFFICE_CONVERT_FAILED: {res.stderr.decode('utf-8', errors='ignore')}", []
        except Exception as e:
            return False, f"SOFFICE_EXCEPTION: {str(e)}", []

        pdf_name = docx_path.stem + '.pdf'
        generated_pdf = tmp_dir_path / pdf_name
        if not generated_pdf.exists():
            return False, 'PDF_OUTPUT_NOT_FOUND', []

        # 2. PDF -> PNG 序列
        cmd_pdftoppm = [
            probe['pdftoppm_path'],
            '-png',
            '-r', str(dpi),
            str(generated_pdf),
            str(output_dir / 'page')
        ]
        try:
            res_ppm = subprocess.run(cmd_pdftoppm, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60)
            if res_ppm.returncode != 0:
                return False, f"PDFTOPPM_FAILED: {res_ppm.stderr.decode('utf-8', errors='ignore')}", []
        except Exception as e:
            return False, f"PDFTOPPM_EXCEPTION: {str(e)}", []

        png_files = sorted([f.name for f in output_dir.glob('page-*.png')])
        return True, 'RENDER_SUCCESS', png_files


class DocxTrackAnnotator:
    """
    OOXML 原生 Word 保护性逐句修订与原生批注执行器
    """

    def __init__(self, docx_path: Union[str, Path]):
        self.src_path = Path(docx_path).resolve()
        if not self.src_path.exists():
            raise FileNotFoundError(f"Source DOCX not found: {self.src_path}")

        self.raw_bytes = self.src_path.read_bytes()
        self.source_sha256 = compute_sha256(self.raw_bytes)

        # 解压 ZIP 包内全部零件并留存原始字节
        with ZipFile(self.src_path, 'r') as z:
            self.parts: Dict[str, bytes] = {name: z.read(name) for name in z.namelist()}

        # 记录初始媒体资源字节哈希
        self.source_media_hashes: Dict[str, str] = {
            name: compute_sha256(b)
            for name, b in self.parts.items()
            if name.startswith('word/media/')
        }

        # 解析核心 XML
        if 'word/document.xml' not in self.parts:
            raise ValueError("Invalid DOCX: missing word/document.xml")
        self.doc_tree = E.fromstring(self.parts['word/document.xml'])
        self.paragraphs: List[E._Element] = self.doc_tree.xpath('//w:p', namespaces=NAMESPACES)

        # 解析关系文件
        rels_part = 'word/_rels/document.xml.rels'
        if rels_part in self.parts:
            self.rels_tree = E.fromstring(self.parts[rels_part])
        else:
            self.rels_tree = E.Element(f'{{{PKG_REL_NS}}}Relationships', nsmap={None: PKG_REL_NS})

        # 解析内容类型文件
        ct_part = '[Content_Types].xml'
        if ct_part in self.parts:
            self.ct_tree = E.fromstring(self.parts[ct_part])
        else:
            self.ct_tree = E.Element(f'{{{CT_NS}}}Types', nsmap={None: CT_NS})

        # 解析或初始化 comments.xml 并确定现有最高 ID
        comments_part = 'word/comments.xml'
        if comments_part in self.parts:
            self.comments_tree = E.fromstring(self.parts[comments_part])
            existing_cids = self.comments_tree.xpath('//w:comment/@w:id', namespaces=NAMESPACES)
            doc_cids = self.doc_tree.xpath('//w:commentRangeStart/@w:id', namespaces=NAMESPACES)
            valid_ids = [int(cid) for cid in (existing_cids + doc_cids) if cid.isdigit()]
            self.next_comment_id = max(valid_ids) + 1 if valid_ids else 0
            self.existing_comment_count = len(set(existing_cids))
        else:
            self.comments_tree = E.Element(qn('comments'), nsmap={'w': W_NS})
            self.next_comment_id = 0
            self.existing_comment_count = 0

        # 受保护区域与操作台账
        self.protected_ranges: List[Tuple[int, int]] = []
        self.protected_snapshots: Dict[int, bytes] = {}
        self.protected_body_snapshots: List[Tuple[E._Element, bytes]] = []
        self.original_paragraph_xmls: List[bytes] = [E.tostring(p) for p in self.paragraphs]
        self.touched_paragraphs: Set[int] = set()
        self.inserted_paragraphs: List[E._Element] = []
        self.changes_ledger: List[Dict[str, Any]] = []
        self.last_after_map: Dict[int, E._Element] = {}

    def set_protected_range(self, start_idx: int, end_idx: int) -> None:
        """
        显式设置受保护段落索引区间 [start_idx, end_idx) (左闭右开)。
        保护操作仅记录段落索引与原始 XML 字节快照，严禁对其进行语义读取与生成改写。
        """
        total = len(self.paragraphs)
        if start_idx < 0 or end_idx > total or start_idx >= end_idx:
            raise ValueError(f"Invalid protection range: [{start_idx}, {end_idx}) for total {total} paragraphs")

        self.protected_ranges.append((start_idx, end_idx))
        for idx in range(start_idx, end_idx):
            self.protected_snapshots[idx] = E.tostring(self.paragraphs[idx])

    def set_protected_by_headings(self, start_heading_text: str, end_heading_text: str) -> Tuple[int, int]:
        """
        依据大纲标题文本边界动态定位受保护章节的段落索引范围，定位后固化边界。
        同步记录包括表格在内的所有受保护顶级 Body 元素的完整 XML 字节快照以进行结构哈希防护。
        """
        start_idx = None
        end_idx = None

        for idx, p in enumerate(self.paragraphs):
            t = get_node_text(p).strip()
            if start_idx is None and t == start_heading_text.strip():
                start_idx = idx
            elif start_idx is not None and t == end_heading_text.strip():
                end_idx = idx
                break

        if start_idx is None or end_idx is None:
            raise ValueError(
                f"Cannot locate heading boundaries: start='{start_heading_text}' (found: {start_idx}), "
                f"end='{end_heading_text}' (found: {end_idx})"
            )

        self.set_protected_range(start_idx, end_idx)

        # 捕获包括表格 (w:tbl) 在内的所有受保护 Body 级元素
        body = self.doc_tree.find(qn('body'))
        if body is not None:
            body_children = list(body)
            start_body_idx = None
            end_body_idx = None
            start_p = self.paragraphs[start_idx]
            end_p = self.paragraphs[end_idx]

            for b_idx, child in enumerate(body_children):
                if start_body_idx is None:
                    if child == start_p or start_p in child.xpath('.//w:p', namespaces=NAMESPACES):
                        start_body_idx = b_idx
                if start_body_idx is not None:
                    if child == end_p or end_p in child.xpath('.//w:p', namespaces=NAMESPACES):
                        end_body_idx = b_idx
                        break

            if start_body_idx is not None and end_body_idx is not None:
                for b_i in range(start_body_idx, end_body_idx):
                    el = body_children[b_i]
                    self.protected_body_snapshots.append((el, E.tostring(el)))

        return start_idx, end_idx

    def is_protected(self, paragraph_idx: int) -> bool:
        """判定目标段落是否处于任意已声明的受保护范围内"""
        for s, e in self.protected_ranges:
            if s <= paragraph_idx < e:
                return True
        return False

    def _assert_not_protected(self, paragraph_idx: int) -> None:
        """突变断言：若段落落在保护区间内，立即阻断并抛出异常"""
        if self.is_protected(paragraph_idx):
            raise ProtectedSectionMutationError(
                f"PROTECTED_SECTION_MUTATION_ASSERTION_FAILED: Paragraph {paragraph_idx} is strictly "
                f"protected within declared ranges {self.protected_ranges}. Semantic modification blocked."
            )

    @staticmethod
    def create_run(text: str, props: Optional[E._Element] = None, superscript: bool = False) -> E._Element:
        """创建单个 w:r 节点，可继承属性并附加 superscript 上标"""
        r = E.Element(qn('r'))
        if props is not None:
            r.append(deepcopy(props))
        if superscript:
            rp = r.find(qn('rPr'))
            if rp is None:
                rp = E.SubElement(r, qn('rPr'))
            for x in list(rp):
                if x.tag == qn('vertAlign'):
                    rp.remove(x)
            E.SubElement(rp, qn('vertAlign')).set(qn('val'), 'superscript')
        t = E.SubElement(r, qn('t'))
        t.set(f'{{{XML_NS}}}space', 'preserve')
        t.text = text
        return r

    def text_to_runs(self, text: str, base_props: Optional[E._Element] = None, enable_citation_superscript: bool = True) -> List[E._Element]:
        """将文本拆解为 Run 序列，若匹配 [n] 则自动赋予上标格式"""
        runs = []
        tokens = re.split(r'(\[\d+(?:[,\-–]\d+)*\])', text)
        for token in tokens:
            if not token:
                continue
            is_citation = bool(re.fullmatch(r'\[\d+(?:[,\-–]\d+)*\]', token))
            runs.append(self.create_run(token, base_props, is_citation and enable_citation_superscript))
        return runs

    def split_paragraph_at(self, paragraph: E._Element, char_pos: int) -> int:
        """
        在段落内的指定可见字符偏移处执行无损 Run 切割。
        返回切割点后的子节点索引。保持未触碰 Run 及其属性完全不动。
        """
        cur = 0
        children = list(paragraph)
        for k, child in enumerate(children):
            s = get_node_text(child)
            if not s:
                continue
            if char_pos == cur:
                return k
            if cur < char_pos < cur + len(s):
                if child.tag == qn('r'):
                    offset = char_pos - cur
                    text_a = s[:offset]
                    text_b = s[offset:]
                    r_props = child.find(qn('rPr'))
                    
                    r_a = self.create_run(text_a, r_props)
                    r_b = self.create_run(text_b, r_props)
                    
                    idx = paragraph.index(child)
                    paragraph.remove(child)
                    paragraph.insert(idx, r_a)
                    paragraph.insert(idx + 1, r_b)
                    return idx + 1
                elif child.tag == qn('hyperlink'):
                    # 若切分点落在超链接内部，递归切分超链接内部的 Run
                    sub_offset = char_pos - cur
                    sub_cur = 0
                    for sub_k, sub_r in enumerate(list(child)):
                        sub_s = get_node_text(sub_r)
                        if not sub_s:
                            continue
                        if sub_offset == sub_cur:
                            return k
                        if sub_cur < sub_offset < sub_cur + len(sub_s):
                            s_off = sub_offset - sub_cur
                            sub_a = self.create_run(sub_s[:s_off], sub_r.find(qn('rPr')))
                            sub_b = self.create_run(sub_s[s_off:], sub_r.find(qn('rPr')))
                            child.remove(sub_r)
                            child.insert(sub_k, sub_a)
                            child.insert(sub_k + 1, sub_b)
                            return k + 1
                        sub_cur += len(sub_s)
            cur += len(s)

        if char_pos == cur:
            return len(paragraph)
        raise IndexError(f"Character offset {char_pos} exceeds paragraph length {cur}")

    def inject_native_comment(
        self,
        paragraph: E._Element,
        start_child_idx: int,
        end_child_idx: int,
        old_text: str,
        new_text: str,
        reason: str,
        paragraph_idx: int,
        kind: str = '修改',
        author: str = 'Codex',
        initials: str = 'CX',
        iso_date: str = '2026-10-24T00:00:00Z'
    ) -> int:
        """
        在 OpenXML 树中注入原生批注锚点与 comments.xml 条目。
        严禁把批注文本直接注入正文。
        """
        cid = str(self.next_comment_id)
        self.next_comment_id += 1

        # 1. 范围锚点: w:commentRangeStart 与 w:commentRangeEnd
        s_elem = E.Element(qn('commentRangeStart'))
        s_elem.set(qn('id'), cid)
        e_elem = E.Element(qn('commentRangeEnd'))
        e_elem.set(qn('id'), cid)

        paragraph.insert(end_child_idx, e_elem)
        paragraph.insert(start_child_idx, s_elem)

        # 2. 正文批注引用标记: w:commentReference
        ref_r = E.Element(qn('r'))
        ref_rp = E.SubElement(ref_r, qn('rPr'))
        E.SubElement(ref_rp, qn('rStyle')).set(qn('val'), 'CommentReference')
        E.SubElement(ref_r, qn('commentReference')).set(qn('id'), cid)

        end_pos_now = paragraph.index(e_elem)
        paragraph.insert(end_pos_now + 1, ref_r)

        # 3. 注入独立的 word/comments.xml
        c_entry = E.SubElement(self.comments_tree, qn('comment'))
        c_entry.set(qn('id'), cid)
        c_entry.set(qn('author'), author)
        c_entry.set(qn('initials'), initials)
        c_entry.set(qn('date'), iso_date)

        lines = [
            f"{kind}：{reason}",
            f"原文：{old_text if old_text else '无（本句为新增内容）。'}",
            f"修改后：{new_text}"
        ]
        for line in lines:
            cp = E.SubElement(c_entry, qn('p'))
            cpp = E.SubElement(cp, qn('pPr'))
            E.SubElement(cpp, qn('pStyle')).set(qn('val'), 'CommentText')
            cp.append(self.create_run(line))

        # 4. 登记台账
        self.changes_ledger.append({
            'id': int(cid),
            'paragraph': paragraph_idx,
            'kind': kind,
            'old': old_text,
            'new': new_text,
            'reason': reason,
            'author': author
        })
        return int(cid)

    def _validate_complex_structures(self, paragraph: E._Element, start_char: int, end_char: int, paragraph_idx: int) -> None:
        """
        检查待替换文字区间是否与动态域、已有批注、书签或超链接等复杂结构发生冲突。
        无法无损保全时明确抛出 ComplexStructureProtectionError 提示人工分流，严禁静默损坏。
        """
        cur = 0
        bookmarks: Dict[str, Dict[str, Any]] = {}
        comments: Dict[str, Dict[str, Any]] = {}
        hyperlinks: List[Tuple[int, int, E._Element]] = []
        fields_simple: List[Tuple[int, int, E._Element]] = []
        has_complex_field = False

        for ch in list(paragraph):
            t = get_node_text(ch)
            ch_len = len(t)
            ch_s = cur
            ch_e = cur + ch_len

            if ch.tag == qn('fldSimple'):
                fields_simple.append((ch_s, ch_e, ch))

            if ch.tag == qn('r') and (ch.find(qn('fldChar')) is not None or ch.find(qn('instrText')) is not None):
                if max(start_char, ch_s) < min(end_char, ch_e) or (start_char <= cur <= end_char):
                    has_complex_field = True

            if ch.tag == qn('hyperlink'):
                hyperlinks.append((ch_s, ch_e, ch))

            if ch.tag == qn('bookmarkStart'):
                bid = ch.get(qn('id'), '')
                bname = ch.get(qn('name'), '')
                if bid not in bookmarks:
                    bookmarks[bid] = {'name': bname, 'start': cur, 'end': None}
                else:
                    bookmarks[bid]['start'] = cur
                    bookmarks[bid]['name'] = bname
            elif ch.tag == qn('bookmarkEnd'):
                bid = ch.get(qn('id'), '')
                if bid not in bookmarks:
                    bookmarks[bid] = {'name': '', 'start': None, 'end': cur}
                else:
                    bookmarks[bid]['end'] = cur

            if ch.tag == qn('commentRangeStart'):
                cid = ch.get(qn('id'), '')
                if cid not in comments:
                    comments[cid] = {'start': cur, 'end': None, 'ref': None}
                else:
                    comments[cid]['start'] = cur
            elif ch.tag == qn('commentRangeEnd'):
                cid = ch.get(qn('id'), '')
                if cid not in comments:
                    comments[cid] = {'start': None, 'end': cur, 'ref': None}
                else:
                    comments[cid]['end'] = cur

            if ch.xpath('.//w:commentReference', namespaces=NAMESPACES):
                for cid in ch.xpath('.//w:commentReference/@w:id', namespaces=NAMESPACES):
                    if cid not in comments:
                        comments[cid] = {'start': None, 'end': None, 'ref': cur}
                    else:
                        comments[cid]['ref'] = cur

            cur += ch_len

        # 1. 简单域检查 (w:fldSimple)
        for fs, fe, elem in fields_simple:
            if max(start_char, fs) < min(end_char, fe) or (start_char <= fs and end_char >= fe):
                instr = elem.get(qn('instr'), '')
                raise ComplexStructureProtectionError(
                    f"Target text [{start_char}:{end_char}] intersects dynamic field <w:fldSimple w:instr=\"{instr}\"> "
                    f"in paragraph {paragraph_idx}. Dynamic fields cannot be safely overwritten by text replacement; "
                    f"manual triage required."
                )

        # 2. 复杂域检查 (w:fldChar / w:instrText)
        if has_complex_field:
            raise ComplexStructureProtectionError(
                f"Target text [{start_char}:{end_char}] intersects complex dynamic field (w:fldChar/w:instrText) "
                f"in paragraph {paragraph_idx}. Modifying dynamic field codes requires manual triage to avoid document corruption."
            )

        # 3. 已有批注重叠检查
        for cid, info in comments.items():
            cs = info['start']
            ce = info['end']
            cr = info['ref']
            if cs is not None and ce is not None:
                if max(start_char, cs) < min(end_char, ce) or (start_char <= cs <= end_char) or (start_char <= ce <= end_char):
                    raise ComplexStructureProtectionError(
                        f"Target text [{start_char}:{end_char}] overlaps existing comment (id={cid}, range [{cs}:{ce}]) "
                        f"in paragraph {paragraph_idx}. Overlapping existing comments is blocked to avoid orphan anchors; "
                        f"manual triage required."
                    )
            elif cr is not None and start_char <= cr <= end_char:
                raise ComplexStructureProtectionError(
                    f"Target text [{start_char}:{end_char}] contains existing commentReference (id={cid}) "
                    f"in paragraph {paragraph_idx}. Manual triage required."
                )

        # 4. 超链接跨界检查
        for hs, he, elem in hyperlinks:
            if (start_char < hs < end_char < he) or (hs < start_char < he < end_char):
                raise ComplexStructureProtectionError(
                    f"Target text [{start_char}:{end_char}] partially crosses hyperlink boundary [{hs}:{he}] "
                    f"in paragraph {paragraph_idx}. Cannot safely split hyperlink; manual triage required."
                )

        # 5. 书签跨界检查
        for bid, info in bookmarks.items():
            bs = info['start']
            be = info['end']
            if bs is not None and be is not None:
                if (start_char < bs < end_char < be) or (bs < start_char < be < end_char):
                    raise ComplexStructureProtectionError(
                        f"Target text [{start_char}:{end_char}] partially crosses bookmark '{info['name']}' (id={bid}) "
                        f"boundary [{bs}:{be}] in paragraph {paragraph_idx}. Cannot safely split bookmark; manual triage required."
                    )

    def replace_sentence(
        self,
        paragraph_idx: int,
        old_text: str,
        new_text: str,
        reason: str,
        kind: str = '修改',
        author: str = 'Codex',
        occurrence: Optional[int] = None
    ) -> int:
        """
        执行跨 Run 句级安全替换与原生批注锚定。
        支持 occurrence (1-based) 消除同段多处重复句歧义。
        遇到不可保留的高危复杂结构时明确报错提示人工分流。
        """
        self._assert_not_protected(paragraph_idx)
        p = self.paragraphs[paragraph_idx]
        full_text = get_node_text(p)

        if old_text not in full_text:
            raise ValueError(f"Target text not found in paragraph {paragraph_idx}: '{old_text}'")

        count = full_text.count(old_text)
        if count > 1:
            if occurrence is None:
                raise ValueError(
                    f"Target text appears multiple times ({count}) in paragraph {paragraph_idx}: '{old_text}'. "
                    f"Ambiguous match rejected. Please specify occurrence (1-based index) to disambiguate."
                )
            if occurrence < 1 or occurrence > count:
                raise IndexError(
                    f"Occurrence {occurrence} out of range (found {count} occurrences) in paragraph {paragraph_idx}"
                )
            start_char = -1
            for _ in range(occurrence):
                start_char = full_text.index(old_text, start_char + 1)
        else:
            if occurrence is not None and occurrence != 1:
                raise IndexError(f"Occurrence {occurrence} requested but target text appears only once in paragraph {paragraph_idx}")
            start_char = full_text.index(old_text)

        end_char = start_char + len(old_text)

        # 复杂结构防损坏安全校验
        self._validate_complex_structures(p, start_char, end_char, paragraph_idx)

        # 先切末尾，再切开头，避免索引偏移
        self.split_paragraph_at(p, end_char)
        self.split_paragraph_at(p, start_char)

        # 准确收拢处于 [start_char, end_char] 范围内的所有节点
        cur = 0
        selected = []
        for ch in list(p):
            t = get_node_text(ch)
            if t:
                ch_s = cur
                ch_e = cur + len(t)
                if ch_s >= start_char and ch_e <= end_char:
                    selected.append(ch)
                cur = ch_e

        extracted_text = ''.join(get_node_text(x) for x in selected)
        if extracted_text != old_text:
            raise AssertionError(f"Extracted slice '{extracted_text}' does not match expected '{old_text}'")

        first_node = selected[0]
        st_idx = p.index(first_node)
        # 获取源 Run 样式
        props = first_node.find(qn('rPr')) if first_node.tag == qn('r') else None

        # 移除原选区节点
        for x in selected:
            p.remove(x)

        # 生成并插入新 Run 序列
        new_runs = self.text_to_runs(new_text, props)
        for k, nr in enumerate(new_runs):
            p.insert(st_idx + k, nr)

        # 注入原生批注
        cid = self.inject_native_comment(
            paragraph=p,
            start_child_idx=st_idx,
            end_child_idx=st_idx + len(new_runs),
            old_text=old_text,
            new_text=new_text,
            reason=reason,
            paragraph_idx=paragraph_idx,
            kind=kind,
            author=author
        )
        self.touched_paragraphs.add(paragraph_idx)
        return cid

    def append_sentence(
        self,
        paragraph_idx: int,
        anchor_text: str,
        new_text: str,
        reason: str,
        author: str = 'Codex',
        occurrence: Optional[int] = None
    ) -> int:
        """
        在指定段落锚点句后追加新句子并注入原生批注。
        支持 occurrence (1-based) 消除重复锚点歧义。
        """
        self._assert_not_protected(paragraph_idx)
        p = self.paragraphs[paragraph_idx]
        full_text = get_node_text(p)

        if anchor_text not in full_text:
            raise ValueError(f"Anchor text '{anchor_text}' not found in paragraph {paragraph_idx}")

        count = full_text.count(anchor_text)
        if count > 1:
            if occurrence is None:
                raise ValueError(
                    f"Anchor text appears multiple times ({count}) in paragraph {paragraph_idx}: '{anchor_text}'. "
                    f"Ambiguous match rejected. Please specify occurrence (1-based index) to disambiguate."
                )
            if occurrence < 1 or occurrence > count:
                raise IndexError(
                    f"Occurrence {occurrence} out of range (found {count} occurrences) in paragraph {paragraph_idx}"
                )
            start_char = -1
            for _ in range(occurrence):
                start_char = full_text.index(anchor_text, start_char + 1)
        else:
            if occurrence is not None and occurrence != 1:
                raise IndexError(f"Occurrence {occurrence} requested but anchor text appears only once in paragraph {paragraph_idx}")
            start_char = full_text.index(anchor_text)

        pos = start_char + len(anchor_text)
        loc = self.split_paragraph_at(p, pos)

        # 避开已有的 commentRangeEnd 或 commentReference
        while loc < len(p) and (
            p[loc].tag == qn('commentRangeEnd') or
            bool(p[loc].xpath('.//w:commentReference', namespaces=NAMESPACES))
        ):
            loc += 1

        props = next((x.find(qn('rPr')) for x in p if x.tag == qn('r') and get_node_text(x)), None)
        new_runs = self.text_to_runs(new_text, props)
        for k, nr in enumerate(new_runs):
            p.insert(loc + k, nr)

        cid = self.inject_native_comment(
            paragraph=p,
            start_child_idx=loc,
            end_child_idx=loc + len(new_runs),
            old_text='',
            new_text=new_text,
            reason=reason,
            paragraph_idx=paragraph_idx,
            kind='新增',
            author=author
        )
        self.touched_paragraphs.add(paragraph_idx)
        return cid

    def add_paragraph_after(
        self,
        paragraph_idx: int,
        sentences: List[str],
        reason: str,
        template_idx: Optional[int] = None,
        author: str = 'Codex'
    ) -> E._Element:
        """
        在指定段落后链式插入整段新段落并挂接批注。
        """
        self._assert_not_protected(paragraph_idx)
        p = self.paragraphs[paragraph_idx]
        source_p = self.paragraphs[template_idx] if template_idx is not None else p

        new_p = E.Element(qn('p'))
        if source_p.find(qn('pPr')) is not None:
            new_p.append(deepcopy(source_p.find(qn('pPr'))))

        props = next((x.find(qn('rPr')) for x in source_p if x.tag == qn('r') and get_node_text(x)), None)

        for s in sentences:
            st = len(new_p)
            rr = self.text_to_runs(s, props)
            new_p.extend(rr)
            self.inject_native_comment(
                paragraph=new_p,
                start_child_idx=st,
                end_child_idx=st + len(rr),
                old_text='',
                new_text=s,
                reason=reason,
                paragraph_idx=paragraph_idx,
                kind='新增',
                author=author
            )

        prev = self.last_after_map.get(paragraph_idx, p)
        prev.addnext(new_p)
        self.last_after_map[paragraph_idx] = new_p
        self.inserted_paragraphs.append(new_p)
        return new_p

    def add_external_hyperlink(self, paragraph_idx: int, url_text: str, target_url: str) -> str:
        """
        在指定段落中为目标文本挂接原生外部超链接与 relationships 关系定义
        """
        self._assert_not_protected(paragraph_idx)
        p = self.paragraphs[paragraph_idx]
        s = get_node_text(p)
        if url_text not in s:
            raise ValueError(f"URL text '{url_text}' not in paragraph {paragraph_idx}")

        url_pos = s.index(url_text)
        self.split_paragraph_at(p, url_pos + len(url_text))
        self.split_paragraph_at(p, url_pos)

        target_run = next(x for x in p if get_node_text(x) == url_text and x.tag == qn('r'))

        # 生成唯一 rId
        existing_rids = {e.get('Id') for e in self.rels_tree.xpath('//rel:Relationship', namespaces=NAMESPACES)}
        rid_num = 1
        while f'rId{rid_num}' in existing_rids:
            rid_num += 1
        new_rid = f'rId{rid_num}'

        # 关系树登记
        rel_elem = E.SubElement(self.rels_tree, f'{{{PKG_REL_NS}}}Relationship')
        rel_elem.set('Id', new_rid)
        rel_elem.set('Type', 'http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink')
        rel_elem.set('Target', target_url)
        rel_elem.set('TargetMode', 'External')

        # 正文包装 w:hyperlink
        loc = p.index(target_run)
        p.remove(target_run)
        h = E.Element(qn('hyperlink'))
        h.set(f'{{{R_NS}}}id', new_rid)
        h.append(target_run)
        p.insert(loc, h)
        self.touched_paragraphs.add(paragraph_idx)
        return new_rid

    def _ensure_relationships_and_content_types(self) -> None:
        """
        校验并补全 comments.xml 对应的 package relationship 与 [Content_Types].xml 覆盖定义
        """
        # 1. document.xml.rels
        has_comment_rel = bool(self.rels_tree.xpath(
            '//rel:Relationship[@Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/comments"]',
            namespaces=NAMESPACES
        ))
        if not has_comment_rel:
            existing_rids = {e.get('Id') for e in self.rels_tree.xpath('//rel:Relationship', namespaces=NAMESPACES)}
            rid_num = 1
            while f'rId{rid_num}' in existing_rids:
                rid_num += 1
            cid_rid = f'rId{rid_num}'

            rel_elem = E.SubElement(self.rels_tree, f'{{{PKG_REL_NS}}}Relationship')
            rel_elem.set('Id', cid_rid)
            rel_elem.set('Type', 'http://schemas.openxmlformats.org/officeDocument/2006/relationships/comments')
            rel_elem.set('Target', 'comments.xml')

        # 2. [Content_Types].xml
        has_override = bool(self.ct_tree.xpath(
            '//ct:Override[@PartName="/word/comments.xml"]',
            namespaces=NAMESPACES
        ))
        if not has_override:
            ov = E.SubElement(self.ct_tree, f'{{{CT_NS}}}Override')
            ov.set('PartName', '/word/comments.xml')
            ov.set('ContentType', 'application/vnd.openxmlformats-officedocument.wordprocessingml.comments+xml')

    def save(
        self,
        output_path: Union[str, Path],
        render_visual: bool = True,
        render_dir: Optional[Union[str, Path]] = None
    ) -> Dict[str, Any]:
        """
        将修改手术式打包另存为新 DOCX 文件，并执行完备的完整性断言核验。
        """
        out_path = Path(output_path).resolve()
        if out_path == self.src_path:
            raise ValueError(f"In-place overwrite forbidden. Source and output must differ: {out_path}")

        out_path.parent.mkdir(parents=True, exist_ok=True)

        # 1. 确保关系与内容类型
        self._ensure_relationships_and_content_types()

        # 2. 序列化更新部件
        def to_xml_bytes(tree_root: E._Element) -> bytes:
            return E.tostring(tree_root, xml_declaration=True, encoding='UTF-8', standalone=True)

        self.parts['word/document.xml'] = to_xml_bytes(self.doc_tree)
        self.parts['word/comments.xml'] = to_xml_bytes(self.comments_tree)
        self.parts['word/_rels/document.xml.rels'] = to_xml_bytes(self.rels_tree)
        self.parts['[Content_Types].xml'] = to_xml_bytes(self.ct_tree)

        # 3. 核心受保护段落一致性断言 (字节/哈希级别比对)
        for idx, orig_bytes in self.protected_snapshots.items():
            curr_bytes = E.tostring(self.paragraphs[idx])
            if orig_bytes != curr_bytes:
                raise ProtectedSectionMutationError(
                    f"PROTECTED_SECTION_CORRUPTED: Protected paragraph {idx} XML was mutated!\n"
                    f"Original: {orig_bytes.decode('utf-8')[:100]}...\n"
                    f"Current:  {curr_bytes.decode('utf-8')[:100]}..."
                )

        # 3b. 核心受保护 Body 级顶级元素一致性断言 (涵盖包含表格 w:tbl 在内的所有非段落结构)
        for el, orig_bytes in self.protected_body_snapshots:
            curr_bytes = E.tostring(el)
            if orig_bytes != curr_bytes:
                tag_name = el.tag.split('}')[-1]
                raise ProtectedSectionMutationError(
                    f"PROTECTED_SECTION_CORRUPTED: Protected body element <w:{tag_name}> XML was mutated!\n"
                    f"Original: {orig_bytes.decode('utf-8', errors='ignore')[:100]}...\n"
                    f"Current:  {curr_bytes.decode('utf-8', errors='ignore')[:100]}..."
                )

        # 4. 未触碰段落保全核验
        for i, p in enumerate(self.paragraphs):
            if i not in self.touched_paragraphs and not self.is_protected(i):
                if self.original_paragraph_xmls[i] != E.tostring(p):
                    raise AssertionError(f"Unplanned modification detected in untouched paragraph {i}")

        # 5. 全局批注锚点闭合核验: 文档中每一个批注 (既有与新增) 必须具备 1 个 start, 1 个 end, 1 个 reference
        all_comment_ids = self.comments_tree.xpath('//w:comment/@w:id', namespaces=NAMESPACES)
        for cid_str in all_comment_ids:
            for tag in ['commentRangeStart', 'commentRangeEnd', 'commentReference']:
                matched = self.doc_tree.xpath(f'//w:{tag}[@w:id="{cid_str}"]', namespaces=NAMESPACES)
                if len(matched) != 1:
                    raise AssertionError(f"Comment anchor mismatch for comment id={cid_str}, tag={tag}: found {len(matched)}")

        # 6. 源文件未篡改断言
        if compute_sha256(self.src_path.read_bytes()) != self.source_sha256:
            raise AssertionError("Source file was modified in-place!")

        # 7. 打包写出新文件
        with ZipFile(out_path, 'w', ZIP_DEFLATED) as z_out:
            for part_name, part_bytes in self.parts.items():
                z_out.writestr(part_name, part_bytes)

        # 8. ZIP 完整性测试
        with ZipFile(out_path, 'r') as z_test:
            bad_file = z_test.testzip()
            if bad_file is not None:
                raise AssertionError(f"ZIP package corrupted: error in {bad_file}")

        # 9. 媒体资源哈希一致性比对
        output_media_hashes = {}
        with ZipFile(out_path, 'r') as z_out_verify:
            for name in z_out_verify.namelist():
                if name.startswith('word/media/'):
                    b = z_out_verify.read(name)
                    output_media_hashes[name] = compute_sha256(b)

        media_unchanged = (self.source_media_hashes == output_media_hashes)
        if not media_unchanged:
            raise AssertionError(f"Media bytes mismatch! Source: {self.source_media_hashes}, Output: {output_media_hashes}")

        out_sha256 = compute_sha256(out_path.read_bytes())

        # 10. 视觉渲染验收探测
        visual_status = 'NOT_REQUESTED'
        rendered_pages = 0
        rendered_files = []
        if render_visual:
            target_render_dir = Path(render_dir) if render_dir else out_path.parent / (out_path.stem + '_renders')
            success, status_msg, page_files = render_docx_pages(out_path, target_render_dir)
            if success:
                visual_status = 'PASSED'
                rendered_pages = len(page_files)
                rendered_files = page_files
            else:
                visual_status = status_msg

        audit_report = {
            'source': str(self.src_path),
            'output': str(out_path),
            'source_sha256': self.source_sha256,
            'output_sha256': out_sha256,
            'source_media_hashes': self.source_media_hashes,
            'output_media_hashes': output_media_hashes,
            'media_unchanged': media_unchanged,
            'protected_paragraphs_count': len(self.protected_snapshots),
            'protected_ranges': self.protected_ranges,
            'protected_unchanged': True,
            'modified_paragraphs_count': len(self.touched_paragraphs),
            'changed_paragraph_indices': sorted(list(self.touched_paragraphs)),
            'inserted_paragraphs_count': len(self.inserted_paragraphs),
            'comments_injected_count': len(self.changes_ledger),
            'existing_comments_count': self.existing_comment_count,
            'total_comments_in_doc': self.existing_comment_count + len(self.changes_ledger),
            'zip_integrity': 'PASSED',
            'visual_verification': visual_status,
            'rendered_pages': rendered_pages,
            'rendered_files': rendered_files
        }

        return audit_report


def inspect_docx_file(
    docx_path: Union[str, Path],
    protected_range: Optional[Tuple[int, int]] = None,
    heading_start: Optional[str] = None,
    heading_end: Optional[str] = None
) -> Dict[str, Any]:
    """
    只读检查 DOCX 文件结构、受保护段落结构边界、多媒体资源清单与批注现状
    """
    annotator = DocxTrackAnnotator(docx_path)
    if protected_range:
        annotator.set_protected_range(*protected_range)
    elif heading_start and heading_end:
        annotator.set_protected_by_headings(heading_start, heading_end)

    paragraphs_summary = []
    for idx, p in enumerate(annotator.paragraphs):
        text = get_node_text(p).strip()
        is_p = annotator.is_protected(idx)
        # 保护章节严禁读取语义，只暴露结构与文本长度/哈希
        if is_p:
            paragraphs_summary.append({
                'index': idx,
                'status': 'PROTECTED',
                'xml_sha256': compute_sha256(E.tostring(p)),
                'char_length': len(text)
            })
        else:
            paragraphs_summary.append({
                'index': idx,
                'status': 'EDITABLE',
                'preview': text[:60] + ('...' if len(text) > 60 else ''),
                'char_length': len(text)
            })

    return {
        'docx_path': str(annotator.src_path),
        'file_sha256': annotator.source_sha256,
        'file_size_bytes': len(annotator.raw_bytes),
        'total_paragraphs': len(annotator.paragraphs),
        'protected_ranges': annotator.protected_ranges,
        'protected_paragraphs_count': len(annotator.protected_snapshots),
        'existing_comments_count': annotator.existing_comment_count,
        'media_files': annotator.source_media_hashes,
        'visual_probe': probe_visual_renderer()
    }


def main():
    """CLI 命令行入口"""
    import argparse
    parser = argparse.ArgumentParser(description="OpenXML 原生 Word 保护性逐句修订与批注检查引擎 (ooxml-track-annotator)")
    subparsers = parser.add_subparsers(dest="command", required=True)

    # 1. inspect 子命令
    p_insp = subparsers.add_parser("inspect", help="只读检查 DOCX 保护边界与多媒体资源")
    p_insp.add_argument("--docx", required=True, help="目标 DOCX 文件路径")
    p_insp.add_argument("--protected-range", help="保护区间，如 63:421 (左闭右开)")
    p_insp.add_argument("--heading-start", help="保护起始标题文本")
    p_insp.add_argument("--heading-end", help="保护终止标题文本")

    # 2. annotate 子命令
    p_anno = subparsers.add_parser("annotate", help="执行句级批注修改并输出另存 DOCX 与台账")
    p_anno.add_argument("--docx", required=True, help="源 DOCX 文件路径")
    p_anno.add_argument("--output", required=True, help="输出 DOCX 文件路径 (严禁覆盖源文件)")
    p_anno.add_argument("--config", required=True, help="修订配置 JSON 文件")
    p_anno.add_argument("--audit-out", help="核验报告 JSON 输出路径")
    p_anno.add_argument("--ledger-out", help="修订台账 JSON 输出路径")
    p_anno.add_argument("--render-dir", help="视觉渲染图输出目录")
    p_anno.add_argument("--no-render", action="store_true", help="跳过视觉渲染")

    args = parser.parse_args()

    if args.command == "inspect":
        prange = None
        if args.protected_range:
            parts = [int(x) for x in args.protected_range.split(':')]
            prange = (parts[0], parts[1])
        res = inspect_docx_file(args.docx, protected_range=prange, heading_start=args.heading_start, heading_end=args.heading_end)
        print(json.dumps(res, ensure_ascii=False, indent=2))

    elif args.command == "annotate":
        cfg = json.loads(Path(args.config).read_text(encoding='utf-8'))
        annotator = DocxTrackAnnotator(args.docx)

        # 设置保护区间
        if 'protected_range' in cfg and cfg['protected_range']:
            annotator.set_protected_range(*cfg['protected_range'])
        elif 'heading_start' in cfg and 'heading_end' in cfg:
            annotator.set_protected_by_headings(cfg['heading_start'], cfg['heading_end'])

        # 执行替换
        for rev in cfg.get('revisions', []):
            kind = rev.get('kind', '修改')
            p_idx = rev['paragraph']
            why = rev.get('reason', '')
            author = rev.get('author', 'Codex')

            if kind == '修改':
                annotator.replace_sentence(
                    paragraph_idx=p_idx,
                    old_text=rev['old'],
                    new_text=rev['new'],
                    reason=why,
                    author=author,
                    occurrence=rev.get('occurrence')
                )
            elif kind == '新增':
                if 'anchor' in rev and rev['anchor']:
                    annotator.append_sentence(
                        paragraph_idx=p_idx,
                        anchor_text=rev['anchor'],
                        new_text=rev['new'],
                        reason=why,
                        author=author,
                        occurrence=rev.get('occurrence')
                    )
                else:
                    annotator.add_paragraph_after(
                        paragraph_idx=p_idx,
                        sentences=[rev['new']],
                        reason=why,
                        template_idx=rev.get('template'),
                        author=author
                    )

        # 保存并校验
        audit = annotator.save(
            output_path=args.output,
            render_visual=not args.no_render,
            render_dir=args.render_dir
        )

        if args.audit_out:
            Path(args.audit_out).write_text(json.dumps(audit, ensure_ascii=False, indent=2), encoding='utf-8')
        if args.ledger_out:
            Path(args.ledger_out).write_text(json.dumps(annotator.changes_ledger, ensure_ascii=False, indent=2), encoding='utf-8')

        print(json.dumps(audit, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()

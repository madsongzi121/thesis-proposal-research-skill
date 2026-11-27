#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
docx_structure_extractor.py
===========================
学术模板逆向与排版规范解构只读提取器 (thesis-spec-deconstructor)

功能：
1. 只读解析 DOCX 文档，提取页面几何、段落样式、大纲层级、表格结构、图片与图注、引文体例。
2. 穿透 OpenXML 样式继承链（Run -> Paragraph pPr -> Style -> BaseStyle -> docDefaults），
   坚决避免将 python-docx 的 None 空值误判为“无字号/无字体”，明确区分 direct 与 inherited。
3. 准确识别高校开题报告中以“表单容器（Table Container）”承载正文核心章节的特殊版式。
4. 严格执行脱敏审计，将个人信息（姓名/学号/导师/院系）与专属学术假说替换为通用参数占位符 {{...}}。
5. 明确区分 XML 结构参数提取与视觉渲染 QA，给出合规的校验标记与离线渲染指引。

运行依赖：
- python-docx
- lxml
"""

import sys
import os
import re
import json
import shutil
import argparse
from typing import Dict, List, Any, Optional, Tuple

# 依赖安全探测
try:
    import docx
    from docx.oxml.ns import qn
    DOCX_AVAILABLE = True
except ImportError:
    DOCX_AVAILABLE = False


def probe_environment() -> Dict[str, Any]:
    """探测运行环境与核心排版依赖（支持环境变量、PATH自动查找与跨平台标准路径）"""
    env_info = {
        "python_version": sys.version.split()[0],
        "docx_available": DOCX_AVAILABLE,
        "soffice_path": None,
        "pdftoppm_path": None
    }
    # 1. soffice 探测: 环境变量 -> PATH -> 标准系统目录
    env_soffice = os.environ.get("SOFFICE_PATH") or os.environ.get("LIBREOFFICE_PATH")
    if env_soffice and os.path.exists(env_soffice) and os.access(env_soffice, os.X_OK):
        env_info["soffice_path"] = env_soffice
    else:
        path_soffice = shutil.which("soffice") or shutil.which("libreoffice")
        if path_soffice:
            env_info["soffice_path"] = path_soffice
        else:
            standard_soffice = [
                "/usr/bin/soffice",
                "/usr/local/bin/soffice",
                "/opt/homebrew/bin/soffice",
                "/Applications/LibreOffice.app/Contents/MacOS/soffice"
            ]
            if sys.platform == "win32":
                for root in (os.environ.get("ProgramFiles"), os.environ.get("ProgramFiles(x86)"), os.environ.get("ProgramW6432")):
                    if root:
                        standard_soffice.append(os.path.join(root, "LibreOffice", "program", "soffice.exe"))
            for p in standard_soffice:
                if os.path.isfile(p) and (sys.platform == "win32" or os.access(p, os.X_OK)):
                    env_info["soffice_path"] = p
                    break

    # 2. pdftoppm 探测: 环境变量 -> PATH -> 标准系统目录
    env_pdftoppm = os.environ.get("PDFTOPPM_PATH")
    if env_pdftoppm and os.path.exists(env_pdftoppm) and os.access(env_pdftoppm, os.X_OK):
        env_info["pdftoppm_path"] = env_pdftoppm
    else:
        path_pdftoppm = shutil.which("pdftoppm")
        if path_pdftoppm:
            env_info["pdftoppm_path"] = path_pdftoppm
        else:
            standard_pdftoppm = [
                "/usr/bin/pdftoppm",
                "/usr/local/bin/pdftoppm",
                "/opt/homebrew/bin/pdftoppm"
            ]
            for p in standard_pdftoppm:
                if os.path.exists(p) and os.access(p, os.X_OK):
                    env_info["pdftoppm_path"] = p
                    break

    return env_info


class DocxStyleResolver:
    """
    OpenXML 样式与默认值继承解析器
    负责解析 docDefaults 以及样式表的层级继承链
    """
    def __init__(self, doc):
        self.doc = doc
        self.doc_defaults = self._parse_doc_defaults()
        self.styles_cache = {}

    def _parse_doc_defaults(self) -> Dict[str, Any]:
        defaults = {
            "font_size_pt": 10.5,  # 常见 Word 默认五号字 (21 half-points)
            "ascii_font": "Times New Roman",
            "eastAsia_font": "宋体",
            "line_spacing": 1.0,
            "line_rule": "auto"
        }
        try:
            styles_el = self.doc.styles.element
            doc_def_el = styles_el.find(qn('w:docDefaults'))
            if doc_def_el is not None:
                r_def = doc_def_el.find(qn('w:rPrDefault'))
                if r_def is not None:
                    r_pr = r_def.find(qn('w:rPr'))
                    if r_pr is not None:
                        sz = r_pr.find(qn('w:sz'))
                        if sz is not None and qn('w:val') in sz.attrib:
                            defaults["font_size_pt"] = float(sz.attrib[qn('w:val')]) / 2.0
                        rf = r_pr.find(qn('w:rFonts'))
                        if rf is not None:
                            if qn('w:ascii') in rf.attrib:
                                defaults["ascii_font"] = rf.attrib[qn('w:ascii')]
                            if qn('w:eastAsia') in rf.attrib:
                                defaults["eastAsia_font"] = rf.attrib[qn('w:eastAsia')]
                p_def = doc_def_el.find(qn('w:pPrDefault'))
                if p_def is not None:
                    p_pr = p_def.find(qn('w:pPr'))
                    if p_pr is not None:
                        sp = p_pr.find(qn('w:spacing'))
                        if sp is not None and qn('w:line') in sp.attrib:
                            defaults["line_spacing"] = float(sp.attrib[qn('w:line')]) / 240.0
        except Exception:
            pass
        return defaults

    def get_style_rpr(self, style_name: str) -> Dict[str, Any]:
        """递归获取样式及其基样式的文字属性"""
        if style_name in self.styles_cache:
            return self.styles_cache[style_name]

        res = {"font_size_pt": None, "ascii_font": None, "eastAsia_font": None, "bold": None, "source_style": None}
        try:
            if style_name in self.doc.styles:
                curr = self.doc.styles[style_name]
                chain = []
                visited_style_names = set()
                while curr and curr.name not in visited_style_names and len(chain) < 32:
                    visited_style_names.add(curr.name)
                    chain.append(curr)
                    curr = curr.base_style

                for s in reversed(chain):
                    s_rpr = s.element.find(qn('w:rPr'))
                    if s_rpr is not None:
                        sz = s_rpr.find(qn('w:sz'))
                        if sz is not None and qn('w:val') in sz.attrib:
                            res["font_size_pt"] = float(sz.attrib[qn('w:val')]) / 2.0
                            res["source_style"] = s.name
                        rf = s_rpr.find(qn('w:rFonts'))
                        if rf is not None:
                            if qn('w:ascii') in rf.attrib:
                                res["ascii_font"] = rf.attrib[qn('w:ascii')]
                            if qn('w:eastAsia') in rf.attrib:
                                res["eastAsia_font"] = rf.attrib[qn('w:eastAsia')]
                        b = s_rpr.find(qn('w:b'))
                        if b is not None:
                            val = b.attrib.get(qn('w:val'), '1')
                            res["bold"] = (val not in ['0', 'false', 'off'])
        except Exception:
            pass

        self.styles_cache[style_name] = res
        return res

    def resolve_run_format(self, run, paragraph) -> Dict[str, Any]:
        """
        完整穿透解析 Run 真实格式：
        Run 直接格式 -> Paragraph pPr/rPr -> 样式继承链 -> docDefaults
        """
        resolved = {
            "font_size_pt": None,
            "font_size_source": "none",
            "is_font_size_inherited": False,
            "ascii_font": None,
            "eastAsia_font": None,
            "font_name_source": "none",
            "is_font_name_inherited": False,
            "bold": False,
            "bold_source": "none",
            "is_bold_inherited": False
        }

        # 1. 检查 Run 直接格式 (w:rPr)
        r_pr = run._r.rPr if hasattr(run, '_r') and run._r is not None else None
        if r_pr is not None:
            sz = r_pr.find(qn('w:sz'))
            if sz is not None and qn('w:val') in sz.attrib:
                resolved["font_size_pt"] = float(sz.attrib[qn('w:val')]) / 2.0
                resolved["font_size_source"] = "direct"
                resolved["is_font_size_inherited"] = False

            rf = r_pr.find(qn('w:rFonts'))
            if rf is not None:
                if qn('w:ascii') in rf.attrib:
                    resolved["ascii_font"] = rf.attrib[qn('w:ascii')]
                if qn('w:eastAsia') in rf.attrib:
                    resolved["eastAsia_font"] = rf.attrib[qn('w:eastAsia')]
                resolved["font_name_source"] = "direct"
                resolved["is_font_name_inherited"] = False

            b = r_pr.find(qn('w:b'))
            if b is not None:
                val = b.attrib.get(qn('w:val'), '1')
                resolved["bold"] = (val not in ['0', 'false', 'off'])
                resolved["bold_source"] = "direct"
                resolved["is_bold_inherited"] = False

        # 2. 检查段落级默认格式 (paragraph w:pPr/w:rPr)
        p_pr = paragraph._p.pPr if hasattr(paragraph, '_p') and paragraph._p is not None else None
        p_rpr = p_pr.find(qn('w:rPr')) if p_pr is not None else None
        if p_rpr is not None:
            if resolved["font_size_pt"] is None:
                sz = p_rpr.find(qn('w:sz'))
                if sz is not None and qn('w:val') in sz.attrib:
                    resolved["font_size_pt"] = float(sz.attrib[qn('w:val')]) / 2.0
                    resolved["font_size_source"] = "paragraph_default"
                    resolved["is_font_size_inherited"] = True
            if resolved["ascii_font"] is None:
                rf = p_rpr.find(qn('w:rFonts'))
                if rf is not None:
                    if qn('w:ascii') in rf.attrib:
                        resolved["ascii_font"] = rf.attrib[qn('w:ascii')]
                    if qn('w:eastAsia') in rf.attrib:
                        resolved["eastAsia_font"] = rf.attrib[qn('w:eastAsia')]
                    resolved["font_name_source"] = "paragraph_default"
                    resolved["is_font_name_inherited"] = True
            if resolved["bold_source"] == "none":
                b = p_rpr.find(qn('w:b'))
                if b is not None:
                    val = b.attrib.get(qn('w:val'), '1')
                    resolved["bold"] = (val not in ['0', 'false', 'off'])
                    resolved["bold_source"] = "paragraph_default"
                    resolved["is_bold_inherited"] = True

        # 3. 检查样式继承 (Style Hierarchy)
        style_name = paragraph.style.name if hasattr(paragraph, 'style') and paragraph.style else "Normal"
        s_info = self.get_style_rpr(style_name)
        if resolved["font_size_pt"] is None and s_info["font_size_pt"] is not None:
            resolved["font_size_pt"] = s_info["font_size_pt"]
            resolved["font_size_source"] = f"inherited:{s_info['source_style'] or style_name}"
            resolved["is_font_size_inherited"] = True
        if resolved["ascii_font"] is None and s_info["ascii_font"] is not None:
            resolved["ascii_font"] = s_info["ascii_font"]
            resolved["font_name_source"] = f"inherited:{style_name}"
            resolved["is_font_name_inherited"] = True
        if resolved["eastAsia_font"] is None and s_info["eastAsia_font"] is not None:
            resolved["eastAsia_font"] = s_info["eastAsia_font"]
            if resolved["font_name_source"] == "none":
                resolved["font_name_source"] = f"inherited:{style_name}"
                resolved["is_font_name_inherited"] = True
        if resolved["bold_source"] == "none" and s_info["bold"] is not None:
            resolved["bold"] = s_info["bold"]
            resolved["bold_source"] = f"inherited:{style_name}"
            resolved["is_bold_inherited"] = True

        # 4. 检查全局文档默认 (docDefaults)
        if resolved["font_size_pt"] is None:
            resolved["font_size_pt"] = self.doc_defaults["font_size_pt"]
            resolved["font_size_source"] = "inherited:docDefaults"
            resolved["is_font_size_inherited"] = True
        if resolved["ascii_font"] is None:
            resolved["ascii_font"] = self.doc_defaults["ascii_font"]
            resolved["font_name_source"] = "inherited:docDefaults"
            resolved["is_font_name_inherited"] = True
        if resolved["eastAsia_font"] is None:
            resolved["eastAsia_font"] = self.doc_defaults["eastAsia_font"]
            if resolved["font_name_source"] == "none":
                resolved["font_name_source"] = "inherited:docDefaults"
                resolved["is_font_name_inherited"] = True

        return resolved


class DocxStructureExtractor:
    """
    DOCX 学术模板规范逆向提取器核心实现
    """
    def __init__(self, docx_path: str, document_type: str = "auto", strip_pii: bool = True):
        if not DOCX_AVAILABLE:
            raise RuntimeError("python-docx is not installed in current environment.")
        if not os.path.exists(docx_path):
            raise FileNotFoundError(f"Input file not found: {docx_path}")

        self.docx_path = os.path.abspath(docx_path)
        self.doc = docx.Document(self.docx_path)
        self.document_type = document_type
        self.strip_pii = strip_pii
        self.resolver = DocxStyleResolver(self.doc)

    def extract_page_geometry(self) -> List[Dict[str, Any]]:
        """提取所有分节（Section）的页面尺寸与边距"""
        sections_data = []
        for i, s in enumerate(self.doc.sections):
            w_pt = round(s.page_width.pt, 2) if s.page_width else None
            h_pt = round(s.page_height.pt, 2) if s.page_height else None
            w_cm = round(s.page_width.cm, 2) if s.page_width else None
            h_cm = round(s.page_height.cm, 2) if s.page_height else None

            top_pt = round(s.top_margin.pt, 2) if s.top_margin else None
            bottom_pt = round(s.bottom_margin.pt, 2) if s.bottom_margin else None
            left_pt = round(s.left_margin.pt, 2) if s.left_margin else None
            right_pt = round(s.right_margin.pt, 2) if s.right_margin else None

            top_cm = round(s.top_margin.cm, 2) if s.top_margin else None
            bottom_cm = round(s.bottom_margin.cm, 2) if s.bottom_margin else None
            left_cm = round(s.left_margin.cm, 2) if s.left_margin else None
            right_cm = round(s.right_margin.cm, 2) if s.right_margin else None

            orientation = "portrait"
            if s.page_width and s.page_height and s.page_width > s.page_height:
                orientation = "landscape"

            sections_data.append({
                "section_index": i,
                "orientation": orientation,
                "page_dimensions": {
                    "width_pt": w_pt,
                    "height_pt": h_pt,
                    "width_cm": w_cm,
                    "height_cm": h_cm
                },
                "margins_pt": {
                    "top": top_pt,
                    "bottom": bottom_pt,
                    "left": left_pt,
                    "right": right_pt
                },
                "margins_cm": {
                    "top": top_cm,
                    "bottom": bottom_cm,
                    "left": left_cm,
                    "right": right_cm
                }
            })
        return sections_data

    def _sanitize_text(self, text: str) -> str:
        """启发式模式脱敏处理：替换作者、学号、导师与论文元数据，避免误伤文献题录与正文普通日期"""
        if not self.strip_pii or not text:
            return text

        t = text
        # 1. 结构化元数据字段替换（支持多种常见前缀变体，不含个人硬编码）
        t = re.sub(r'((?:研\s*究\s*生|学\s*生|作\s*者|论\s*文\s*作\s*者|申\s*请\s*人|报\s*告\s*人)\s*[：:]\s*)([^\s\n\t]{2,12})', r'\1{{STUDENT_NAME}}', t)
        t = re.sub(r'((?:指\s*导\s*教\s*师|导\s*师|指\s*导\s*老\s*师|导\s*师\s*姓\s*名)\s*[：:]\s*)([^\s\n\t]{2,12})', r'\1{{SUPERVISOR_NAME}}', t)
        t = re.sub(r'((?:学\s*号|学\s*籍\s*号)\s*[：:]\s*)(\d{6,15})', r'\1{{STUDENT_ID}}', t)
        t = re.sub(r'((?:院\s*（?系）?|学\s*院|系\s*所|培\s*养\s*单\s*位)\s*[：:]\s*)([^\s\n\t]{2,25})', r'\1{{DEPARTMENT}}', t)
        t = re.sub(r'((?:专\s*业|学\s*科\s*专\s*业|研\s*究\s*方\s*向)\s*[：:]\s*)([^\s\n\t]{2,25})', r'\1{{MAJOR}}', t)
        t = re.sub(r'((?:学位（毕业）论文题目|论文题目|开题报告题目|课题名称)\s*[：:]\s*)([^\n\r]+)', r'\1{{THESIS_TITLE}}', t)

        # 2. 仅在具有明确元数据/提交上下文或独立封面日期格式时替换日期，避免破坏文献引用中的出版年份与正文时间跨度
        t = re.sub(r'((?:提交日期|开题日期|答辩日期|填表日期|日\s*期)\s*[：:]\s*)(二〇\d{2}年\d{1,2}月|\d{4}年\d{1,2}月|\d{4}[-./]\d{1,2})', r'\1{{SUBMISSION_DATE}}', t)
        t = re.sub(r'(二〇\d{2}年\d{1,2}月)', r'{{SUBMISSION_DATE}}', t)
        return t

    def _detect_outline_level(self, p, text: str, is_bold: bool, font_size_pt: Optional[float]) -> Optional[int]:
        """识别段落大纲层级 (0: 一级, 1: 二级, 2: 三级)"""
        clean_text = text.strip()
        # 排除元数据、作者行、封面字段与公文通知标题
        if re.search(r'({{STUDENT_NAME}}|{{SUPERVISOR_NAME}}|{{STUDENT_ID}}|签名|学号|院系|专业|提交日期|二〇\d{2}年)', clean_text):
            return None
        if re.search(r'^(研究生|指导教师|学生|作者|导师|答辩|评审|关于.*的通知|关于.*的公告|关于.*的通报)', clean_text):
            return None
        # 1. 检查底层 XML outlineLvl
        p_pr = p._p.pPr if hasattr(p, '_p') and p._p is not None else None
        if p_pr is not None:
            olvl = p_pr.find(qn('w:outlineLvl'))
            if olvl is not None and qn('w:val') in olvl.attrib:
                return int(olvl.attrib[qn('w:val')])

        # 2. 检查样式名称
        s_name = (p.style.name if p.style else "").lower()
        if 'heading 1' in s_name or '标题 1' in s_name:
            return 0
        if 'heading 2' in s_name or '标题 2' in s_name:
            return 1
        if 'heading 3' in s_name or '标题 3' in s_name:
            return 2

        clean_text = text.strip()
        # 过滤过长段落或说明性段落
        if len(clean_text) > 40:
            return None

        # 3. 显式学术编号层级匹配
        if re.match(r'^(第[一二三四五六七八九十]+章|[一二三四五六七八九十]+、|\d+、)\s*', clean_text):
            # 若包含句号/分号多为正文说明条例（如说明1、文献综述要求...），除非短且加粗
            if re.search(r'[。；]$', clean_text) and not is_bold:
                return None
            return 0
        if re.match(r'^（[一二三四五六七八九十]+）|\([一二三四五六七八九十]+\)|\d+\.\d+\s+', clean_text):
            return 1
        if re.match(r'^\d+\.\d+\.\d+\s+|（\d+）|\(\d+\)', clean_text):
            return 2

        # 4. 标准学术独立标题关键词（前言、正文、总结、小结、参考文献）
        if re.match(r'^(前言|正文|总结|小结|结语|总结与展望|参考文献.*)$', clean_text):
            return 0

        # 5. 短段落独立加粗标题（院校模板常通篇 Normal + Bold 表示各级小节）
        if is_bold and not re.search(r'[。，,;；：:!！?？]$', clean_text):
            if font_size_pt and font_size_pt >= 14.0:
                return 0
            return 1

        return None

    def extract_paragraph_specs(self) -> List[Dict[str, Any]]:
        """提取正文段落排版属性及样式特征"""
        para_specs = []
        for i, p in enumerate(self.doc.paragraphs):
            text = p.text.strip()
            if not text:
                continue

            p_format = p.paragraph_format
            alignment = str(p.alignment).split('.')[-1].lower() if p.alignment else "left"
            first_line_indent_pt = round(p_format.first_line_indent.pt, 2) if p_format.first_line_indent else 0.0
            left_indent_pt = round(p_format.left_indent.pt, 2) if p_format.left_indent else 0.0
            space_before_pt = round(p_format.space_before.pt, 2) if p_format.space_before else 0.0
            space_after_pt = round(p_format.space_after.pt, 2) if p_format.space_after else 0.0
            line_spacing = p_format.line_spacing or 1.0

            dominant_font = {"font_size_pt": 10.5, "is_font_size_inherited": True, "bold": False, "ascii_font": "Times New Roman", "eastAsia_font": "宋体"}
            if p.runs:
                target_run = next((r for r in p.runs if r.text.strip()), p.runs[0])
                dominant_font = self.resolver.resolve_run_format(target_run, p)

            is_bold = dominant_font.get("bold", False)
            f_size = dominant_font.get("font_size_pt")
            outline_lvl = self._detect_outline_level(p, text, is_bold, f_size)

            para_specs.append({
                "para_index": i,
                "style_name": p.style.name if p.style else "Normal",
                "text_preview": self._sanitize_text(text[:80]),
                "outline_level": outline_lvl,
                "alignment": alignment,
                "indentation": {
                    "first_line_pt": first_line_indent_pt,
                    "left_pt": left_indent_pt
                },
                "spacing": {
                    "line_spacing": line_spacing,
                    "space_before_pt": space_before_pt,
                    "space_after_pt": space_after_pt
                },
                "resolved_font": dominant_font
            })
        return para_specs

    def extract_table_geometry(self) -> List[Dict[str, Any]]:
        """
        提取表格几何布局，并特异性识别开题表单容器（Section Container Table）、嵌套子表与表注
        """
        tables_data = []
        for t_idx, table in enumerate(self.doc.tables):
            rows_cnt = len(table.rows)
            cols_cnt = len(table.columns)

            # 改进列宽估算：寻找未跨列合并的完整行，避免首行合并导致宽度失真或空值
            col_widths = []
            for r in table.rows:
                unique_widths = [round(c.width.pt, 2) if c.width else None for c in r.cells]
                if len(unique_widths) == cols_cnt and any(w for w in unique_widths):
                    # 若整行仅有1种宽度且值异常大（跨列合并特征），继续寻找标准行
                    if cols_cnt > 1 and len(set(unique_widths)) == 1 and unique_widths[0] is not None and unique_widths[0] > 300:
                        continue
                    col_widths = unique_widths
                    break

            if not col_widths and rows_cnt > 0 and len(table.rows[0].cells) == cols_cnt:
                col_widths = [round(c.width.pt, 2) if c.width else None for c in table.rows[0].cells]

            # 探测单元格内嵌套表格与表下注释/脚注
            has_nested_tables = False
            nested_tables_count = 0
            table_notes = []

            preview_texts = []
            for r_idx, r in enumerate(table.rows):
                for c_idx, c in enumerate(r.cells):
                    # 检查嵌套表
                    cell_nested = len(c.tables)
                    if cell_nested > 0:
                        has_nested_tables = True
                        nested_tables_count += cell_nested

                    # 检查表下注释（通常位于最后1-2行）
                    c_txt = c.text.strip()
                    if r_idx >= max(0, rows_cnt - 2):
                        if re.match(r'^(注|附注|Note|说明)[：:]', c_txt):
                            table_notes.append(self._sanitize_text(c_txt[:100]))

                    if r_idx < 3 and c_idx < 3:
                        txt = c_txt.replace('\n', ' ')
                        if txt:
                            preview_texts.append(self._sanitize_text(txt[:50]))

            preview_str = " ".join(preview_texts)
            table_category = "data_table"
            if re.search(r'(起止时间|工作进度|工作内容|进度安排|时间节点)', preview_str):
                table_category = "schedule_gantt_table"
            elif re.search(r'(审批表|小组成员|评审意见|导师意见|签名|职\s*称)', preview_str):
                table_category = "approval_signoff_table"
            elif cols_cnt == 1 and re.search(r'(研究意义|国内外研究现状|研究目标|拟采取的研究方法|拟解决的关键问题|工作积累)', preview_str):
                table_category = "section_form_container"
            elif re.search(r'(论文题目|论文选题项目是否涉密|摘\s*要（不超过\d+字）)', preview_str):
                table_category = "section_form_container"

            nested_sections = []
            if table_category == "section_form_container":
                for r_idx, row in enumerate(table.rows):
                    row_txt = " | ".join(self._sanitize_text(c.text.strip().replace('\n', ' ')) for c in row.cells if c.text.strip())
                    if len(row_txt) > 0:
                        if re.search(r'^\d+[、. ]', row_txt) or re.search(r'(研究意义|研究现状|研究目标|关键问题|进度安排)', row_txt):
                            nested_sections.append({
                                "row_index": r_idx,
                                "header_cue": row_txt[:80]
                            })

            tables_data.append({
                "table_index": t_idx,
                "rows_count": rows_cnt,
                "cols_count": cols_cnt,
                "estimated_col_widths_pt": col_widths,
                "table_category": table_category,
                "has_nested_tables": has_nested_tables,
                "nested_tables_count": nested_tables_count,
                "table_notes": table_notes,
                "nested_form_sections": nested_sections,
                "cell_sample_preview": preview_texts[:4]
            })
        return tables_data

    def extract_images_and_captions(self) -> List[Dict[str, Any]]:
        """提取图片嵌入与图表题注"""
        media_list = []
        fig_pattern = re.compile(r'^(图|附图|Figure|Fig\.)\s*(\d+[\.\-\d]*)\s*(.*)', re.IGNORECASE)
        tab_pattern = re.compile(r'^(表|附表|Table|Tab\.)\s*(\d+[\.\-\d]*)\s*(.*)', re.IGNORECASE)

        for i, p in enumerate(self.doc.paragraphs):
            t = p.text.strip()
            if not t:
                continue

            fig_match = fig_pattern.match(t)
            tab_match = tab_pattern.match(t)

            if fig_match:
                media_list.append({
                    "type": "figure_caption",
                    "para_index": i,
                    "caption_label": fig_match.group(1),
                    "caption_number": fig_match.group(2),
                    "caption_title": self._sanitize_text(fig_match.group(3).strip()),
                    "style_name": p.style.name if p.style else "Normal"
                })
            elif tab_match:
                media_list.append({
                    "type": "table_caption",
                    "para_index": i,
                    "caption_label": tab_match.group(1),
                    "caption_number": tab_match.group(2),
                    "caption_title": self._sanitize_text(tab_match.group(3).strip()),
                    "style_name": p.style.name if p.style else "Normal"
                })

        return media_list

    def extract_citation_and_bibliography(self) -> Dict[str, Any]:
        """提取正文引文标注格式与参考文献列表体例（兼容数字括号与标准文献类型标号 [M]/[J]/[D]，保留文献作者与出版年份不作篡改）"""
        citations_found = []
        ref_entries = []

        numeric_cite_regex = re.compile(r'\[(\d+(?:[-\u2013,]\s*\d+)*)\]')
        # 文献类型标号识别 (GB/T 7714 规范)
        ref_entry_pattern = re.compile(r'(\[\d+\]|\[(M|J|D|C|N|R|S|P|DB|EB|J/OL|EB/OL)\]|DOI:|http|出版社|\d{4})')

        in_references_section = False
        ref_style_name = "Normal"

        for p in self.doc.paragraphs:
            t = p.text.strip()
            if not t:
                continue

            if re.search(r'^(主要参考文献|参考文献|References|Bibliography)', t) and len(t) < 35:
                in_references_section = True
                continue

            if in_references_section:
                # 参考文献条目：带有序号 [1] 或包含 GB/T 7714 标识特征
                # 注意：公开学术参考文献作者与出版年份属于学术元数据，不属于用户 PII，保持原样避免破坏文献题录
                if re.match(r'^\[\d+\]', t) or (len(t) > 20 and ref_entry_pattern.search(t)):
                    ref_entries.append(t[:140])
                    ref_style_name = p.style.name if p.style else "Normal"
            else:
                matches = numeric_cite_regex.findall(t)
                for m in matches:
                    citations_found.append(m)

        # 检查表格内可能存在的参考文献
        if not ref_entries:
            for t in self.doc.tables:
                for row in t.rows:
                    for c in row.cells:
                        txt = c.text.strip()
                        if "参考文献" in txt:
                            for sub_p in c.paragraphs:
                                st = sub_p.text.strip()
                                if re.match(r'^\[\d+\]', st) or (len(st) > 20 and ref_entry_pattern.search(st)):
                                    ref_entries.append(st[:140])

        citation_format = "numeric_brackets" if citations_found or (ref_entries and re.match(r'^\[\d+\]', ref_entries[0])) else ("gbt7714_author_year" if ref_entries else "unknown")

        return {
            "citation_format": citation_format,
            "sample_citations_detected": citations_found[:5],
            "total_references_detected": len(ref_entries),
            "reference_entry_style": ref_style_name,
            "sample_ref_entries": ref_entries[:3]
        }

    def validate_thesis_structure(self, sections: List[Dict], tables: List[Dict], paras: List[Dict]) -> Tuple[bool, List[str]]:
        """
        负面/非法输入校验：判断文档是否具备基本的开题报告/学位论文核心结构
        特异性区分行政通知通报与学术学位模板（即使通知中包含“研究”或“方案”字样）
        """
        errors = []
        raw_paras_text = [p.get("text_preview", "") for p in paras]
        all_text = " ".join(raw_paras_text)
        for t in tables:
            for c in t.get("cell_sample_preview", []):
                all_text += " " + c

        # 1. 检查行政公文/通知特征
        notice_pattern = re.compile(r'(关于.*的通知|关于.*的公告|关于.*的通报|各学院、各系|各单位、各部门|请遵照执行|特此通知|发布公告)')
        first_few_paras = " ".join(raw_paras_text[:4])
        is_notice_like = bool(notice_pattern.search(first_few_paras) or notice_pattern.search(all_text[:300]))

        # 2. 检查学术核心章节标志
        has_intro_or_bg = bool(re.search(r'(立题依据|研究背景|研究意义|选题依据|引言|绪论|前言)', all_text))
        has_content_or_obj = bool(re.search(r'(研究目标|研究内容|研究现状|技术路线|拟解决的关键问题)', all_text))
        has_academic_outline = any(p.get("outline_level") is not None for p in paras)
        has_form_containers = any(t.get("table_category") == "section_form_container" for t in tables)

        # 若命中了行政通知特征且无专用的开题表单容器，判定为公文通知并报警拒绝
        if is_notice_like and not has_form_containers:
            errors.append("ADMINISTRATIVE_NOTICE_DETECTED: Document appears to be an administrative notice or announcement rather than an academic thesis/proposal template.")

        # 学术核心章节完整性要求
        if not (has_intro_or_bg or (has_content_or_obj and (has_academic_outline or has_form_containers))):
            errors.append("MISSING_CORE_THESIS_CHAPTERS: Document lacks background, research targets or literature review markers.")

        if len(paras) < 3 and len(tables) == 0:
            errors.append("CONTENT_TOO_SPARSE: Document contains neither sufficient paragraphs nor form tables.")

        is_valid = (len(errors) == 0)
        return is_valid, errors

    def deconstruct_all(self) -> Dict[str, Any]:
        """执行完整解构管道"""
        geometry = self.extract_page_geometry()
        paras = self.extract_paragraph_specs()
        tables = self.extract_table_geometry()
        images = self.extract_images_and_captions()
        citations = self.extract_citation_and_bibliography()
        is_valid, validation_errors = self.validate_thesis_structure(geometry, tables, paras)

        outline_hierarchy = []
        for p in paras:
            lvl = p.get("outline_level")
            if lvl is not None:
                outline_hierarchy.append({
                    "level": lvl,
                    "text": p["text_preview"],
                    "font_size_pt": p["resolved_font"]["font_size_pt"],
                    "bold": p["resolved_font"]["bold"],
                    "style_name": p["style_name"]
                })

        visual_qa_status = {
            "is_visual_render_complete": False,
            "disclaimer": "XML AST extraction captures layout geometry, indentation, and typographic attributes only. "
                          "Visual rendering fidelity depends on host OS font rasterization, hyphenation, and printer drivers. "
                          "XML extraction does NOT equal full visual QA. Downstream validation should execute render pipeline when visual verification is required.",
            "recommended_render_command": "soffice --headless --convert-to pdf <input.docx> --outdir <outdir> && pdftoppm -png -r 150 <outdir>/<filename>.pdf <outdir>/page"
        }

        sanitization_audit = {
            "is_sanitized": self.strip_pii,
            "method": "heuristic_metadata_pattern_matching",
            "universal_100_percent_guaranteed": False,
            "requires_human_review": True,
            "scholarly_citations_preserved": True,
            "audit_disclaimer": "Heuristic sanitization replaces recognized student/supervisor/major metadata fields. Universal 100% de-identification across unstructured narrative text cannot be guaranteed by regex alone; human review is required. Scholarly references and citations are preserved as public scientific records."
        }

        result = {
            "metadata": {
                "source_file_name": self._sanitize_text(os.path.basename(self.docx_path)),
                "document_type": self.document_type,
                "is_valid_thesis_template": is_valid,
                "validation_errors": validation_errors,
                "pii_sanitized": self.strip_pii,
                "sanitization_audit": sanitization_audit
            },
            "page_geometry": geometry,
            "outline_hierarchy": outline_hierarchy,
            "table_structures": tables,
            "images_and_captions": images,
            "citations_and_references": citations,
            "visual_qa_status": visual_qa_status
        }
        return result

    def generate_spec_markdown(self, data: Dict[str, Any]) -> str:
        """生成供下游 AI 复刻版式与写作框架的规范 Markdown 契约"""
        clean_file_name = self._sanitize_text(data['metadata']['source_file_name'])
        lines = []
        lines.append(f"# 学术规范契约与写作框架：{clean_file_name}")
        lines.append("")
        lines.append("> **规范使用声明与审计边界**：")
        lines.append("> 1. 本契约已完成基于启发式规则的脱敏处理（涵盖常见研究生/导师/学号/院系/题目等元数据字段）。")
        lines.append("> 2. **人工复核声明**：规则脱敏无法承诺对任意叙述性文本通用 100% 脱敏，未识别风险允许且要求人工复核；公开学术文献作者与出版年份不等同于用户个人隐私（PII），按学术规范完整保留。")
        lines.append("> 3. **格式与视觉边界**：样式继承已经过 OpenXML 穿透解析（Run -> pPr -> Style -> docDefaults），标明 direct 与 inherited；本规范仅为 XML AST 结构契约，几何尺寸提取不等于排版引擎视觉光栅化结果，最终视觉保真须经后续渲染通道核验。")
        lines.append("")

        lines.append("## 一、页面尺寸与边距规范")
        for s in data["page_geometry"]:
            dims = s["page_dimensions"]
            margins = s["margins_cm"]
            lines.append(f"- **分节 {s['section_index']} ({s['orientation']})**：")
            lines.append(f"  - 纸张规格：{dims['width_cm']} cm × {dims['height_cm']} cm ({dims['width_pt']} pt × {dims['height_pt']} pt)")
            lines.append(f"  - 页边距：上 {margins['top']} cm，下 {margins['bottom']} cm，左 {margins['left']} cm，右 {margins['right']} cm")
        lines.append("")

        lines.append("## 二、解构大纲层级与排版规范")
        if data["outline_hierarchy"]:
            for item in data["outline_hierarchy"][:20]:
                indent = "  " * item["level"]
                lines.append(f"{indent}- **[L{item['level']}]** {item['text']} (字号: {item['font_size_pt']} pt, 加粗: {item['bold']}, 样式: `{item['style_name']}`)")
        else:
            lines.append("- *(正文未声明独立大纲标题，多以表单容器组织章节，见第三节)*")
        lines.append("")

        lines.append("## 三、表格与审批表单规范")
        for t in data["table_structures"]:
            lines.append(f"### 表格 {t['table_index']} (类型: `{t['table_category']}`，{t['rows_count']} 行 × {t['cols_count']} 列)")
            if t["nested_form_sections"]:
                lines.append("  - **内嵌表单核心章节**：")
                for sec in t["nested_form_sections"]:
                    lines.append(f"    - 行 {sec['row_index']}: `{sec['header_cue']}`")
        lines.append("")

        lines.append("## 四、图表题注与引文体例")
        cite_info = data["citations_and_references"]
        lines.append(f"- **引文标注规范**：`{cite_info['citation_format']}` (正文探测: {cite_info['sample_citations_detected']})")
        lines.append(f"- **参考文献样式**：`{cite_info['reference_entry_style']}`，探测条目数：{cite_info['total_references_detected']}")
        if data["images_and_captions"]:
            lines.append(f"- **图表题注规范**：")
            for c in data["images_and_captions"][:5]:
                lines.append(f"  - [{c['type']}] {c['caption_label']}{c['caption_number']} {c['caption_title']} (样式: `{c['style_name']}`)")
        lines.append("")

        lines.append("## 五、通用写作框架与占位符（供下游 AI 撰写使用）")
        lines.append("```markdown")
        lines.append("# {{THESIS_TITLE}}")
        lines.append("研究生：{{STUDENT_NAME}}   导师：{{SUPERVISOR_NAME}}   学号：{{STUDENT_ID}}")
        lines.append("院系：{{DEPARTMENT}}   专业：{{MAJOR}}   提交日期：{{SUBMISSION_DATE}}")
        lines.append("")
        lines.append("## 摘要")
        lines.append("[阐述研究背景、核心问题、研究方法与预期创新价值，控制在800字以内]")
        lines.append("")
        lines.append("## 一、研究背景与立题依据")
        lines.append("1.1 选题背景与时代/工程/社会价值")
        lines.append("1.2 国内外研究现状述评（附严谨文献计量与学术脉络溯源）")
        lines.append("1.3 研究缺口（Research Gap）与问题引申")
        lines.append("")
        lines.append("## 二、研究目标、内容与拟解决的关键问题")
        lines.append("2.1 研究目标")
        lines.append("2.2 主要研究内容（分点阐述核心模块）")
        lines.append("2.3 拟解决的关键科学/工程问题")
        lines.append("")
        lines.append("## 三、研究方法与技术路线")
        lines.append("3.1 研究方法体系")
        lines.append("3.2 技术路线与方案流程图")
        lines.append("3.3 可行性分析（理论、技术与资源储备）")
        lines.append("")
        lines.append("## 四、工作进度规划")
        lines.append("| 起止时间 | 阶段目标 | 交付物 | 备注 |")
        lines.append("|---|---|---|---|")
        lines.append("| {{DATE_RANGE_1}} | 课题确立与文献综述深化 | 开题报告 | 按期答辩 |")
        lines.append("| {{DATE_RANGE_2}} | 理论模型构建与实证采录 | 阶段成果/图谱 | 导师核验 |")
        lines.append("| {{DATE_RANGE_3}} | 论文初稿撰写与系统开发 | 论文初稿/原型 | 预审评阅 |")
        lines.append("```")
        lines.append("")

        lines.append("## 六、视觉排版渲染 QA 校验指引")
        lines.append("> [!WARNING] XML 结构抽取不等同于视觉保真！")
        lines.append("> 1. 执行渲染命令：`soffice --headless --convert-to pdf <file.docx> --outdir <outdir>`")
        lines.append("> 2. 执行切图光栅化：`pdftoppm -png -r 150 <outdir>/<file.pdf> <outdir>/page`")
        lines.append("> 3. 重点审查：中西文字体替换情况、表格跨页断行是否溢出、页边距与印章留白是否合规。")
        return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description="DOCX 学术模板规范逆向提取器 (thesis-spec-deconstructor)")
    parser.add_argument("--input-docx", "-i", required=True, help="输入的待解构 DOCX 文件路径")
    parser.add_argument("--output-json", "-o", help="输出的参数化规范 JSON 路径")
    parser.add_argument("--output-spec-md", "-m", help="输出的解构规范 Markdown 契约路径")
    parser.add_argument("--document-type", "-t", default="auto", choices=["auto", "proposal", "review", "thesis"], help="文档目标类型")
    parser.add_argument("--no-strip-pii", action="store_true", help="不执行脱敏（默认执行脱敏保护）")

    args = parser.parse_args()

    env_info = probe_environment()
    if not env_info["docx_available"]:
        err_payload = {
            "status": "ERROR",
            "error_code": "DEPENDENCY_MISSING",
            "message": "python-docx library is required to run docx_structure_extractor.py"
        }
        print(json.dumps(err_payload, ensure_ascii=False, indent=2))
        sys.exit(1)

    extractor = DocxStructureExtractor(
        docx_path=args.input_docx,
        document_type=args.document_type,
        strip_pii=not args.no_strip_pii
    )

    result_data = extractor.deconstruct_all()

    if args.output_json:
        os.makedirs(os.path.dirname(os.path.abspath(args.output_json)), exist_ok=True)
        with open(args.output_json, "w", encoding="utf-8") as f:
            json.dump(result_data, f, ensure_ascii=False, indent=2)
        print(f"[OK] Structured JSON spec written to: {args.output_json}")

    if args.output_spec_md:
        os.makedirs(os.path.dirname(os.path.abspath(args.output_spec_md)), exist_ok=True)
        md_content = extractor.generate_spec_markdown(result_data)
        with open(args.output_spec_md, "w", encoding="utf-8") as f:
            f.write(md_content)
        print(f"[OK] Spec Markdown contract written to: {args.output_spec_md}")

    if not args.output_json and not args.output_spec_md:
        print(json.dumps(result_data, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

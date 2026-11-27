#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
generate_synthetic_data.py
==========================
出土文献与数字人文全流程教学合成数据生成器 (Synthetic Pedagogical Data Generator)

定位与规范：
1. 本脚本为公开教学、可移植演练与自动化测试专用的最小化合成数据生成器；
2. 坚决排除原课题真实学术论文、出土文物高精照片、商用字体与开发者个人私有路径；
3. 严格区分一手原始数据与研究者标注、空字段坚决不补造、合成来源明确标注 [合成教学样例]；
4. 纯 Python 实现：优先采用 python-docx 构建标准学术结构，未安装时自动降级为标准库 zipfile 构造 OOXML；
5. 脚本基于相对路径动态定位，支持任意工作目录或隔离环境下一键执行。
"""

import os
import sys
import json
import zipfile
import io
import argparse
from pathlib import Path
from typing import Dict, Any, List, Optional

try:
    import docx
    from docx.shared import Pt, Cm
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    DOCX_AVAILABLE = True
except ImportError:
    DOCX_AVAILABLE = False


def create_minimal_synthetic_docx(output_path: Path) -> Path:
    """
    生成微型、标准合规的教学用 DOCX 模板文件。
    优先使用 python-docx 设置规范几何与大纲层级；若未安装则使用标准库 zipfile 回退构建。
    """
    output_path.parent.mkdir(parents=True, exist_ok=True)

    if DOCX_AVAILABLE:
        doc = docx.Document()
        sec = doc.sections[0]
        sec.page_width = Cm(21.0)
        sec.page_height = Cm(29.7)
        sec.top_margin = Cm(2.5)
        sec.bottom_margin = Cm(2.5)
        sec.left_margin = Cm(3.0)
        sec.right_margin = Cm(2.5)

        # 默认样式字体
        normal_style = doc.styles['Normal']
        normal_style.font.name = 'Times New Roman'
        normal_style.font.size = Pt(10.5)

        # 标题与元数据
        p_title = doc.add_paragraph()
        p_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r_title = p_title.add_run("[合成教学样例] 简牍形制与出土文献数字化规范模板")
        r_title.font.size = Pt(16)
        r_title.font.bold = True

        p_meta = doc.add_paragraph("研究生：{{STUDENT_NAME}}  学号：{{STUDENT_ID}}  指导教师：{{SUPERVISOR_NAME}}  院系：{{DEPARTMENT}}")
        p_meta.alignment = WD_ALIGN_PARAGRAPH.CENTER

        # 第一章
        doc.add_heading("第一章 绪论与研究背景", level=1)
        doc.add_paragraph("出土简牍文书的数字化整理是数字人文与先秦秦汉历史考据的基础工程。")

        # 第二章（受保护章节）
        doc.add_heading("第二章 国内外研究现状与学术史考据", level=1)
        doc.add_paragraph("本章系导师签署确认之基准考据章节，全流程执行保护性隔离与Opaque防篡改校验。")

        # 第三章
        doc.add_heading("第三章 研究方案与技术路线", level=1)
        doc.add_paragraph("本研究采用轻量CLI管道工具，实现规范解构与实体采录转换。")

        doc.save(str(output_path))
        return output_path

    # 回退方案：标准库 zipfile 构建合规 OOXML
    content_types_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">\n'
        '  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>\n'
        '  <Default Extension="xml" ContentType="application/xml"/>\n'
        '  <Override PartName="/word/document.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>\n'
        '  <Override PartName="/word/styles.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>\n'
        '</Types>'
    )

    rels_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">\n'
        '  <Relationship Id="rId1" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
        'Target="word/document.xml"/>\n'
        '</Relationships>'
    )

    styles_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
        '<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">\n'
        '  <w:docDefaults>\n'
        '    <w:rPrDefault>\n'
        '      <w:rPr>\n'
        '        <w:rFonts w:ascii="Times New Roman" w:eastAsia="SimSun" w:hAnsi="Times New Roman"/>\n'
        '        <w:sz w:val="21"/>\n'
        '      </w:rPr>\n'
        '    </w:rPrDefault>\n'
        '  </w:docDefaults>\n'
        '  <w:style w:type="paragraph" w:default="1" w:styleId="Normal">\n'
        '    <w:name w:val="Normal"/>\n'
        '    <w:qFormat/>\n'
        '  </w:style>\n'
        '  <w:style w:type="paragraph" w:styleId="Heading1">\n'
        '    <w:name w:val="heading 1"/>\n'
        '    <w:basedOn w:val="Normal"/>\n'
        '    <w:qFormat/>\n'
        '    <w:pPr><w:outlineLvl w:val="0"/></w:pPr>\n'
        '    <w:rPr><w:b/><w:sz w:val="32"/></w:rPr>\n'
        '  </w:style>\n'
        '</w:styles>'
    )

    doc_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">\n'
        '  <w:body>\n'
        '    <w:p><w:pPr><w:jc w:val="center"/></w:pPr>'
        '<w:r><w:rPr><w:b/><w:sz w:val="32"/></w:rPr>'
        '<w:t>[合成教学样例] 简牍形制与出土文献数字化规范模板</w:t></w:r></w:p>\n'
        '    <w:p><w:pPr><w:jc w:val="center"/></w:pPr>'
        '<w:r><w:t>研究生：{{STUDENT_NAME}}  学号：{{STUDENT_ID}}  '
        '指导教师：{{SUPERVISOR_NAME}}  院系：{{DEPARTMENT}}</w:t></w:r></w:p>\n'
        '    <w:p><w:pPr><w:pStyle w:val="Heading1"/><w:outlineLvl w:val="0"/></w:pPr>'
        '<w:r><w:rPr><w:b/><w:sz w:val="28"/></w:rPr>'
        '<w:t>第一章 绪论与研究背景</w:t></w:r></w:p>\n'
        '    <w:p><w:r><w:t>出土简牍文书的数字化整理是数字人文与先秦秦汉历史考据的基础工程。</w:t></w:r></w:p>\n'
        '    <w:p><w:pPr><w:pStyle w:val="Heading1"/><w:outlineLvl w:val="0"/></w:pPr>'
        '<w:r><w:rPr><w:b/><w:sz w:val="28"/></w:rPr>'
        '<w:t>第二章 国内外研究现状与学术史考据</w:t></w:r></w:p>\n'
        '    <w:p><w:r><w:t>本章系导师签署确认之基准考据章节，全流程执行保护性隔离与Opaque防篡改校验。</w:t></w:r></w:p>\n'
        '    <w:p><w:pPr><w:pStyle w:val="Heading1"/><w:outlineLvl w:val="0"/></w:pPr>'
        '<w:r><w:rPr><w:b/><w:sz w:val="28"/></w:rPr>'
        '<w:t>第三章 研究方案与技术路线</w:t></w:r></w:p>\n'
        '    <w:p><w:r><w:t>本研究采用轻量CLI管道工具，实现规范解构与实体采录转换。</w:t></w:r></w:p>\n'
        '    <w:sectPr>\n'
        '      <w:pgSz w:w="11906" w:h="16838"/>\n'
        '      <w:pgMar w:top="1417" w:right="1417" w:bottom="1417" w:left="1701"/>\n'
        '    </w:sectPr>\n'
        '  </w:body>\n'
        '</w:document>'
    )

    with zipfile.ZipFile(output_path, 'w', compression=zipfile.ZIP_DEFLATED) as z:
        z.writestr('[Content_Types].xml', content_types_xml)
        z.writestr('_rels/.rels', rels_xml)
        z.writestr('word/styles.xml', styles_xml)
        z.writestr('word/document.xml', doc_xml)

    return output_path


def create_synthetic_slips_catalog(output_path: Path) -> Path:
    """
    生成微型合成出土文献简牍采录台账 (JSONL)。
    遵循学术防伪准则：
    1. 严格区分一手原始数据 (raw_text, find_layer, size_cm) 与研究者标注 (scholar_tag, text_review_status)；
    2. 包含 1 项非实体排除木块 (NON_SLIP_EXCLUDED)，演示采录清洗分类；
    3. 严格留白缺图项目 (plate_no: "")，坚决不脑补或编造图版；
    4. 明确标注 is_synthetic: True，绝不冒充考古出土文物实测数据。
    """
    slips: List[Dict[str, Any]] = [
        {
            "slip_id": "SLIP-001",
            "catalogue_status": "TABLE_PRESENT",
            "find_layer": "T101:③",
            "size_cm": "23.0×1.5×0.2",
            "character_count": 10,
            "preservation": "简身完整，墨迹清晰可辨",
            "plate_no": "图版01（红外）",
            "text_print_page": 12,
            "table_print_page": 45,
            "material_review_status": "PAGE_CHECKED",
            "text_review_status": "PAGE_CHECKED",
            "reading_text": "六月丙子朔癸未发卒",
            "raw_text": "六月丙子朔癸未发卒",
            "scholar_tag": "纪年文书简",
            "is_synthetic": True,
            "synthetic_disclaimer": "SYNTHETIC_PEDAGOGICAL_FIXTURE"
        },
        {
            "slip_id": "SLIP-002",
            "catalogue_status": "TABLE_PRESENT",
            "find_layer": "T101:③",
            "size_cm": "22.8×1.4×0.2",
            "character_count": 8,
            "preservation": "上端微残，下端完整",
            "plate_no": "图版02",
            "text_print_page": 12,
            "table_print_page": 45,
            "material_review_status": "PAGE_CHECKED",
            "text_review_status": "OCR_DRAFT",
            "reading_text": "市租钱百廿入官",
            "raw_text": "市租钱百廿入官",
            "scholar_tag": "赋税会计简",
            "is_synthetic": True,
            "synthetic_disclaimer": "SYNTHETIC_PEDAGOGICAL_FIXTURE"
        },
        {
            "slip_id": "SLIP-003",
            "catalogue_status": "TABLE_PRESENT",
            "find_layer": "T102:②",
            "size_cm": "18.0×1.5×0.2",
            "character_count": 6,
            "preservation": "首尾皆残，字迹部分漫漶",
            "plate_no": "",  # 真实缺图，空字段如实留空，严禁脑补伪造
            "text_print_page": 13,
            "table_print_page": 46,
            "material_review_status": "PAGE_CHECKED",
            "text_review_status": "PAGE_CHECKED",
            "reading_text": "廪米五石令史",
            "raw_text": "廪米五石令史",
            "scholar_tag": "仓储调拨简",
            "is_synthetic": True,
            "synthetic_disclaimer": "SYNTHETIC_PEDAGOGICAL_FIXTURE"
        },
        {
            "slip_id": "BLOCK-001",
            "catalogue_status": "NON_SLIP_EXCLUDED",
            "find_layer": "T102:②",
            "size_cm": "5.5×3.2×1.0",
            "character_count": 0,
            "preservation": "朽坏残木一块，无文字",
            "plate_no": "",
            "text_print_page": 13,
            "table_print_page": 46,
            "material_review_status": "PAGE_CHECKED",
            "text_review_status": "PAGE_CHECKED",
            "reading_text": "清洗后核定为无字残木块，非成简，依规剔除并留痕。",
            "raw_text": "朽坏残木一块，无文字",
            "scholar_tag": "排除杂项",
            "is_synthetic": True,
            "synthetic_disclaimer": "SYNTHETIC_PEDAGOGICAL_FIXTURE"
        }
    ]

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        for item in slips:
            f.write(json.dumps(item, ensure_ascii=False) + "\n")

    return output_path


def create_synthetic_bibliographic_records(output_path: Path) -> Path:
    """
    生成微型合成文献题录文本 (RefWorks 格式)。
    遵循学术防伪准则：
    1. 标题与来源显式标注 [合成教学样例] 与 SYNTHETIC_PEDAGOGICAL_FIXTURE，绝不混入真实论文；
    2. 作者采用张测试、李演示等明确虚拟名；
    3. 条目2缺失引文条目 (CR)，如实留空，绝不隐蔽编造假引文；
    4. 条目3为条目1的网络首发版本，用于验证 PRISMA 版本查重去重机制。
    """
    records_content = (
        "RT Journal Article\n"
        "SR 1\n"
        "A1 张测试;李演示\n"
        "AD 示范大学人文学院, 北京 100000;\n"
        "T1 [合成教学样例] 数字化简牍文书信息建模与规范构建\n"
        "JF 教学演示学报\n"
        "YR 2024\n"
        "vo 12\n"
        "IS 2\n"
        "OP 45-58\n"
        "K1 简牍文书;信息建模;出土文献;数字人文\n"
        "AB 本篇为教学专用合成文献题录，展示基于规范模式的出土简牍数字化信息建模流程。\n"
        "SN 1000-0001\n"
        "CN 11-0001/G2\n"
        "LA 中文;\n"
        "DS SYNTHETIC_PEDAGOGICAL_FIXTURE\n"
        "CR 王示范. 古文献数字化导论[M]. 北京: 演示出版社, 2020: 10-30.\n\n"
        "RT Journal Article\n"
        "SR 2\n"
        "A1 王样本\n"
        "AD 示范研究院数字人文中心, 上海 200000;\n"
        "T1 [合成教学样例] 跨模态历史文献计量图谱的可视化审计\n"
        "JF 教学演示学报\n"
        "YR 2024\n"
        "vo 12\n"
        "IS 3\n"
        "OP 75-88\n"
        "K1 文献计量;知识图谱;学术防伪\n"
        "AB 本篇为教学专用合成文献题录，重点演示数据去重与学术真实性审计。本题录无参考文献，如实留空，不编造假CR。\n"
        "SN 1000-0001\n"
        "CN 11-0001/G2\n"
        "LA 中文;\n"
        "DS SYNTHETIC_PEDAGOGICAL_FIXTURE\n\n"
        "RT Journal Article\n"
        "SR 3\n"
        "A1 张测试;李演示\n"
        "AD 示范大学人文学院, 北京 100000;\n"
        "T1 [合成教学样例] 数字化简牍文书信息建模与规范构建\n"
        "JF 教学演示学报(网络首发)\n"
        "YR 2024\n"
        "OP 1-15\n"
        "K1 简牍文书;信息建模;出土文献\n"
        "AB 本篇为条目1同名网络首发预发本，用于测试 PRISMA 查重与异本版本合并机制。\n"
        "SN 1000-0001\n"
        "CN 11-0001/G2\n"
        "LA 中文;\n"
        "DS SYNTHETIC_PEDAGOGICAL_FIXTURE\n"
    )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(records_content, encoding="utf-8")
    return output_path


def create_synthetic_revisions_config(output_path: Path) -> Path:
    """
    生成微型 OOXML 保护性修订配置 (JSON)，用于 S09 句级批注演练。
    锁定第二章受保护区间，仅在非受保护段落执行句级修改与注入批注。
    """
    config_data = {
        "heading_start": "第二章 国内外研究现状与学术史考据",
        "heading_end": "第三章 研究方案与技术路线",
        "revisions": [
            {
                "paragraph": 3,
                "kind": "修改",
                "old": "出土简牍文书的数字化整理是数字人文与先秦秦汉历史考据的基础工程。",
                "new": "出土简牍文书的规范化采录是数字人文与早期文明多重证据考据的核心基底。",
                "reason": "教学演示：句级学术表达规范化修改",
                "author": "TeachingReviewer"
            }
        ]
    }

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(config_data, ensure_ascii=False, indent=2), encoding="utf-8")
    return output_path


def generate_all_synthetic_fixtures(output_dir: Path) -> Dict[str, str]:
    """生成全部可公开教学合成数据包并返回文件路径字典"""
    output_dir.mkdir(parents=True, exist_ok=True)

    docx_path = create_minimal_synthetic_docx(output_dir / "synthetic_template.docx")
    slips_path = create_synthetic_slips_catalog(output_dir / "synthetic_slips.jsonl")
    records_path = create_synthetic_bibliographic_records(output_dir / "synthetic_records.txt")
    config_path = create_synthetic_revisions_config(output_dir / "revisions_config.json")

    return {
        "docx_template": str(docx_path),
        "slips_catalog": str(slips_path),
        "bibliographic_records": str(records_path),
        "revisions_config": str(config_path)
    }


def main():
    parser = argparse.ArgumentParser(
        description="出土文献与数字人文全流程教学合成数据生成器 (generate_synthetic_data.py)"
    )
    script_dir = Path(__file__).resolve().parent
    default_out = script_dir / "fixtures"

    parser.add_argument(
        "--output-dir", "-o",
        type=Path,
        default=default_out,
        help=f"生成测试数据的目标目录 (默认: {default_out})"
    )
    args = parser.parse_args()

    print(f"[*] 正在生成教学合成测试数据至: {args.output_dir}")
    manifest = generate_all_synthetic_fixtures(args.output_dir)
    for k, v in manifest.items():
        size = os.path.getsize(v)
        print(f"  - [{k}] {os.path.basename(v)} ({size} bytes)")
    print("[*] 全部合成数据生成完毕，严谨脱敏且无私有依赖。")


if __name__ == "__main__":
    main()

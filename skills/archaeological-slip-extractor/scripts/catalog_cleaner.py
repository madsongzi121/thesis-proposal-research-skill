#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
出土文献与简牍整理本采录台账校验与清洗工具 (Catalog Cleaner)
模块名称: archaeological-slip-extractor / scripts/catalog_cleaner.py

功能职责:
1. 规范简牍、金石铭文等多源出土文物的逐件采录台账（简号/器号、层位、尺寸、形制、图版索引、释文考订）。
2. 执行主键唯一性校验与分号简（如 021-1/021-2）合法性结构化处理。
3. 严谨隔离非实体排除杂项（如木块/木片/木棍），生成独立的排除实体台账，杜绝混入出土简牍总数。
4. 编号离散度与健全性审查（Sanity Check）：区分最大编号、编号缺口与实际有效总数，杜绝将旧编号最大值误作实存文物总数。
5. 图版缺失与多面图规范化：严格标打 IMAGE_MISSING_IN_PLATES，禁止脑补图片或误判实物不存在；结构化记录阳面、阴面、红外等多面图版。
6. 残断与缀合状态识别：自动标打 FRAGMENT_PENDING_JOIN、FRAGMENT_CONJOINABLE 等残断状态。
7. 整理本印刷页码与 PDF 物理页码双轨映射校验（印刷页 + 偏移量 = PDF 物理页）。
8. 审核状态多层分离（材料数据审核 vs 释文校订审核）：严格执行学术引用防伪门禁，OCR 机器初录正文严禁自动升级为可引用学术定论。
"""

import argparse
import csv
import json
import os
import re
import sys
from typing import Any, Dict, List, Optional, Set, Tuple


# ----------------------------------------------------------------------
# 规范枚举与词表定义
# ----------------------------------------------------------------------

# 实体台账状态
STATUS_TABLE_PRESENT = "TABLE_PRESENT"           # 登记表实存木简
STATUS_NON_SLIP_EXCLUDED = "NON_SLIP_EXCLUDED"   # 非木简杂项（排除）
STATUS_FRAGMENT_ONLY = "FRAGMENT_ONLY"           # 独立碎片（非成简）

# 图像状态
IMG_STATUS_PRESENT = "PRESENT"                               # 图版完整存在
IMG_STATUS_MISSING = "IMAGE_MISSING_IN_PLATES"               # 图版缺失（整理本未附照片）
IMG_STATUS_MULTI_SURFACE = "MULTI_SURFACE"                   # 同一件含多面图（正面、背面、侧面等）
IMG_STATUS_INFRARED_ONLY = "INFRARED_ONLY"                   # 仅红外图
IMG_STATUS_COLOR_ONLY = "COLOR_ONLY"                         # 仅彩色正光图

# 残断与缀合状态
FRAG_COMPLETE = "COMPLETE"                                   # 基本完整
FRAG_PENDING_JOIN = "FRAGMENT_PENDING_JOIN"                 # 残断待缀合 / 分段可拼接
FRAG_UNCONJOINABLE = "FRAGMENT_UNCONJOINABLE"               # 残断不可拼接
FRAG_UNVERIFIED = "FRAGMENT_UNVERIFIED"                     # 残断未经证实 / 存疑未核
FRAG_NOT_STATED = "NOT_STATED"                               # 未显式声明

# 审核状态词表（对齐项目字段冻结契约）
WORKFLOW_REVIEW_STATUSES = {
    "not_started",
    "working",
    "needs_source",
    "needs_second_check",
    "accepted",
    "rejected",
    "MACHINE_DRAFT",
    "OCR_DRAFT",
    "PAGE_CHECKED",
    "SECOND_CHECKED"
}

# 认定为已核验（可用于学术主张）的审核状态
VERIFIED_STATUSES = {"PAGE_CHECKED", "SECOND_CHECKED", "accepted"}


class CatalogCleaner:
    """出土文献逐件采录台账清洗与校验核心类"""

    def __init__(
        self,
        exclude_ids: Optional[Set[str]] = None,
        exclude_status_values: Optional[Set[str]] = None,
        expected_total: Optional[int] = None,
        page_offset: Optional[int] = None,
        missing_plate_ids: Optional[Set[str]] = None,
        allow_unverified_claims: bool = False,
        strict: bool = False,
        default_source_id: str = "SRC:S001",
        is_synthetic: bool = False
    ):
        self.exclude_ids = {str(i).strip().zfill(3) if str(i).strip().isdigit() else str(i).strip() for i in (exclude_ids or set())}
        self.exclude_status_values = {s.strip().upper() for s in (exclude_status_values or set())}
        self.expected_total = expected_total
        self.page_offset = page_offset
        self.missing_plate_ids = {str(i).strip().zfill(3) if str(i).strip().isdigit() else str(i).strip() for i in (missing_plate_ids or set())}
        self.allow_unverified_claims = allow_unverified_claims
        self.strict = strict
        self.default_source_id = default_source_id
        self.is_synthetic = is_synthetic

        # 校验过程中记录的信息
        self.errors: List[Dict[str, Any]] = []
        self.warnings: List[Dict[str, Any]] = []
        self.audit_log: List[str] = []

    def clean_and_verify(
        self,
        raw_records: List[Dict[str, Any]]
    ) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], Dict[str, Any]]:
        """
        核心清洗与校验管道。
        返回: (clean_records, excluded_records, report)
        """
        self.errors.clear()
        self.warnings.clear()
        self.audit_log.clear()

        if not raw_records:
            self._record_error("EMPTY_INPUT", "输入数据为空，未找到任何台账记录。")
            report = self._build_report([], [], raw_records)
            return [], [], report

        # 步骤 1: 初步字段标准化与 ID 格式化
        normalized_records = []
        for idx, row in enumerate(raw_records):
            norm = self._normalize_record(row, idx)
            normalized_records.append(norm)

        # 步骤 2: 主键唯一性检查
        seen_ids: Dict[str, int] = {}
        for row in normalized_records:
            sid = row["slip_id"]
            if not sid:
                self._record_error("MISSING_SLIP_ID", f"第 {row['_source_row_index']} 行缺少有效 slip_id/简号标识符。")
                continue
            if sid in seen_ids:
                self._record_error(
                    "DUPLICATE_SLIP_ID",
                    f"发现重复简号/器号 '{sid}'（分别见第 {seen_ids[sid]} 行与第 {row['_source_row_index']} 行）。出土文物台账主键必须唯一。"
                )
            else:
                seen_ids[sid] = row["_source_row_index"]

        # 步骤 3: 排除项分离（木块/木片/非简杂项）
        clean_records: List[Dict[str, Any]] = []
        excluded_records: List[Dict[str, Any]] = []

        for row in normalized_records:
            is_excluded, reason = self._is_excluded(row)
            if is_excluded:
                row["catalogue_status"] = STATUS_NON_SLIP_EXCLUDED
                row["exclusion_reason"] = reason
                excluded_records.append(row)
            else:
                if row.get("catalogue_status") not in (STATUS_TABLE_PRESENT, STATUS_FRAGMENT_ONLY):
                    row["catalogue_status"] = STATUS_TABLE_PRESENT
                clean_records.append(row)

        # 步骤 4: 编号离散度与健全度核验（Sanity Check）
        self._check_number_sanity(clean_records, excluded_records)

        # 步骤 5: 图版缺失与多面图规范化
        for row in clean_records:
            self._process_image_plate_status(row)

        # 步骤 6: 残断与缀合状态识别
        for row in clean_records:
            self._process_fragment_status(row)

        # 步骤 7: 印刷页与 PDF 物理页双轨偏移校验
        if self.page_offset is not None:
            for row in clean_records:
                self._process_page_offsets(row)

        # 步骤 8: 审核状态多层分离与学术防伪门禁
        for row in clean_records:
            self._process_review_status_and_guard(row)

        # 步骤 9: 预期总数核定（若配置）
        if self.expected_total is not None:
            actual_count = len(clean_records)
            if actual_count != self.expected_total:
                msg = (
                    f"实体总数健全性核定失败：预期有效实体 {self.expected_total} 枚，"
                    f"实际清洗出 {actual_count} 枚（另排除非实体杂项 {len(excluded_records)} 项）。"
                )
                if self.strict:
                    self._record_error("SLIP_COUNT_SANITY_CHECK_FAILED", msg)
                else:
                    self._record_warning("SLIP_COUNT_SANITY_CHECK_MISMATCH", msg)

        # 生成审计报表
        report = self._build_report(clean_records, excluded_records, raw_records)

        if self.strict and self.errors:
            error_details = "\n".join([f"[{e['code']}] {e['message']}" for e in self.errors])
            raise ValueError(f"台账校验失败（严格模式触发中断）:\n{error_details}")

        return clean_records, excluded_records, report

    def _normalize_record(self, raw: Dict[str, Any], idx: int) -> Dict[str, Any]:
        """将原始输入字典标准化为统一字段形态"""
        r: Dict[str, Any] = {}
        r["_source_row_index"] = idx + 1

        # 1. 简号 / 器号主键标准化 (slip_id)
        raw_id = (
            raw.get("slip_id") or raw.get("slip_no") or raw.get("id") or
            raw.get("简号") or raw.get("器号") or ""
        )
        raw_id_str = str(raw_id).strip()
        # 处理补零：纯数字三位补零，分号简如 021-1 保持前缀三位补零
        if raw_id_str.isdigit():
            norm_id = raw_id_str.zfill(3)
            is_sub = False
            base_id = norm_id
        elif "-" in raw_id_str:
            parts = raw_id_str.split("-", 1)
            prefix = parts[0].zfill(3) if parts[0].isdigit() else parts[0]
            norm_id = f"{prefix}-{parts[1]}"
            is_sub = True
            base_id = prefix
        else:
            norm_id = raw_id_str
            is_sub = False
            base_id = raw_id_str

        r["slip_id"] = norm_id
        r["is_sub_id"] = is_sub
        r["base_id"] = base_id
        r["source_id"] = str(raw.get("source_id") or self.default_source_id).strip()

        # 2. 状态字段
        r["catalogue_status"] = str(raw.get("catalogue_status") or "").strip()

        # 3. 考古出土语境与本体参数
        r["find_layer"] = str(
            raw.get("find_layer_page_checked") or raw.get("find_layer") or
            raw.get("find_layer_ocr") or raw.get("层位") or ""
        ).strip()
        r["size_cm"] = str(
            raw.get("size_cm_page_checked_correction") or raw.get("size_cm") or
            raw.get("size_cm_ocr") or raw.get("尺寸") or ""
        ).strip()
        r["character_count"] = str(
            raw.get("character_count_page_checked") or raw.get("character_count") or
            raw.get("character_count_ocr") or raw.get("字数") or ""
        ).strip()
        r["preservation"] = str(
            raw.get("preservation_page_checked") or raw.get("preservation") or
            raw.get("preservation_ocr") or raw.get("保存状况") or ""
        ).strip()

        # 4. 图版与图像信息
        r["plate_no"] = str(
            raw.get("plate_no_page_checked") or raw.get("plate_no") or
            raw.get("plate_no_ocr") or raw.get("图版号") or ""
        ).strip()
        r["plate_print_page"] = self._safe_int(raw.get("plate_print_page") or raw.get("图版印刷页"))
        r["plate_pdf_page"] = self._safe_int(raw.get("plate_pdf_page") or raw.get("图版PDF页"))
        r["image_status"] = str(raw.get("image_status") or "").strip()
        r["has_image"] = True  # 初始默认，后续通过图版判定函数覆写

        # 5. 释文与考释
        r["reading_text"] = str(
            raw.get("reading_text") or raw.get("reading_page_checked") or
            raw.get("释文") or raw.get("incipit_ocr") or ""
        ).strip()
        r["incipit"] = str(raw.get("incipit") or raw.get("incipit_ocr") or raw.get("简首字") or "").strip()
        r["scholarly_notes"] = str(raw.get("scholarly_notes") or raw.get("考释意见") or "").strip()
        r["variant_readings"] = raw.get("variant_readings") or []

        # 6. 页码定位与双轨机制
        r["text_print_page"] = self._safe_int(raw.get("text_print_page") or raw.get("文字印刷页"))
        r["text_pdf_page"] = self._safe_int(raw.get("text_pdf_page") or raw.get("文字PDF页"))
        r["table_print_page"] = self._safe_int(raw.get("table_print_page") or raw.get("登记表印刷页"))
        r["table_pdf_page"] = self._safe_int(raw.get("table_pdf_page") or raw.get("登记表PDF页"))

        # 7. 审核状态（多层独立）
        r["material_review_status"] = str(raw.get("material_review_status") or "MACHINE_DRAFT").strip()
        r["text_review_status"] = str(raw.get("text_review_status") or "OCR_DRAFT").strip()
        r["review_status"] = str(raw.get("review_status") or "working").strip()
        r["use_for_historical_claims"] = False  # 默认保守，在防伪门禁中判定

        return r

    def _is_excluded(self, record: Dict[str, Any]) -> Tuple[bool, str]:
        """判定该记录是否属于非实体排除项"""
        sid = record["slip_id"]
        cat_status = record.get("catalogue_status", "").upper()

        # 1. 显式 ID 排除列表
        if sid in self.exclude_ids or record.get("base_id") in self.exclude_ids:
            return True, f"简号/旧编号 {sid} 位于指定排除名单（如非木简木块/木片/杂项）"

        # 2. 显式排除状态
        if cat_status in self.exclude_status_values:
            return True, f"台账状态显式标注为排除状态: {cat_status}"

        if cat_status in ("NON_SLIP_OLD_NUMBER", "NON_SLIP_EXCLUDED", "EXCLUDED"):
            return True, f"台账状态为已知排除枚举: {cat_status}"

        # 3. 释文或保存状况中明确说明清洗后确认为木块木片
        text_content = f"{record.get('reading_text', '')} {record.get('preservation', '')}"
        if "非木簡" in text_content or "非木简" in text_content or "木块，非木简" in text_content:
            return True, "文本直接载明经清洗后确定为木片/木块，非木简"

        return False, ""

    def _check_number_sanity(
        self,
        clean_records: List[Dict[str, Any]],
        excluded_records: List[Dict[str, Any]]
    ) -> None:
        """健全性检查：检查编号离散度、最大编号与实际总数，防止将最大编号混同为出土总数"""
        clean_ids = [r["slip_id"] for r in clean_records]
        num_clean = len(clean_records)
        num_excluded = len(excluded_records)

        # 提取纯数字主编号
        numeric_ids = []
        for r in clean_records + excluded_records:
            base = r.get("base_id") or r.get("slip_id")
            if base and base.isdigit():
                numeric_ids.append(int(base))

        if numeric_ids:
            max_num = max(numeric_ids)
            min_num = min(numeric_ids)
            total_slots = max_num - min_num + 1

            # 关键审计点：如果最大编号明显大于有效木简总数（如 158 vs 136）
            if max_num > num_clean:
                gap = max_num - (num_clean + num_excluded)
                note = (
                    f"编号健全性审计记录: 最大编号为 {max_num}，当前有效木简实体为 {num_clean} 枚，"
                    f"排除非简杂项 {num_excluded} 项。最大编号与实体总数存在客观差值 ({max_num} > {num_clean})。"
                )
                self.audit_log.append(note)
                if gap > 0:
                    self._record_warning(
                        "DISCRETE_NUMBER_GAP",
                        f"编号区间 [{min_num}, {max_num}] 存在 {gap} 处旧编号空缺/未对齐项。"
                        "严禁将最大编号等同于出土总数，旧编号缺口不得擅自重新顺番编号。"
                    )

    def _process_image_plate_status(self, record: Dict[str, Any]) -> None:
        """规范化图版缺失、多面图及图像状态"""
        sid = record["slip_id"]
        plate_no = record.get("plate_no", "").strip()

        # 1. 判定是否为图版缺失
        is_missing = False
        if sid in self.missing_plate_ids or record.get("base_id") in self.missing_plate_ids:
            is_missing = True
        elif not plate_no or plate_no in ("无", "無", "NONE", "IMAGE_MISSING_IN_PLATES", "缺", "-", "—"):
            is_missing = True

        if is_missing:
            record["image_status"] = IMG_STATUS_MISSING
            record["has_image"] = False
            # 强化标记：图版号标准化说明
            if not record.get("plate_no") or record["plate_no"] in ("无", "無", "NONE", "-", "—"):
                record["plate_no"] = "IMAGE_MISSING_IN_PLATES"
            self.audit_log.append(f"简号 {sid}: 图版缺失，已标打 IMAGE_MISSING_IN_PLATES，严禁补造虚假图版。")
            return

        # 2. 判定多面图与多图版
        multi_keywords = ["正面", "背面", "阳面", "阴面", "侧面", "红外", "正反", "两面", "、", ",", "，"]
        if any(k in plate_no for k in multi_keywords):
            record["image_status"] = IMG_STATUS_MULTI_SURFACE
            record["has_image"] = True
            # 细分红外
            if "红外" in plate_no and not ("彩" in plate_no or "正光" in plate_no):
                record["image_status_detail"] = "INFRARED_ONLY"
            elif "彩" in plate_no and not "红外" in plate_no:
                record["image_status_detail"] = "COLOR_ONLY"
            else:
                record["image_status_detail"] = "MULTI_SURFACE_VIEWS"
        else:
            record["image_status"] = IMG_STATUS_PRESENT
            record["has_image"] = True

    def _process_fragment_status(self, record: Dict[str, Any]) -> None:
        """基于保存状况描述与既有标注，识别残断待缀合状态（严格排除否定语与未经证实语境）"""
        pres = record.get("preservation", "")
        # 1. 显式否定拼接/缀合：不可拼接、不能拼接、无法拼接、不可进行拼接、不可缀合等
        if re.search(r"(不可拼接|不能拼接|无法拼接|无从拼接|不可缀合|不能缀合|无法缀合|无拼接可能|不可拼合|无法拼合|不可进行拼接|不能进行拼接|无法进行拼接)", pres):
            record["fragment_status"] = FRAG_UNCONJOINABLE
        # 2. 未经证实/存疑前缀：否定确定性缀合，严禁作可拼接
        elif re.search(r"(未经证实|未证实|存疑未证实|尚难证实|未经考证|存疑)", pres):
            record["fragment_status"] = FRAG_UNVERIFIED
        # 3. 肯定性待缀合/可拼接：必须确保不含否定与存疑修饰
        elif re.search(r"(\d+段.*?(?<!不)(?<!无)(?<!未)可拼接|(?<!不)(?<!无)(?<!未)可拼接|待缀合|残片可缀|可缀合)", pres) and not re.search(r"(不|无|未|难|否).*?(拼接|缀合)", pres):
            record["fragment_status"] = FRAG_PENDING_JOIN
        elif re.search(r"(基本完整|完整|存全简)", pres):
            record["fragment_status"] = FRAG_COMPLETE
        elif re.search(r"(残缺|残断|残长|首尾皆残|仅存)", pres):
            record["fragment_status"] = "FRAGMENT_INCOMPLETE"
        else:
            record["fragment_status"] = FRAG_NOT_STATED

    def _process_page_offsets(self, record: Dict[str, Any]) -> None:
        """双轨页码偏移校验（印刷页 vs PDF 物理页）"""
        offset = self.page_offset
        assert offset is not None

        # 校验并补齐文字页
        t_print = record.get("text_print_page")
        t_pdf = record.get("text_pdf_page")
        if t_print is not None:
            expected_pdf = t_print + offset
            if t_pdf is not None and t_pdf != expected_pdf:
                self._record_warning(
                    "PAGE_OFFSET_MISMATCH",
                    f"简号 {record['slip_id']} 文字页偏移不符: 印刷页 {t_print} + 偏移 {offset} = {expected_pdf}，但记录显示为 PDF 第 {t_pdf} 页。"
                )
            elif t_pdf is None:
                record["text_pdf_page"] = expected_pdf

        # 校验并补齐登记表页
        tb_print = record.get("table_print_page")
        tb_pdf = record.get("table_pdf_page")
        if tb_print is not None:
            expected_tb_pdf = tb_print + offset
            if tb_pdf is not None and tb_pdf != expected_tb_pdf:
                self._record_warning(
                    "PAGE_OFFSET_MISMATCH",
                    f"简号 {record['slip_id']} 登记表页偏移不符: 印刷页 {tb_print} + 偏移 {offset} = {expected_tb_pdf}，但记录显示为 PDF 第 {tb_pdf} 页。"
                )
            elif tb_pdf is None:
                record["table_pdf_page"] = expected_tb_pdf

    def _process_review_status_and_guard(self, record: Dict[str, Any]) -> None:
        """
        审核状态分离与学术引用防伪门禁:
        1. 区分材料审核 (material_review_status) 与释文校订审核 (text_review_status)。
        2. 若释文处于机器初录状态 (MACHINE_DRAFT / OCR_DRAFT)，严禁设定 use_for_historical_claims = True。
        """
        t_rev = record.get("text_review_status", "OCR_DRAFT")
        m_rev = record.get("material_review_status", "MACHINE_DRAFT")

        # 规范化值域
        if t_rev not in WORKFLOW_REVIEW_STATUSES:
            self._record_warning(
                "UNKNOWN_TEXT_REVIEW_STATUS",
                f"简号 {record['slip_id']} 的 text_review_status '{t_rev}' 未在标准工作流词表中。"
            )
        if m_rev not in WORKFLOW_REVIEW_STATUSES:
            self._record_warning(
                "UNKNOWN_MATERIAL_REVIEW_STATUS",
                f"简号 {record['slip_id']} 的 material_review_status '{m_rev}' 未在标准工作流词表中。"
            )

        # 门禁判据：仅当释文经核验通过，才准许用于学术史实定论引用
        if t_rev in VERIFIED_STATUSES:
            record["use_for_historical_claims"] = True
        else:
            record["use_for_historical_claims"] = False
            # 如果配置不允许未校审草稿被引用，强制设为 False
            if self.allow_unverified_claims:
                record["use_for_historical_claims"] = True
                self._record_warning(
                    "UNVERIFIED_CLAIM_ALLOWED_BY_PARAM",
                    f"简号 {record['slip_id']}: 用户显式传参允许未校定初录用于学术论述，请知悉存在释文释读风险！"
                )

    def _build_report(
        self,
        clean_records: List[Dict[str, Any]],
        excluded_records: List[Dict[str, Any]],
        raw_records: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """构建校验与清洗审计报告"""
        missing_images = [r["slip_id"] for r in clean_records if r.get("image_status") == IMG_STATUS_MISSING]
        multi_surface = [r["slip_id"] for r in clean_records if r.get("image_status") == IMG_STATUS_MULTI_SURFACE]
        fragments_pending = [r["slip_id"] for r in clean_records if r.get("fragment_status") == FRAG_PENDING_JOIN]
        fragments_unconjoinable = [r["slip_id"] for r in clean_records if r.get("fragment_status") == FRAG_UNCONJOINABLE]
        fragments_unverified = [r["slip_id"] for r in clean_records if r.get("fragment_status") == FRAG_UNVERIFIED]
        fragments = [r["slip_id"] for r in clean_records if r.get("fragment_status") in (FRAG_PENDING_JOIN, "FRAGMENT_INCOMPLETE", FRAG_UNVERIFIED)]
        unverified_text = [r["slip_id"] for r in clean_records if not r.get("use_for_historical_claims")]

        # 释文审核状态分布
        text_status_dist: Dict[str, int] = {}
        for r in clean_records:
            st = r.get("text_review_status", "UNKNOWN")
            text_status_dist[st] = text_status_dist.get(st, 0) + 1

        material_status_dist: Dict[str, int] = {}
        for r in clean_records:
            st = r.get("material_review_status", "UNKNOWN")
            material_status_dist[st] = material_status_dist.get(st, 0) + 1

        report = {
            "summary": {
                "total_input_rows": len(raw_records),
                "clean_entities_count": len(clean_records),
                "excluded_items_count": len(excluded_records),
                "expected_total": self.expected_total,
                "is_synthetic": self.is_synthetic,
                "passed_validation": len(self.errors) == 0,
                "error_count": len(self.errors),
                "warning_count": len(self.warnings),
            },
            "image_audit": {
                "missing_plate_count": len(missing_images),
                "missing_plate_slip_ids": missing_images,
                "multi_surface_count": len(multi_surface),
                "multi_surface_slip_ids": multi_surface,
            },
            "fragment_audit": {
                "fragment_count": len(fragments),
                "fragment_pending_join_count": len(fragments_pending),
                "fragment_pending_join_slip_ids": fragments_pending,
                "fragment_unconjoinable_count": len(fragments_unconjoinable),
                "fragment_unconjoinable_slip_ids": fragments_unconjoinable,
                "fragment_unverified_count": len(fragments_unverified),
                "fragment_unverified_slip_ids": fragments_unverified,
                "fragment_slip_ids": fragments,
            },
            "review_guard_audit": {
                "text_review_status_distribution": text_status_dist,
                "material_review_status_distribution": material_status_dist,
                "records_allowed_for_historical_claims": len(clean_records) - len(unverified_text),
                "records_blocked_from_historical_claims": len(unverified_text),
            },
            "excluded_entities": [
                {
                    "slip_id": r.get("slip_id"),
                    "reason": r.get("exclusion_reason", "非实体杂项"),
                    "source_row": r.get("_source_row_index")
                }
                for r in excluded_records
            ],
            "errors": self.errors,
            "warnings": self.warnings,
            "audit_log": self.audit_log
        }
        return report

    def _safe_int(self, val: Any) -> Optional[int]:
        if val is None or val == "":
            return None
        try:
            return int(str(val).strip())
        except (ValueError, TypeError):
            return None

    def _record_error(self, code: str, msg: str) -> None:
        self.errors.append({"code": code, "message": msg})

    def _record_warning(self, code: str, msg: str) -> None:
        self.warnings.append({"code": code, "message": msg})


# ----------------------------------------------------------------------
# 文件 I/O 与转换辅助函数
# ----------------------------------------------------------------------

def load_catalog_file(file_path: str) -> List[Dict[str, Any]]:
    """读取 CSV / TSV / JSON / JSONL 台账文件"""
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"文件不存在: {file_path}")

    ext = os.path.splitext(file_path)[1].lower()

    if ext in (".jsonl", ".ndjson"):
        records = []
        with open(file_path, "r", encoding="utf-8-sig") as f:
            for line in f:
                line_str = line.strip()
                if line_str:
                    records.append(json.loads(line_str))
        return records

    if ext == ".json":
        with open(file_path, "r", encoding="utf-8-sig") as f:
            data = json.load(f)
            if isinstance(data, list):
                return data
            elif isinstance(data, dict) and "records" in data:
                return data["records"]
            elif isinstance(data, dict) and "slips" in data:
                return data["slips"]
            else:
                return [data]

    # 默认按 CSV / TSV 处理
    delimiter = "\t" if ext == ".tsv" else ","
    records = []
    with open(file_path, "r", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f, delimiter=delimiter)
        for row in reader:
            # 过滤全空行
            if any(v.strip() for v in row.values() if isinstance(v, str)):
                records.append(dict(row))
    return records


def save_catalog_file(records: List[Dict[str, Any]], file_path: str) -> None:
    """输出 CSV / JSON / JSONL 台账文件"""
    os.makedirs(os.path.dirname(os.path.abspath(file_path)), exist_ok=True)
    ext = os.path.splitext(file_path)[1].lower()

    if ext in (".jsonl", ".ndjson"):
        with open(file_path, "w", encoding="utf-8") as f:
            for r in records:
                # 剔除内部行号辅助键
                clean_r = {k: v for k, v in r.items() if not k.startswith("_")}
                f.write(json.dumps(clean_r, ensure_ascii=False) + "\n")
        return

    if ext == ".json":
        clean_records = [{k: v for k, v in r.items() if not k.startswith("_")} for r in records]
        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(clean_records, f, ensure_ascii=False, indent=2)
        return

    # CSV 输出
    if not records:
        with open(file_path, "w", encoding="utf-8-sig") as f:
            f.write("")
        return

    # 汇总所有列名，确保重要列居前
    field_order = [
        "slip_id", "source_id", "catalogue_status", "is_sub_id", "base_id",
        "find_layer", "size_cm", "character_count", "preservation", "fragment_status",
        "plate_no", "image_status", "has_image", "plate_print_page", "plate_pdf_page",
        "reading_text", "incipit", "scholarly_notes",
        "text_print_page", "text_pdf_page", "table_print_page", "table_pdf_page",
        "material_review_status", "text_review_status", "review_status", "use_for_historical_claims",
        "exclusion_reason"
    ]
    all_keys = set()
    for r in records:
        all_keys.update(r.keys())
    # 过滤辅助内部字段
    all_keys = {k for k in all_keys if not k.startswith("_")}

    ordered_fields = [k for k in field_order if k in all_keys]
    remaining_fields = sorted(list(all_keys - set(ordered_fields)))
    final_fields = ordered_fields + remaining_fields

    with open(file_path, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=final_fields, extrasaction="ignore")
        writer.writeheader()
        for r in records:
            writer.writerow(r)


# ----------------------------------------------------------------------
# CLI 命令行入口
# ----------------------------------------------------------------------

def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="出土文献与简牍整理本逐件采录台账校验与清洗工具 (archaeological-slip-extractor)"
    )
    parser.add_argument("--input", "-i", required=True, help="输入采录台账文件路径 (CSV/TSV/JSON/JSONL)")
    parser.add_argument("--output-clean", "-o", required=True, help="输出清洗后有效实体台账路径 (CSV/JSON/JSONL)")
    parser.add_argument("--output-excluded", "-e", default=None, help="输出排除实体清单路径 (可选，JSONL/CSV/JSON)")
    parser.add_argument("--report-json", "-r", default=None, help="输出数据校验与审计报告 JSON 文件路径")
    parser.add_argument("--exclude-ids", default="", help="指定需要排除的旧编号列表 (逗号分隔，如 '002,014,020')")
    parser.add_argument("--exclude-status-values", default="NON_SLIP_OLD_NUMBER,NON_SLIP_EXCLUDED,EXCLUDED",
                        help="台账中视作排除项的状态值列表 (逗号分隔)")
    parser.add_argument("--expected-total", type=int, default=None,
                        help="预期有效实体总数 (如南越木简基准案例为 136，不写死为通用规则)")
    parser.add_argument("--page-offset", type=int, default=None,
                        help="整理本印刷页与 PDF 物理页的偏移量 (如 +20)")
    parser.add_argument("--missing-plate-ids", default="",
                        help="已知图版缺失的简号列表 (逗号分隔，如 '034,035,093')")
    parser.add_argument("--allow-unverified-claims", action="store_true",
                        help="是否放行未经考释校订的 OCR 机器初录正文直接用于学术引用 (默认禁止，确保学术真实)")
    parser.add_argument("--is-synthetic", action="store_true",
                        help="标记当前数据集为测试/演示合成数据，不作为历史考古真值断言")
    parser.add_argument("--strict", action="store_true",
                        help="严格模式：当存在主键重复、编号健全性核定失败等严重错误时阻断并返回非零退出码")

    return parser.parse_args()


def main() -> int:
    args = parse_args()

    exclude_ids = {x.strip() for x in args.exclude_ids.split(",") if x.strip()}
    exclude_status = {x.strip() for x in args.exclude_status_values.split(",") if x.strip()}
    missing_plate_ids = {x.strip() for x in args.missing_plate_ids.split(",") if x.strip()}

    print(f"[*] 读取采录台账: {args.input}")
    raw_records = load_catalog_file(args.input)
    print(f"[*] 成功加载原始记录 {len(raw_records)} 行")

    cleaner = CatalogCleaner(
        exclude_ids=exclude_ids,
        exclude_status_values=exclude_status,
        expected_total=args.expected_total,
        page_offset=args.page_offset,
        missing_plate_ids=missing_plate_ids,
        allow_unverified_claims=args.allow_unverified_claims,
        strict=args.strict,
        is_synthetic=args.is_synthetic
    )

    try:
        clean_records, excluded_records, report = cleaner.clean_and_verify(raw_records)
    except ValueError as e:
        print(f"[!] 校验失败: {e}", file=sys.stderr)
        return 1

    # 保存有效实体台账
    print(f"[*] 写入有效实体台账 ({len(clean_records)} 件): {args.output_clean}")
    save_catalog_file(clean_records, args.output_clean)

    # 保存排除项台账
    if args.output_excluded:
        print(f"[*] 写入排除项台账 ({len(excluded_records)} 项): {args.output_excluded}")
        save_catalog_file(excluded_records, args.output_excluded)

    # 保存报告
    if args.report_json:
        os.makedirs(os.path.dirname(os.path.abspath(args.report_json)), exist_ok=True)
        with open(args.report_json, "w", encoding="utf-8") as f:
            json.dump(report, f, ensure_ascii=False, indent=2)
        print(f"[*] 写入校验审计报告: {args.report_json}")

    # 控制台打印核心摘要
    print("\n" + "=" * 50)
    print("           采录台账清洗与审计摘要")
    print("=" * 50)
    print(f"原始行数: {report['summary']['total_input_rows']}")
    print(f"清洗后有效实体数: {report['summary']['clean_entities_count']}")
    print(f"排除非实体杂项数: {report['summary']['excluded_items_count']}")
    print(f"图版缺失件数: {report['image_audit']['missing_plate_count']} (标记 IMAGE_MISSING_IN_PLATES)")
    print(f"多面图件数: {report['image_audit']['multi_surface_count']}")
    print(f"残断/待缀合件数: {report['fragment_audit']['fragment_count']}")
    print(f"准许学术引用数: {report['review_guard_audit']['records_allowed_for_historical_claims']}")
    print(f"拦截机器初录未校定数: {report['review_guard_audit']['records_blocked_from_historical_claims']}")
    print(f"错误 (Errors): {report['summary']['error_count']}")
    print(f"警告 (Warnings): {report['summary']['warning_count']}")
    print("=" * 50)

    if report["summary"]["error_count"] > 0:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

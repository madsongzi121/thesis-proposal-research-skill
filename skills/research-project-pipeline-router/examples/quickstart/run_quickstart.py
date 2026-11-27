#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
run_quickstart.py
=================
出土文献与数字人文研究流程可移植端到端纵切实操示例 (Portable Vertical Slice Quickstart)

定位与规范：
1. 自包含可移植：完全解耦宿主工程 tests/ 目录，仅依赖标准解压后的 skills/ 集合；
2. 真实 CLI 纵切：串联 S01(模板逆向) -> S02(简牍清洗) -> S03(题录转换) -> S09(句级批注) / S11(HTML验收) -> S12(路由凭单)；
3. 严格依赖与环境探测：使用当前解释器 sys.executable，动态校验同级技能目录完整性与 Python 依赖；
4. 真实性与防伪治理：空字段不补造、一手原始数据与研究者标注隔离、合成数据显式标明；
5. 证据四分法输出：逐阶段记录物理文件存在性、SHA-256、执行退出码、stdout/stderr、清晰断言与人工复核留痕；
6. 严谨状态门禁：必需阶段失败总体非成功并非零退出，区分布尔必需断言与说明性/待人工复核项，无/坏输出清晰报错不崩溃。
"""

import os
import sys
import json
import hashlib
import shutil
import subprocess
import argparse
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple

# 导入同级合成数据生成器
try:
    from generate_synthetic_data import generate_all_synthetic_fixtures
except ImportError:
    # 兼容直接作为文件执行时的路径加载
    current_dir = Path(__file__).resolve().parent
    sys.path.insert(0, str(current_dir))
    from generate_synthetic_data import generate_all_synthetic_fixtures


def calculate_sha256(filepath: Path) -> str:
    """计算文件的 SHA-256 哈希值"""
    if not filepath.is_file():
        return ""
    h = hashlib.sha256()
    with open(filepath, "rb") as f:
        while chunk := f.read(65536):
            h.update(chunk)
    return h.hexdigest()


class DependencyInspector:
    """运行环境与同级技能集合完整性检测器"""

    REQUIRED_SIBLING_SKILLS = [
        "thesis-spec-deconstructor",
        "archaeological-slip-extractor",
        "bibliographic-retrieval-converter",
        "ooxml-track-annotator",
        "academic-deck-html-builder",
        "research-project-pipeline-router"
    ]

    @classmethod
    def probe_sibling_skills(cls, skills_root: Path) -> Tuple[bool, List[str]]:
        """检测同级专业技能目录是否存在"""
        missing = []
        for s in cls.REQUIRED_SIBLING_SKILLS:
            s_dir = skills_root / s
            if not s_dir.is_dir():
                missing.append(s)
        return len(missing) == 0, missing

    @classmethod
    def probe_python_environment(cls) -> Dict[str, Any]:
        """探测当前解释器及关键可选依赖"""
        report = {
            "python_executable": sys.executable,
            "python_version": sys.version.split()[0],
            "has_docx": False,
            "has_lxml": False
        }
        try:
            import docx  # type: ignore
            report["has_docx"] = True
        except ImportError:
            report["has_docx"] = False

        try:
            import lxml  # type: ignore
            report["has_lxml"] = True
        except ImportError:
            report["has_lxml"] = False

        return report


class PortableQuickstartRunner:
    """可移植纵切流程驱动器"""

    EXPECTED_STAGES = ["S01", "S02", "S03", "S09", "S11", "S12"]

    def __init__(self, output_dir: Path):
        self.script_dir = Path(__file__).resolve().parent
        # 定位 skills/ 根目录 (本脚本位于 skills/research-project-pipeline-router/examples/quickstart/)
        self.skills_root = self.script_dir.parents[2]
        self.output_dir = output_dir
        self.fixtures_dir = output_dir / "fixtures"
        self.stages_output_dir = output_dir / "stage_outputs"
        self.evidence_ledger: Dict[str, Any] = {
            "runner_version": "1.1.0",
            "python_env": DependencyInspector.probe_python_environment(),
            "skills_root": str(self.skills_root.resolve()),
            "stages_executed": [],
            "overall_status": "PENDING"
        }

    def run_command(self, cmd: List[str], desc: str) -> subprocess.CompletedProcess:
        """执行 CLI 命令并捕获回显与退出码"""
        print(f"\n[EXEC] {desc}")
        print(f"       命令: {' '.join(cmd)}")
        env = os.environ.copy()
        env.setdefault("PYTHONUTF8", "1")
        res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)
        if res.returncode != 0:
            print(f"[ERROR] 执行失败，退出码: {res.returncode}")
            if res.stdout:
                print(f"[STDOUT]\n{res.stdout}")
            if res.stderr:
                print(f"[STDERR]\n{res.stderr}")
        else:
            print(f"[OK] 执行成功 (退出码: 0)")
        return res

    def _record_deliverables(self, file_paths: List[Path]) -> List[Dict[str, Any]]:
        """安全探测交付物文件物理状态与哈希"""
        results = []
        for p in file_paths:
            exists = p.is_file()
            results.append({
                "path": str(p),
                "exists": exists,
                "size": p.stat().st_size if exists else 0,
                "sha256": calculate_sha256(p) if exists else None
            })
        return results

    def _record_stage(
        self,
        stage_id: str,
        skill_name: str,
        desc: str,
        cmd: List[str],
        res: subprocess.CompletedProcess,
        deliverable_paths: List[Path],
        required_assertions: Dict[str, bool],
        advisory_items: Dict[str, Any],
        academic_checks: Dict[str, Any],
        error_override: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        统一构建阶段证据记录。
        严格区分布尔必需断言与说明性/待人工复核项，必需阶段失败时总体必须标记非成功。
        """
        deliverables_info = self._record_deliverables(deliverable_paths)
        missing_deliverables = [str(p) for p in deliverable_paths if not p.is_file()]

        # 判定是否成功
        error_msg = error_override
        if res.returncode != 0:
            error_msg = f"Command failed with exit code {res.returncode}"
        elif missing_deliverables:
            error_msg = f"Missing required deliverable file(s): {', '.join(missing_deliverables)}"
        elif not error_msg:
            failed_assertions = [k for k, v in required_assertions.items() if v is not True]
            if failed_assertions:
                error_msg = f"Required assertion(s) failed: {', '.join(failed_assertions)}"

        is_passed = (error_msg is None)
        status = "PASSED" if is_passed else "FAILED"

        stage_record = {
            "stage": stage_id,
            "skill": skill_name,
            "description": desc,
            "command": cmd,
            "exit_code": res.returncode,
            "status": status,
            "stdout": res.stdout,
            "stderr": res.stderr,
            "deliverables": deliverables_info,
            "required_assertions": required_assertions,
            "advisory_and_manual_items": advisory_items,
            "academic_checks": academic_checks,
            "error": error_msg
        }

        self.evidence_ledger["stages_executed"].append(stage_record)
        if not is_passed:
            self.evidence_ledger["overall_status"] = "FAILED"

        return stage_record

    def execute_slice(self) -> Dict[str, Any]:
        """运行标准 6 阶段纵切实操流水线"""
        print("=" * 70)
        print("出土文献与数字人文研究全流程可移植端到端纵切实操演练")
        print("=" * 70)

        # 0. 前置环境与依赖检测
        skills_ok, missing_skills = DependencyInspector.probe_sibling_skills(self.skills_root)
        if not skills_ok:
            error_msg = (
                f"【依赖前提检测未通过】未在同级 skills 目录下找到下列必要技能:\n"
                f"  -> {', '.join(missing_skills)}\n"
                f"说明：当前处于单技能部署或局部解压环境。\n"
                f"本纵切示例需要协同运行下游阶段专业技能，请确保解压并安装了全部 12 项技能\n"
                f"(来源: dist/academic_skills_bundle_20261024.zip 或工程根目录 skills/)。"
            )
            print(error_msg)
            self.evidence_ledger["overall_status"] = "BLOCKED_BY_DEPENDENCIES"
            self.evidence_ledger["missing_skills"] = missing_skills
            return self.evidence_ledger

        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.fixtures_dir.mkdir(parents=True, exist_ok=True)
        self.stages_output_dir.mkdir(parents=True, exist_ok=True)

        # 1. 动态生成脱敏教学合成数据
        print("\n" + "-" * 50)
        print("步骤 1: 动态生成脱敏教学合成数据 (Data Generator)")
        print("-" * 50)
        fixtures = generate_all_synthetic_fixtures(self.fixtures_dir)
        print("已就绪输入夹具:")
        for k, v in fixtures.items():
            f_path = Path(v)
            f_size = f_path.stat().st_size if f_path.exists() else 0
            f_hash = calculate_sha256(f_path)[:12] if f_path.exists() else "None"
            print(f"  * {k}: {v} ({f_size} bytes, SHA-256: {f_hash}...)")

        # 2. Stage 1 (S01: thesis-spec-deconstructor)
        print("\n" + "-" * 50)
        print("步骤 2: [Stage 1 / S01] 学术模板逆向与排版规范解构")
        print("-" * 50)
        s01_script = self.skills_root / "thesis-spec-deconstructor" / "scripts" / "docx_structure_extractor.py"
        s01_out_json = self.stages_output_dir / "s01_spec_schema.json"
        s01_out_md = self.stages_output_dir / "s01_spec_framework.md"

        s01_cmd = [
            sys.executable,
            str(s01_script),
            "--input-docx", fixtures["docx_template"],
            "--output-json", str(s01_out_json),
            "--output-spec-md", str(s01_out_md),
            "--document-type", "proposal"
        ]
        s01_res = self.run_command(s01_cmd, "解构 DOCX 模板几何边距、样式继承链与大纲元数据")
        s01_err = None
        s01_req_asserts: Dict[str, bool] = {}
        s01_advisory: Dict[str, Any] = {}
        s01_academic_checks: Dict[str, Any] = {}

        if s01_res.returncode == 0:
            if s01_out_json.is_file() and s01_out_md.is_file():
                try:
                    with open(s01_out_json, "r", encoding="utf-8") as f:
                        s01_data = json.load(f)
                    md_text = s01_out_md.read_text(encoding="utf-8")

                    geom = s01_data.get("page_geometry", [{}])[0]
                    margins = geom.get("margins_cm", {})
                    headings = s01_data.get("outline_hierarchy", [])
                    template_valid = s01_data.get("metadata", {}).get("is_valid_thesis_template", False)

                    margins_ok = bool(margins and all(k in margins for k in ["top", "bottom", "left", "right"]))
                    headings_ok = (len(headings) >= 3)
                    template_ok = (template_valid is True)

                    # 规范占位符契约校验（解构器标准契约为 {{STUDENT_NAME}} / {{SUPERVISOR_NAME}}）
                    contract_placeholder_detected = ("{{STUDENT_NAME}}" in md_text)
                    rule_applied = s01_data.get("metadata", {}).get("pii_sanitized", False)
                    requires_human = s01_data.get("metadata", {}).get("sanitization_audit", {}).get("requires_human_review", True)

                    s01_req_asserts = {
                        "margins_extracted": margins_ok,
                        "outline_hierarchy_extracted": headings_ok,
                        "template_structure_valid": template_ok
                    }
                    s01_advisory = {
                        "headings_count": len(headings),
                        "pii_contract_placeholder_detected": contract_placeholder_detected,
                        "pii_heuristic_rule_applied": rule_applied,
                        "pii_requires_human_review": requires_human,
                        "pii_empirical_verification": "NOT_APPLICABLE_SYNTHETIC_PRE_SANITIZED"
                    }
                    s01_academic_checks = {
                        "margins_extracted": margins_ok,
                        "headings_count": len(headings),
                        "template_structure_valid": template_ok,
                        "pii_contract_placeholder_detected": contract_placeholder_detected,
                        "pii_heuristic_rule_applied": rule_applied,
                        "pii_requires_human_review": requires_human,
                        "pii_empirical_verification": "NOT_APPLICABLE_SYNTHETIC_PRE_SANITIZED"
                    }

                    print(f"  [质检核验] 页面边距: 上={margins.get('top')}cm, 下={margins.get('bottom')}cm, 左={margins.get('left')}cm, 右={margins.get('right')}cm")
                    print(f"  [质检核验] 识别大纲章节数: {len(headings)} 个")
                    print(f"  [质检核验] 规范契约占位符 ({{{{STUDENT_NAME}}}}): {'已检出' if contract_placeholder_detected else '未检出'}")
                    print(f"  [质检核验] 脱敏实证状态: 教学合成夹具预置占位符，不宣称实证脱敏通过 (需人工复核: {requires_human})")
                except Exception as e:
                    s01_err = f"Failed to parse S01 JSON or Markdown deliverable: {e}"
            else:
                s01_err = "S01 deliverable file(s) missing"

        self._record_stage(
            stage_id="S01",
            skill_name="thesis-spec-deconstructor",
            desc="解构 DOCX 模板几何边距、样式继承链与大纲元数据",
            cmd=s01_cmd,
            res=s01_res,
            deliverable_paths=[s01_out_json, s01_out_md],
            required_assertions=s01_req_asserts,
            advisory_items=s01_advisory,
            academic_checks=s01_academic_checks,
            error_override=s01_err
        )

        # 3. Stage 2 (S02: archaeological-slip-extractor)
        print("\n" + "-" * 50)
        print("步骤 3: [Stage 2 / S02] 出土文献整理本采录台账校验与清洗")
        print("-" * 50)
        s02_script = self.skills_root / "archaeological-slip-extractor" / "scripts" / "catalog_cleaner.py"
        s02_clean_out = self.stages_output_dir / "s02_clean_slips.jsonl"
        s02_excluded_out = self.stages_output_dir / "s02_excluded_slips.jsonl"
        s02_report_out = self.stages_output_dir / "s02_slip_audit_report.json"

        s02_cmd = [
            sys.executable,
            str(s02_script),
            "--input", fixtures["slips_catalog"],
            "--output-clean", str(s02_clean_out),
            "--output-excluded", str(s02_excluded_out),
            "--report-json", str(s02_report_out),
            "--is-synthetic"
        ]
        s02_res = self.run_command(s02_cmd, "清洗采录台账：隔离非实体排除木块、标记缺图、防伪门禁")
        s02_err = None
        s02_req_asserts: Dict[str, bool] = {}
        s02_advisory: Dict[str, Any] = {}
        s02_academic_checks: Dict[str, Any] = {}

        if s02_res.returncode == 0:
            if s02_clean_out.is_file() and s02_excluded_out.is_file() and s02_report_out.is_file():
                try:
                    with open(s02_report_out, "r", encoding="utf-8") as f:
                        s02_rep = json.load(f)
                    summary_info = s02_rep.get("summary", {})
                    image_info = s02_rep.get("image_audit", {})
                    clean_count = summary_info.get("clean_entities_count", 0)
                    excluded_count = summary_info.get("excluded_items_count", 0)
                    missing_plate = image_info.get("missing_plate_count", 0)

                    entities_ok = (clean_count == 3)
                    wood_ok = (excluded_count == 1)
                    plate_ok = (missing_plate == 1)

                    s02_req_asserts = {
                        "valid_entities_isolated": entities_ok,
                        "wood_block_excluded": wood_ok,
                        "missing_plate_not_fabricated": plate_ok
                    }
                    s02_advisory = {
                        "clean_entities_count": clean_count,
                        "excluded_items_count": excluded_count,
                        "missing_plate_count": missing_plate
                    }
                    s02_academic_checks = {
                        "valid_entities_isolated": entities_ok,
                        "wood_block_excluded": wood_ok,
                        "missing_plate_not_fabricated": plate_ok,
                        "clean_entities_count": clean_count,
                        "excluded_items_count": excluded_count,
                        "missing_plate_count": missing_plate
                    }

                    print(f"  [质检核验] 原始采录行数: 4, 清洗后有效实体: {clean_count}, 隔离非实体杂项: {excluded_count}")
                    print(f"  [质检核验] 诚实留白缺图件数: {missing_plate} (如实标记为 IMAGE_MISSING_IN_PLATES)")
                except Exception as e:
                    s02_err = f"Failed to parse S02 audit JSON deliverable: {e}"
            else:
                s02_err = "S02 deliverable file(s) missing"

        self._record_stage(
            stage_id="S02",
            skill_name="archaeological-slip-extractor",
            desc="清洗采录台账：隔离非实体排除木块、标记缺图、防伪门禁",
            cmd=s02_cmd,
            res=s02_res,
            deliverable_paths=[s02_clean_out, s02_excluded_out, s02_report_out],
            required_assertions=s02_req_asserts,
            advisory_items=s02_advisory,
            academic_checks=s02_academic_checks,
            error_override=s02_err
        )

        # 4. Stage 3 (S03: bibliographic-retrieval-converter)
        print("\n" + "-" * 50)
        print("步骤 4: [Stage 3 / S03] 文献检索格式转换、PRISMA 查重与留痕")
        print("-" * 50)
        s03_script = self.skills_root / "bibliographic-retrieval-converter" / "scripts" / "convert_and_clean_records.py"
        s03_out_wos = self.stages_output_dir / "s03_converted_records.txt"
        s03_out_prisma = self.stages_output_dir / "s03_prisma_flow_log.json"

        s03_cmd = [
            sys.executable,
            str(s03_script),
            "--input", fixtures["bibliographic_records"],
            "--output", str(s03_out_wos),
            "--input-format", "refworks",
            "--to-format", "wos",
            "--search-date", "2026-10-24",
            "--search-query", "TS=([合成教学样例])",
            "--database-name", "DEMO_DATABASE",
            "--dedup-strategy", "title_author",
            "--report-json", str(s03_out_prisma)
        ]
        s03_res = self.run_command(s03_cmd, "题录格式转换 (RefWorks -> WoS) 与同名网络预发本查重")
        s03_err = None
        s03_req_asserts: Dict[str, bool] = {}
        s03_advisory: Dict[str, Any] = {}
        s03_academic_checks: Dict[str, Any] = {}

        if s03_res.returncode == 0:
            if s03_out_wos.is_file() and s03_out_prisma.is_file():
                try:
                    with open(s03_out_prisma, "r", encoding="utf-8") as f:
                        s03_prisma = json.load(f)
                    wos_text = s03_out_wos.read_text(encoding="utf-8")

                    flow_ledger = s03_prisma.get("prisma_flow_ledger", {})
                    loss_report = s03_prisma.get("rejection_or_loss_report", {})
                    field_audit = s03_prisma.get("field_integrity_audit", {})
                    conv_loss = s03_prisma.get("conversion_loss_and_fidelity_report", {})

                    total_raw = flow_ledger.get("identification", {}).get("raw_records_imported", 0)
                    delivered = flow_ledger.get("included", {}).get("final_included_dataset_size", 0)
                    duplicates = loss_report.get("total_duplicates_merged", 0)

                    format_ok = ("PT J" in wos_text)
                    dedup_ok = (duplicates == 1 and delivered == 2)

                    # cr_disclosed_honestly 由实际报告中的字段与保留政策真实推出，杜绝直接硬编码 True
                    cr_summary = conv_loss.get("field_preservation_summary", {}).get("cr_network", {})
                    cr_disclosed_honestly = bool(
                        field_audit.get("cr_coverage_ratio") is not None and
                        cr_summary.get("preservation_policy")
                    )

                    s03_req_asserts = {
                        "format_converted_to_wos": format_ok,
                        "prisma_dedup_success": dedup_ok,
                        "cr_disclosed_honestly": cr_disclosed_honestly
                    }
                    s03_advisory = {
                        "raw_records_imported": total_raw,
                        "duplicates_merged": duplicates,
                        "final_included_dataset_size": delivered,
                        "cr_coverage_ratio": field_audit.get("cr_coverage_ratio")
                    }
                    s03_academic_checks = {
                        "format_converted_to_wos": format_ok,
                        "prisma_dedup_success": dedup_ok,
                        "cr_disclosed_honestly": cr_disclosed_honestly,
                        "raw_records_imported": total_raw,
                        "duplicates_merged": duplicates,
                        "final_included_dataset_size": delivered
                    }

                    print(f"  [质检核验] 检索入库条目: {total_raw}, PRISMA 查重合并预发本: {duplicates}, 交付规范题录: {delivered}")
                    print(f"  [质检核验] CR引文如实披露: {'已如实登记留痕' if cr_disclosed_honestly else '未如实披露'}")
                except Exception as e:
                    s03_err = f"Failed to parse S03 PRISMA JSON deliverable: {e}"
            else:
                s03_err = "S03 deliverable file(s) missing"

        self._record_stage(
            stage_id="S03",
            skill_name="bibliographic-retrieval-converter",
            desc="题录格式转换 (RefWorks -> WoS) 与同名网络预发本查重",
            cmd=s03_cmd,
            res=s03_res,
            deliverable_paths=[s03_out_wos, s03_out_prisma],
            required_assertions=s03_req_asserts,
            advisory_items=s03_advisory,
            academic_checks=s03_academic_checks,
            error_override=s03_err
        )

        # 5. Stage 4 (S09: ooxml-track-annotator & S11: academic-deck-html-builder)
        print("\n" + "-" * 50)
        print("步骤 5: [Stage 5 / S09 & S11] OOXML 原生 Word 保护性逐句修订与 HTML 演示验收")
        print("-" * 50)
        s09_script = self.skills_root / "ooxml-track-annotator" / "scripts" / "docx_track_annotator.py"
        s09_out_docx = self.stages_output_dir / "s09_annotated_manuscript.docx"
        s09_audit_out = self.stages_output_dir / "s09_revisions_audit.json"

        s09_cmd = [
            sys.executable,
            str(s09_script), "annotate",
            "--docx", fixtures["docx_template"],
            "--output", str(s09_out_docx),
            "--config", fixtures["revisions_config"],
            "--audit-out", str(s09_audit_out),
            "--no-render"
        ]
        s09_res = self.run_command(s09_cmd, "在受保护边界外执行句级修订与原生批注，锁定免责章节")
        s09_err = None
        s09_req_asserts: Dict[str, bool] = {}
        s09_advisory: Dict[str, Any] = {}
        s09_academic_checks: Dict[str, Any] = {}

        if s09_res.returncode == 0:
            if s09_out_docx.is_file() and s09_audit_out.is_file():
                try:
                    with open(s09_audit_out, "r", encoding="utf-8") as f:
                        s09_audit = json.load(f)
                    prot_ok = s09_audit.get("protected_unchanged", False)
                    comments_cnt = s09_audit.get("comments_injected_count", 0)

                    s09_req_asserts = {
                        "protected_section_preserved": (prot_ok is True),
                        "comment_injected": (comments_cnt == 1)
                    }
                    s09_advisory = {
                        "comments_injected_count": comments_cnt
                    }
                    s09_academic_checks = {
                        "protected_section_preserved": (prot_ok is True),
                        "comment_injected": (comments_cnt == 1),
                        "comments_injected_count": comments_cnt
                    }

                    print(f"  [质检核验] 保护性章节锁定校验: {'通过' if prot_ok else '失败'}")
                    print(f"  [质检核验] 成功注入原生批注数: {comments_cnt} 条")
                except Exception as e:
                    s09_err = f"Failed to parse S09 audit JSON deliverable: {e}"
            else:
                s09_err = "S09 deliverable file(s) missing"

        self._record_stage(
            stage_id="S09",
            skill_name="ooxml-track-annotator",
            desc="在受保护边界外执行句级修订与原生批注，锁定免责章节",
            cmd=s09_cmd,
            res=s09_res,
            deliverable_paths=[s09_out_docx, s09_audit_out],
            required_assertions=s09_req_asserts,
            advisory_items=s09_advisory,
            academic_checks=s09_academic_checks,
            error_override=s09_err
        )

        # S11 HTML 离线验收
        s11_script = self.skills_root / "academic-deck-html-builder" / "scripts" / "verify_html_delivery.py"
        s11_deck_dir = self.skills_root / "academic-deck-html-builder" / "templates" / "minimal_deck"
        s11_report_out = self.stages_output_dir / "s11_html_audit_report.json"

        s11_cmd = [
            sys.executable,
            str(s11_script),
            "--deck-dir", str(s11_deck_dir),
            "--require-offline",
            "--json-out", str(s11_report_out)
        ]
        s11_res = self.run_command(s11_cmd, "静态扫描离线学术汇报 HTML 资源完整性与零外链合规")
        s11_err = None
        s11_req_asserts: Dict[str, bool] = {}
        s11_advisory: Dict[str, Any] = {}
        s11_academic_checks: Dict[str, Any] = {}

        if s11_res.returncode == 0:
            if s11_report_out.is_file():
                try:
                    with open(s11_report_out, "r", encoding="utf-8") as f:
                        s11_rep = json.load(f)
                    verdict = s11_rep.get("status", "")
                    req_offline = s11_rep.get("coverage_scope", {}).get("require_offline_mode", False)
                    err_count = s11_rep.get("error_count", -1)

                    # offline_compliant 由实际扫描覆盖范围与错误计数推出，杜绝硬编码
                    offline_compliant = (req_offline is True and err_count == 0)

                    # 浏览器动态核验状态守住认知边界：browser_verified 为 false 时严禁宣称控制台 0 异常已验收
                    browser_verified = s11_rep.get("browser_verified", False)
                    browser_status = s11_rep.get("browser_status", "UNVERIFIED")

                    s11_req_asserts = {
                        "static_scan_passed": (verdict == "PASSED"),
                        "offline_compliant": offline_compliant
                    }
                    s11_advisory = {
                        "verdict": verdict,
                        "browser_verified": browser_verified,
                        "browser_status": browser_status,
                        "browser_console_verified": "UNVERIFIED_STATIC_SCAN_ONLY",
                        "console_summary": s11_rep.get("console_summary", {})
                    }
                    s11_academic_checks = {
                        "verdict": verdict,
                        "offline_compliant": offline_compliant,
                        "browser_verified": browser_verified,
                        "browser_status": browser_status,
                        "browser_console_verified": "UNVERIFIED_STATIC_SCAN_ONLY"
                    }

                    print(f"  [质检核验] 学术汇报 HTML 静态离线验收结论: {verdict}")
                    print(f"  [质检核验] 静态零外链离线合规: {'通过' if offline_compliant else '未达标'}")
                    print(f"  [质检核验] 浏览器控制台运行态验收: 未运行浏览器 (browser_verified=False，静态扫描不可冒充控制台0异常已验收)")
                except Exception as e:
                    s11_err = f"Failed to parse S11 audit JSON deliverable: {e}"
            else:
                s11_err = "S11 deliverable file(s) missing"

        self._record_stage(
            stage_id="S11",
            skill_name="academic-deck-html-builder",
            desc="静态扫描离线学术汇报 HTML 资源完整性与零外链合规",
            cmd=s11_cmd,
            res=s11_res,
            deliverable_paths=[s11_report_out],
            required_assertions=s11_req_asserts,
            advisory_items=s11_advisory,
            academic_checks=s11_academic_checks,
            error_override=s11_err
        )

        # 6. S12 路由与交接治理凭单核验
        print("\n" + "-" * 50)
        print("步骤 6: [Stage 12 / S12] 流程调度治理凭单与按需路由决策")
        print("-" * 50)
        s12_script = self.skills_root / "research-project-pipeline-router" / "scripts" / "pipeline_router.py"
        s12_manifest_out = self.stages_output_dir / "s12_pipeline_manifest.json"

        # 生成新课题治理清单
        s12_cmd_init = [
            sys.executable,
            str(s12_script), "init-manifest",
            "--output", str(s12_manifest_out),
            "--project-id", "demo_quickstart_project",
            "--project-name", "可移植教学快速开始纵切演示课题",
            "--profile", "rapid_thesis_revision"
        ]
        s12_res_init = self.run_command(s12_cmd_init, "生成标准课题治理清单 manifest.json")
        s12_err = None
        s12_req_asserts: Dict[str, bool] = {}
        s12_advisory: Dict[str, Any] = {}
        s12_academic_checks: Dict[str, Any] = {}

        if s12_res_init.returncode == 0:
            if s12_manifest_out.is_file():
                try:
                    with open(s12_manifest_out, "r", encoding="utf-8") as f:
                        s12_data = json.load(f)
                    manifest_valid = (s12_data.get("project_id") == "demo_quickstart_project")

                    s12_req_asserts = {
                        "manifest_generated": True,
                        "manifest_valid": manifest_valid
                    }
                    s12_advisory = {
                        "profile": s12_data.get("profile"),
                        "stages_declared": len(s12_data.get("stages", []))
                    }
                    s12_academic_checks = {
                        "manifest_generated": True,
                        "manifest_valid": manifest_valid
                    }
                    print(f"  [质检核验] 课题治理清单生成: {'通过' if manifest_valid else '失败'}")
                except Exception as e:
                    s12_err = f"Failed to parse S12 manifest JSON: {e}"
            else:
                s12_err = "S12 manifest file missing"

        self._record_stage(
            stage_id="S12",
            skill_name="research-project-pipeline-router",
            desc="生成标准课题治理清单 manifest.json",
            cmd=s12_cmd_init,
            res=s12_res_init,
            deliverable_paths=[s12_manifest_out],
            required_assertions=s12_req_asserts,
            advisory_items=s12_advisory,
            academic_checks=s12_academic_checks,
            error_override=s12_err
        )

        self.print_routing_guidance()

        # 总体状态综合判定：
        # 1. 全部预期阶段均已真实执行；
        # 2. 每个阶段的 status 均为 PASSED (即 returncode==0, 交付物存在完整, required_assertions 全为 True);
        # 3. 任何阶段未通过均标记 overall_status 为 FAILED。
        executed_names = [s["stage"] for s in self.evidence_ledger["stages_executed"]]
        has_all_expected = all(s in executed_names for s in self.EXPECTED_STAGES)
        all_passed = all(s.get("status") == "PASSED" for s in self.evidence_ledger["stages_executed"])

        if has_all_expected and all_passed and self.evidence_ledger["overall_status"] != "FAILED":
            self.evidence_ledger["overall_status"] = "PASSED"
        else:
            self.evidence_ledger["overall_status"] = "FAILED"

        summary_file = self.output_dir / "quickstart_execution_summary.json"
        summary_file.write_text(json.dumps(self.evidence_ledger, ensure_ascii=False, indent=2), encoding="utf-8")

        if self.evidence_ledger["overall_status"] == "PASSED":
            print(f"\n[DONE] 纵切全流程实跑通过！执行证据账本已记录至: {summary_file}")
        else:
            failed_stages = [s["stage"] for s in self.evidence_ledger["stages_executed"] if s.get("status") != "PASSED"]
            missing_stages = [s for s in self.EXPECTED_STAGES if s not in executed_names]
            print(f"\n[FAIL] 纵切流程未能全部通过！失败阶段: {failed_stages}，未执行阶段: {missing_stages}，证据账本已记录至: {summary_file}")

        return self.evidence_ledger

    def print_routing_guidance(self):
        """输出其他 8 大阶段按需路由指南"""
        guidance = """
======================================================================
           全流程其他阶段按需路由指南 (On-Demand Routing Guide)
======================================================================
本演练选取了最关键的 4 个核心工程阶段跑通端到端闭环。
其余阶段无需机械盲目全跑，建议依据研究者诉求 (REQ-01 ~ REQ-12) 按需选用：

1. S04 (文献计量与防伪审计): 当需要绘制 CiteSpace 关键词/共被引图谱并核查
   中心度伪造时选用。
   CLI: python3 skills/bibliometric-graph-auditor/scripts/validate_citespace_metrics.py ...

2. S05 (学术史谱系长轴构建): 当研究涉及数十年学术争鸣，需要生成单文件离线
   时间轴与学术批评分析时选用。
   CLI: python3 skills/historiographical-genealogy-mapper/scripts/check_historiography_assertions.py ...

3. S06 (综述学术史综合与论证): 当撰写开题报告/毕业论文第一章国内外研究现状时选用。
   CLI: python3 skills/literature-review-argument-synthesizer/scripts/synthesize_review_arguments.py ...

4. S07 (遗产证据图谱内容组织): 当出土简牍与金石铭文需要构建多源本体知识图谱时选用。
   CLI: python3 skills/evidence-graph-content-organizer/scripts/validate_kg_schema.py ...

5. S08 (逐句引文与真实性核验): 当论文即将定稿，需要对 GB/T 7714 参考文献与正文
   序号进行强一致性检查、并对 DOI/URL 进行网络连通性探测时选用。
   CLI: python3 skills/academic-citation-verifier/scripts/clean_gbt7714_references.py ...

6. S10 (跨屏情境工具设计): 当学术成果需要面向博物馆展陈或移动端/大屏双端交互转译时选用。
   CLI: python3 skills/cross-screen-narrative-designer/scripts/evaluate_interaction_specs.py ...
======================================================================
"""
        print(guidance)


def main():
    parser = argparse.ArgumentParser(
        description="出土文献与数字人文研究全流程可移植端到端纵切实操示例 (run_quickstart.py)"
    )
    script_dir = Path(__file__).resolve().parent
    default_out = script_dir / "quickstart_output"

    parser.add_argument(
        "--output-dir", "-o",
        type=Path,
        default=default_out,
        help=f"快速开始运行产物输出目录 (默认: {default_out})"
    )
    parser.add_argument(
        "--clean",
        action="store_true",
        help="运行前清理输出目录"
    )
    args = parser.parse_args()

    if args.clean and args.output_dir.exists():
        shutil.rmtree(args.output_dir)

    runner = PortableQuickstartRunner(args.output_dir)
    res = runner.execute_slice()
    if res.get("overall_status") != "PASSED":
        sys.exit(1)


if __name__ == "__main__":
    main()

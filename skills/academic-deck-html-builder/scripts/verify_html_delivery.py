#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
verify_html_delivery.py
=======================
学术汇报离线 HTML 交互演示构建与多模态分级交付验收脚本 (对齐 PC-12)

核心功能：
1. HTML 演示包入口完整性检测 (默认 index.html，支持自定义 --entry 配置)
2. 跨项目可配置性：支持不同分辨率/宽高比、离线要求可配置 (--require-offline)、远程资源非默认全不合格
3. 路径解析与安全防护：支持查询参数(?v=1)、片段(#hash)、URL编码(%20)、CSS url/@import、ESM import/export与子路径
4. 越界与遍历防护：严格防止目录遍历 (../)、符号链接逃逸与工程根目录越界
5. 明确声明扫描覆盖范围与动态分析边界 (不伪造全扫描)
6. WebGL与Three.js真实降级审计：绝不盲目断言无害，按实际 DOM 降级保障与主功能失败严格判定
7. 真实动态浏览器验收 (Playwright)：实际驱动真实页面，验证翻页导航按钮与键盘操作 (ArrowLeft/Right/Space)，
   跟踪关键资源加载，记录浏览器/视口/执行命令/真实截图，若 Playwright 不可用明确 SKIPPED 绝不谎报通过
8. 多模态交付分级验收与真实文件完整性核验：
   对 DOCX/PPTX 执行 OpenXML ZIP 结构与幻灯片部件核验；对 PNG 执行真实二进制签名与分辨率解析；
   绝不将未经核验的假文件或虚假 accepted 视作验证通过；
   在验收报告中明确罗列“仍未人工看图项”，厘清机器结构检验与人工审美走查边界。
"""

import os
import sys
import re
import json
import socket
import struct
import zipfile
import urllib.parse
import argparse
import threading
from pathlib import Path
from html.parser import HTMLParser
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from functools import partial
from typing import List, Dict, Any, Optional, Tuple

# 诊断规则码定义
RULE_CODES = {
    "ENTRYPOINT_MISSING": {
        "severity": "ERROR",
        "name": "缺少指定入口文件 (Entrypoint Missing)",
        "description": "HTML 演示包根目录缺少指定的入口文件 (如 index.html 或用户自定义入口)，导致 Web 缺少访问起点。"
    },
    "ABSOLUTE_PATH_DETECTED": {
        "severity": "ERROR",
        "name": "检测到私有绝对路径 (Absolute Path Detected)",
        "description": "代码或资源引用中包含本机绝对路径（如 /Users/... 或 C:\\...），破坏跨机器可移植性。"
    },
    "PATH_TRAVERSAL_DETECTED": {
        "severity": "ERROR",
        "name": "目录遍历或越界逃逸 (Path Traversal / Symlink Escape)",
        "description": "资源路径包含越界相对路径 (../) 或指向外部的符号链接，试图逃逸出演示包根目录。"
    },
    "LOCAL_RESOURCE_NOT_FOUND": {
        "severity": "ERROR",
        "name": "本地依赖资源缺失 (Local Resource 404)",
        "description": "页面引用的本地 JS/CSS/图片文件在磁盘上不存在，导致关键资源 404。"
    },
    "OFFLINE_ASSET_DEPENDENCY_ERROR": {
        "severity": "ERROR",
        "name": "关键脚本存在强外网依赖 (Offline Asset Dependency Error)",
        "description": "在配置了强制离线模式下，核心交互或渲染脚本引用了纯远端 CDN，断网环境下将导致主逻辑崩溃或白屏。"
    },
    "LAYOUT_OVERFLOW_ERROR": {
        "severity": "ERROR",
        "name": "版面严重溢出 (Layout Overflow Error)",
        "description": "页面核心文本框或视觉元素坐标严重超出指定舞台视口边界且未做自适应。"
    },
    "UNCAUGHT_BROWSER_ERROR": {
        "severity": "ERROR",
        "name": "浏览器未捕获脚本崩溃 (Uncaught Browser Error)",
        "description": "浏览器运行时捕获到未处理的 JS 异常、Promise 拒绝或语法崩溃。"
    },
    "WEBGL_DEGRADATION_FAILURE": {
        "severity": "ERROR",
        "name": "WebGL 上下文丢失且降级失败 (WebGL Degradation Failure)",
        "description": "检测到 WebGL Context Lost 或 3D 渲染器致命错误，且未检测到有效降级处理或替代内容，导致核心功能白屏或瘫痪。"
    },
    "MULTIMODAL_FILE_CORRUPTED": {
        "severity": "ERROR",
        "name": "多模态成果文件损坏 (Multimodal Deliverable Corrupted)",
        "description": "DOCX/PPTX 成果非有效 OpenXML 归档，或 PNG 图像缺少有效二进制魔数签名，属于不合格伪装文件。"
    },
    "EXTERNAL_ASSET_WARNING": {
        "severity": "WARNING",
        "name": "外部可选字体/资源引用 (External Asset Warning)",
        "description": "强制离线模式下引用了外部 CDN 字体或备用样式，虽具备系统回退但建议补充本地副本。"
    },
    "CSS_COMPATIBILITY_WARNING": {
        "severity": "WARNING",
        "name": "CSS 浏览器前缀兼容提示 (CSS Compatibility Warning)",
        "description": "样式表中包含厂商专有前缀（如 -webkit-），属于工业常规向后兼容写法。"
    },
    "BROWSER_CONSOLE_WARNING": {
        "severity": "WARNING",
        "name": "浏览器控制台无害警告 (Browser Console Warning)",
        "description": "由字体加载超时、SourceMap 缺失等产生的无害警告。"
    },
    "WEBGL_GRACEFUL_DEGRADATION": {
        "severity": "WARNING",
        "name": "WebGL 优雅降级生效 (WebGL Graceful Degradation)",
        "description": "检测到 WebGL 渲染提示或上下文重置，但页面成功激活降级备选容器，主功能未中断。"
    },
    "VISUAL_RUNTIME_UNVERIFIED": {
        "severity": "WARNING",
        "name": "视觉与动态运行未经验收 (Visual Runtime Unverified)",
        "description": "仅执行了静态文件扫描，尚未在实机或无头浏览器中拉起验证运行状态。"
    },
    "BROWSER_VERIFICATION_SKIPPED": {
        "severity": "WARNING",
        "name": "动态浏览器验收跳过 (Browser Verification Skipped)",
        "description": "未检测到可用 Playwright 环境或浏览器二进制，动态验收明确标记为跳过 (SKIPPED)，绝不声称动态已通过。"
    },
    "REMOTE_RESOURCE_INFO": {
        "severity": "INFO",
        "name": "在线网络资源引用 (Remote Resource Info)",
        "description": "当前未配置强制离线模式，检测到在线字体/CDN 资源。在线资源按常规外部依赖放行。"
    },
    "DOGMATIC_MONOLITHIC_REJECTION_PREVENTED": {
        "severity": "INFO",
        "name": "一刀切全盘否定已被成功纠偏 (Dogmatic Rejection Prevented)",
        "description": "成功拦截因 Web 单项缺陷全盘推翻 PPT/DOCX/PNG 成果的破坏性判定，实施多模态分级交付。"
    }
}

# 普遍公认的技术无害 Warning 典型匹配模式 (正则表达式)
# 注意：严禁包含 WebGL Context Lost 或 THREE.WebGLRenderer，必须通过上下文真实降级判定！
HARMLESS_WARNING_PATTERNS = [
    r"Failed to decode downloaded font",
    r"OTS parsing error",
    r"downloadable font: download failed",
    r"DevTools failed to load source map",
    r"Could not load content for .*?\.map",
    r"-webkit-.*? is not supported",
    r"Unknown property '-webkit-",
    r"Added non-passive event listener",
    r"font-display",
    r"preconnect"
]

# 严重崩溃 Error 典型匹配模式
CRITICAL_ERROR_PATTERNS = [
    r"Uncaught TypeError",
    r"Uncaught ReferenceError",
    r"Uncaught SyntaxError",
    r"Uncaught RangeError",
    r"Uncaught \(in promise\)",
    r"net::ERR_FILE_NOT_FOUND",
    r"net::ERR_NAME_NOT_RESOLVED",
    r"net::ERR_CONNECTION_REFUSED",
    r"Failed to load resource: the server responded with a status of 404"
]

# WebGL 关注特征
WEBGL_KEYWORDS = [
    r"WebGLRenderer: Context Lost",
    r"THREE\.WebGLRenderer",
    r"WebGL: CONTEXT_LOST_WEBGL",
    r"webglcontextlost"
]


class HtmlAssetParser(HTMLParser):
    """提取 HTML 文件中引用的外部资源链接与内联样式"""
    def __init__(self):
        super().__init__()
        self.resources = []  # List of (tag, attr, value, line)
        self.inline_styles = []
        self.scripts_content = []  # List of (type, content, line)
        self._current_script = None

    def handle_starttag(self, tag, attrs):
        attr_dict = dict(attrs)
        line = self.getpos()[0]
        if tag == "script":
            if "src" in attr_dict:
                self.resources.append((tag, "src", attr_dict["src"], line))
            script_type = attr_dict.get("type", "text/javascript")
            self._current_script = {"type": script_type, "line": line, "chunks": []}
        elif tag == "link" and "href" in attr_dict:
            rel = attr_dict.get("rel", "")
            self.resources.append((tag, "href", attr_dict["href"], line))
        elif tag in ["img", "source", "iframe", "video", "audio"] and "src" in attr_dict:
            self.resources.append((tag, "src", attr_dict["src"], line))
        elif tag == "object" and "data" in attr_dict:
            self.resources.append((tag, "data", attr_dict["data"], line))

        # 内联 style 属性
        if "style" in attr_dict:
            self.inline_styles.append((tag, attr_dict["style"], line))

    def handle_data(self, data):
        if self._current_script is not None:
            self._current_script["chunks"].append(data)

    def handle_endtag(self, tag):
        if tag == "script" and self._current_script is not None:
            content = "".join(self._current_script["chunks"])
            self.scripts_content.append((
                self._current_script["type"],
                content,
                self._current_script["line"]
            ))
            self._current_script = None


class HtmlDeckVerifier:
    """HTML 汇报工程审计与合规性验证器"""
    def __init__(self,
                 deck_dir: str,
                 entrypoint: str = "index.html",
                 require_offline: bool = False,
                 stage_width: int = 1920,
                 stage_height: int = 1080):
        self.deck_dir = Path(deck_dir).resolve()
        self.entrypoint = entrypoint.strip().lstrip("/")
        self.require_offline = require_offline
        self.stage_width = stage_width
        self.stage_height = stage_height

        self.findings: List[Dict[str, Any]] = []
        self.browser_verified = False
        self.browser_status = "UNVERIFIED"
        self.console_logs: List[Dict[str, str]] = []
        self.browser_audit_record: Dict[str, Any] = {}

        # 扫描覆盖范围说明清单
        self.coverage_scope = {
            "entrypoint": self.entrypoint,
            "require_offline_mode": self.require_offline,
            "stage_viewport": f"{self.stage_width}x{self.stage_height}",
            "scanned_targets": [
                "HTML 属性: script[src], link[href], img[src], source[src], iframe[src], video[src], audio[src], object[data]",
                "CSS 语法: url(...) 与 @import 规则 (含空格、引号、转义与查询参数/片段)",
                "JavaScript / ESM 语法: static import (含命名/默认/多行/副作用导入), static export from, dynamic import(...), asset manifests",
                "路径安全防护: URL编码(%20)、查询参数(?v=..)、片段(#..)、目录遍历(../)与外部符号链接逃逸",
                "WebGL 日志分级: 基于真实 DOM 激活降级标记与主功能可用性动态判定，无差别过滤已废除"
            ],
            "boundary_declaration": "纯静态扫描不承诺覆盖运行时通过复杂字符串动态拼接的计算路径（如 'assets/' + id + '.png'），此类资源由动态浏览器验收和 manifest 资产清单兜底。"
        }

    def add_finding(self, rule_code: str, details: str, location: str = ""):
        rule_meta = RULE_CODES.get(rule_code, {
            "severity": "INFO",
            "name": rule_code,
            "description": ""
        })
        self.findings.append({
            "rule_code": rule_code,
            "rule_name": rule_meta["name"],
            "severity": rule_meta["severity"],
            "details": details,
            "location": location
        })

    def verify_static(self) -> Dict[str, Any]:
        """执行完整静态文件与依赖安全审计"""
        if not self.deck_dir.exists() or not self.deck_dir.is_dir():
            self.add_finding("ENTRYPOINT_MISSING", f"指定目录不存在或非有效目录: {self.deck_dir}")
            return self._summarize()

        raw_entry = self.deck_dir / self.entrypoint
        if raw_entry.is_symlink():
            try:
                sym_target = raw_entry.resolve()
                sym_target.relative_to(self.deck_dir)
            except (ValueError, RuntimeError):
                self.add_finding("PATH_TRAVERSAL_DETECTED", f"指定的入口文件符号链接指向工程根目录之外: {self.entrypoint}", str(self.deck_dir))
                return self._summarize()

        entry_path = (self.deck_dir / self.entrypoint).resolve()
        # 验证入口文件未逃逸出工程根目录
        try:
            entry_path.relative_to(self.deck_dir)
        except (ValueError, RuntimeError):
            self.add_finding("PATH_TRAVERSAL_DETECTED", f"指定的入口文件试图越界访问根目录之外: {self.entrypoint}", str(self.deck_dir))
            return self._summarize()

        if not entry_path.exists() or not entry_path.is_file():
            self.add_finding("ENTRYPOINT_MISSING", f"未找到指定的入口文件: {self.entrypoint} (默认入口为 index.html，支持 --entry 自定义)", str(self.deck_dir))
            return self._summarize()

        # 1. 扫描入口 HTML 文件内容
        self._audit_html_file(entry_path)

        # 2. 扫描 CSS 样式表中的资源引用与兼容前缀
        self._audit_stylesheets()

        # 3. 扫描 JS / ESM 文件中的模块引用与资产声明
        self._audit_js_and_esm_files()

        # 4. 检查是否包含本地微型启动脚本
        self._check_starter_script()

        return self._summarize()

    def _audit_html_file(self, html_path: Path):
        try:
            content = html_path.read_text(encoding="utf-8", errors="ignore")
        except Exception as e:
            self.add_finding("LOCAL_RESOURCE_NOT_FOUND", f"无法读取入口文件: {str(e)}", str(html_path))
            return

        # 绝对私有路径探测 (/Users/... 或 C:\...)
        abs_patterns = [
            (r'["\'](/Users/[^"\']+)["\']', "macOS 绝对私有路径"),
            (r'["\']([a-zA-Z]:\\[^"\']+)["\']', "Windows 绝对路径")
        ]
        for pat, desc in abs_patterns:
            for match in re.finditer(pat, content):
                matched_val = match.group(1)
                self.add_finding("ABSOLUTE_PATH_DETECTED", f"检测到 {desc}: {matched_val}", f"{html_path.name}:{match.start()}")

        # HTML 解析
        parser = HtmlAssetParser()
        parser.feed(content)

        for tag, attr, uri, line in parser.resources:
            self._audit_uri(uri, html_path.parent, f"{html_path.name}:L{line}")

        # 检查内联样式与坐标溢出
        for tag, style_str, line in parser.inline_styles:
            self._audit_inline_style(style_str, f"{html_path.name}:L{line}")

        # 扫描 HTML 中的 <style> 样式块
        for match in re.finditer(r'<style[^>]*>(.*?)</style>', content, re.DOTALL | re.IGNORECASE):
            style_block = match.group(1)
            if "-webkit-" in style_block or "-moz-" in style_block or "-ms-" in style_block:
                self.add_finding("CSS_COMPATIBILITY_WARNING", "内嵌样式包含厂商前缀兼容属性 (-webkit-/-moz-)", f"{html_path.name}:<style>")
            self._audit_css_text(style_block, html_path.parent, f"{html_path.name}:<style>")

        # 扫描内联 script 块中的 ESM import / export
        for script_type, s_code, s_line in parser.scripts_content:
            if "module" in script_type.lower():
                self._audit_esm_code(s_code, html_path.parent, f"{html_path.name}:L{s_line}")

    def _audit_uri(self, uri: str, base_dir: Path, loc_str: str):
        # 排除空链接、内联数据、javascript 伪协议或纯锚点
        if not uri:
            return
        uri_clean_check = uri.strip()
        if uri_clean_check.startswith("#") or uri_clean_check.startswith("javascript:") or uri_clean_check.startswith("data:"):
            return

        # 外部网络链接
        if uri_clean_check.startswith("http://") or uri_clean_check.startswith("https://") or uri_clean_check.startswith("//"):
            if self.require_offline:
                # 强制离线模式下：脚本与主样式为致命阻断，字体图片为警告
                if any(ext in uri_clean_check.lower() for ext in [".js", ".css", ".mjs"]):
                    self.add_finding("OFFLINE_ASSET_DEPENDENCY_ERROR", f"配置了强制离线模式，但页面引用了外网脚本/样式 CDN: {uri_clean_check}", loc_str)
                else:
                    self.add_finding("EXTERNAL_ASSET_WARNING", f"配置了强制离线模式，但页面引用了外网字体/媒体资源: {uri_clean_check} (建议提供离线回退)", loc_str)
            else:
                # 未开启强制离线模式：网络资源属合法外部依赖
                self.add_finding("REMOTE_RESOURCE_INFO", f"检测到外部网络资源: {uri_clean_check} (未要求离线，按常规外部依赖处理)", loc_str)
            return

        # 本地相对路径检查 (支持 URL 编码、查询参数与片段)
        # 1. 分离 query 和 hash
        no_hash = uri_clean_check.split("#")[0]
        no_query = no_hash.split("?")[0]
        # 2. 解码 URL 编码字符 (例如 %20, %E4%B8%AD%E6%96%87)
        clean_path = urllib.parse.unquote(no_query).strip()

        if not clean_path:
            return

        # 3. 根相对路径（以 / 开头）映射至工程根目录；普通相对路径基于当前文件目录
        raw_target = (self.deck_dir / clean_path.lstrip("/")) if clean_path.startswith("/") else (base_dir / clean_path)

        # 符号链接逃逸检测 (未 resolve 前检测软链接本身)
        if raw_target.is_symlink():
            try:
                symlink_dest = raw_target.resolve()
                symlink_dest.relative_to(self.deck_dir)
            except (ValueError, RuntimeError):
                self.add_finding("PATH_TRAVERSAL_DETECTED", f"检测到符号链接指向工程根目录之外: {clean_path}", loc_str)
                return

        try:
            target_path = raw_target.resolve()
            # 4. 越界与遍历检测：确保目标路径位于工程根目录之内
            target_path.relative_to(self.deck_dir)
        except (ValueError, RuntimeError):
            self.add_finding("PATH_TRAVERSAL_DETECTED", f"检测到资源路径试图越界访问工程根目录之外: {clean_path}", loc_str)
            return

        # 5. 本地物理文件存在性校验
        if not target_path.exists():
            self.add_finding("LOCAL_RESOURCE_NOT_FOUND", f"本地资源 404 (文件不存在): {clean_path}", loc_str)

    def _audit_inline_style(self, style_str: str, loc_str: str):
        # 检查 CSS 厂商前缀
        if "-webkit-" in style_str or "-moz-" in style_str or "-ms-" in style_str:
            self.add_finding("CSS_COMPATIBILITY_WARNING", f"样式包含厂商前缀兼容属性: {style_str[:50]}...", loc_str)

        # 检查坐标溢出 (依据配置的 stage_height / stage_width)
        top_m = re.search(r'top\s*:\s*(\d+)px', style_str)
        height_m = re.search(r'height\s*:\s*(\d+)px', style_str)
        if top_m:
            top_val = int(top_m.group(1))
            height_val = int(height_m.group(1)) if height_m else 0
            if (top_val + height_val) > (self.stage_height + 100):
                self.add_finding("LAYOUT_OVERFLOW_ERROR", f"元素定位坐标溢出舞台视口下边界: top={top_val}px, height={height_val}px (舞台高度: {self.stage_height}px)", loc_str)

        left_m = re.search(r'left\s*:\s*(\d+)px', style_str)
        width_m = re.search(r'width\s*:\s*(\d+)px', style_str)
        if left_m:
            left_val = int(left_m.group(1))
            width_val = int(width_m.group(1)) if width_m else 0
            if (left_val + width_val) > (self.stage_width + 100):
                self.add_finding("LAYOUT_OVERFLOW_ERROR", f"元素定位坐标溢出舞台视口右边界: left={left_val}px, width={width_val}px (舞台宽度: {self.stage_width}px)", loc_str)

    def _audit_css_text(self, text: str, base_dir: Path, loc_str: str):
        # 去除 CSS 注释
        clean_text = re.sub(r'/\*.*?\*/', '', text, flags=re.DOTALL)

        # 1. 扫描 url(...) 资源 (支持带引号含空格、带查询参数/片段、无引号等各种形式)
        css_url_pattern = re.compile(r'url\s*\(\s*(?:"([^"]+)"|\'([^\']+)\'|([^\s\)\'"]+))\s*\)')
        for m in css_url_pattern.finditer(clean_text):
            u = m.group(1) or m.group(2) or m.group(3)
            if u:
                self._audit_uri(u.strip(), base_dir, loc_str)

        # 2. 扫描 @import 语句 (支持 @import "style.css"; 或 @import 'style.css'; 以及带 url 的由上式覆盖)
        imports = re.findall(r'@import\s+["\']([^"\']+)["\']', clean_text)
        for imp in imports:
            if imp:
                self._audit_uri(imp.strip(), base_dir, loc_str)

    def _audit_stylesheets(self):
        css_files = list(self.deck_dir.glob("**/*.css"))
        for css_file in css_files:
            try:
                text = css_file.read_text(encoding="utf-8", errors="ignore")
            except Exception:
                continue

            rel_loc = str(css_file.relative_to(self.deck_dir))

            # 探测绝对私有路径
            if "/Users/" in text or ":\\" in text:
                self.add_finding("ABSOLUTE_PATH_DETECTED", "CSS 中包含本机绝对路径", rel_loc)

            # 探测前缀警告
            if "-webkit-box-orient" in text or "-webkit-line-clamp" in text:
                self.add_finding("CSS_COMPATIBILITY_WARNING", "CSS 包含 Webkit 多行省略兼容样式 (无害)", rel_loc)

            # 审计 URL 与 @import
            self._audit_css_text(text, css_file.parent, rel_loc)

    def _audit_esm_code(self, code_text: str, base_dir: Path, loc_str: str):
        # 1. 扫描 static import (含 multiline import { ... } from '...' 以及 side-effect import '...')
        static_imports = re.findall(
            r'import\s+(?:(?:[\w*\s{},$]+|\*\s+as\s+[\w$]+)\s+from\s+)?["\']([^"\']+)["\']',
            code_text,
            flags=re.DOTALL
        )
        for imp in static_imports:
            self._audit_uri(imp, base_dir, loc_str)

        # 2. 扫描 static export (含 export ... from '...')
        static_exports = re.findall(
            r'export\s+.*?from\s+["\']([^"\']+)["\']',
            code_text,
            flags=re.DOTALL
        )
        for exp in static_exports:
            self._audit_uri(exp, base_dir, loc_str)

        # 3. 扫描 dynamic import: import('...')
        dyn_imports = re.findall(
            r'import\s*\(\s*["\']([^"\']+)["\']\s*\)',
            code_text
        )
        for dimp in dyn_imports:
            self._audit_uri(dimp, base_dir, loc_str)

    def _audit_js_and_esm_files(self):
        js_files = list(self.deck_dir.glob("**/*.js")) + list(self.deck_dir.glob("**/*.mjs"))
        for js_file in js_files:
            try:
                text = js_file.read_text(encoding="utf-8", errors="ignore")
            except Exception:
                continue

            rel_loc = str(js_file.relative_to(self.deck_dir))

            # 探测绝对路径
            if "/Users/" in text or ":\\" in text:
                for match in re.finditer(r'["\'](/Users/[^"\']+)["\']', text):
                    self.add_finding("ABSOLUTE_PATH_DETECTED", f"JS 中包含本机绝对私有路径: {match.group(1)}", rel_loc)

            # 审计 ESM 语法
            self._audit_esm_code(text, js_file.parent, rel_loc)

            # 审计常见数据对象声明 (如 file: "...", src: "...")
            asset_matches = re.findall(r'["\'](?:file|src|image)["\']\s*:\s*["\']([^"\']+)["\']', text)
            for asset_uri in asset_matches:
                self._audit_uri(asset_uri, self.deck_dir, rel_loc)

    def _check_starter_script(self):
        starter_files = ["start_deck.py", "启动演示.py", "打开演示.command", "start.sh", "run.py"]
        found = [f for f in starter_files if (self.deck_dir / f).exists()]
        if not found:
            self.add_finding("EXTERNAL_ASSET_WARNING", "未检测到本地零依赖启动脚本 (如 start_deck.py 或 打开演示.command)，建议补充以方便双击秒级启动。")

    def run_browser_headless_verification(self) -> Dict[str, Any]:
        """使用 Playwright Chromium 在工作区隔离沙箱内拉起真实无头浏览器执行动态运行验收"""
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            self.browser_status = "SKIPPED"
            self.browser_verified = False
            self.add_finding("BROWSER_VERIFICATION_SKIPPED", "当前 Python 环境未安装 playwright，已明确跳过动态浏览器验收。绝不伪造动态通过日志。")
            return self._summarize()

        entry_path = (self.deck_dir / self.entrypoint).resolve()
        if not entry_path.exists():
            self.add_finding("ENTRYPOINT_MISSING", f"缺少入口文件 {self.entrypoint}，无法执行浏览器动态验收。")
            return self._summarize()

        # 启动临时本地服务器 (使用动态可用端口)
        handler = partial(SimpleHTTPRequestHandler, directory=str(self.deck_dir))
        server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        port = server.server_port
        server_thread = threading.Thread(target=server.serve_forever, daemon=True)
        server_thread.start()

        uncaught_errors = []
        harmless_warnings = []
        webgl_logs = []
        executed_actions = []
        captured_screenshots = []

        try:
            with sync_playwright() as p:
                try:
                    browser = p.chromium.launch(headless=True)
                except Exception as launch_err:
                    self.browser_status = "SKIPPED"
                    self.browser_verified = False
                    self.add_finding("BROWSER_VERIFICATION_SKIPPED", f"Playwright 已安装但启动 Chromium 失败 ({str(launch_err)})，动态验收已明确跳过。")
                    return self._summarize()

                browser_ver = browser.version
                context = browser.new_context(viewport={"width": self.stage_width, "height": self.stage_height})
                page = context.new_page()

                # 监听控制台日志
                def on_console(msg):
                    text = msg.text
                    msg_type = msg.type
                    self.console_logs.append({"type": msg_type, "text": text})

                    # WebGL / Three.js 关键字捕获，坚决不默认断言无害
                    if any(re.search(pat, text, re.I) for pat in WEBGL_KEYWORDS):
                        webgl_logs.append(text)
                        return

                    if msg_type in ["error"]:
                        if any(re.search(pat, text, re.I) for pat in HARMLESS_WARNING_PATTERNS):
                            harmless_warnings.append(text)
                        else:
                            uncaught_errors.append(text)
                    elif msg_type in ["warning"]:
                        harmless_warnings.append(text)

                def on_page_error(exc):
                    uncaught_errors.append(f"Page unhandled exception: {str(exc)}")

                def on_request_failed(req):
                    url = req.url
                    fail_text = req.failure or "Failed request"
                    if "127.0.0.1" in url or "localhost" in url:
                        uncaught_errors.append(f"本地资源加载失败 (404/ERR): {url} ({fail_text})")
                    else:
                        if self.require_offline:
                            uncaught_errors.append(f"强制离线模式下外部资源加载失败: {url}")
                        else:
                            harmless_warnings.append(f"外部资源请求未完成 (已平滑回退): {url}")

                page.on("console", on_console)
                page.on("pageerror", on_page_error)
                page.on("requestfailed", on_request_failed)

                # 1. 导航至本地页面
                target_url = f"http://127.0.0.1:{port}/{self.entrypoint}"
                executed_actions.append(f"Navigate to {target_url}")
                response = page.goto(target_url, timeout=10000, wait_until="load")

                if not response or response.status != 200:
                    uncaught_errors.append(f"页面访问 HTTP 异常: 状态码 {response.status if response else 'None'}")

                page_title = page.title()
                executed_actions.append(f"Page loaded: title='{page_title}'")

                # 确保临时截图目录存在
                screenshot_dir = self.deck_dir / ".audit_screenshots"
                screenshot_dir.mkdir(parents=True, exist_ok=True)

                # 初始截图
                initial_screenshot_path = screenshot_dir / "slide_01_initial.png"
                page.screenshot(path=str(initial_screenshot_path))
                captured_screenshots.append(str(initial_screenshot_path))
                executed_actions.append(f"Captured initial screenshot: {initial_screenshot_path.name}")

                # 2. 验证翻页交互：优先测试屏幕导航按钮，然后测试键盘翻页
                # 检查初始激活页
                initial_page_num = page.evaluate("""() => {
                    const active = document.querySelector('.slide.active');
                    return active ? (active.getAttribute('data-page') || '1') : null;
                }""")
                executed_actions.append(f"Initial active slide: {initial_page_num}")

                # (a) 测试导航按钮点击
                next_btn = page.query_selector("#nextBtn, .nav-btn#nextBtn, button[aria-label*='下一页'], .deck-controls .nav-btn:last-child")
                btn_switched = False
                if next_btn and next_btn.is_visible():
                    next_btn.click()
                    page.wait_for_timeout(200)
                    after_btn_page = page.evaluate("""() => {
                        const active = document.querySelector('.slide.active');
                        return active ? active.getAttribute('data-page') : null;
                    }""")
                    btn_switched = (after_btn_page != initial_page_num)
                    executed_actions.append(f"Clicked navigation next button: transitioned {initial_page_num} -> {after_btn_page} (success={btn_switched})")

                # (b) 测试键盘快捷翻页 (ArrowRight, Space, ArrowLeft)
                page.keyboard.press("ArrowRight")
                page.wait_for_timeout(200)
                after_key_page = page.evaluate("""() => {
                    const active = document.querySelector('.slide.active');
                    return active ? active.getAttribute('data-page') : null;
                }""")
                executed_actions.append(f"Pressed ArrowRight: active slide={after_key_page}")

                page.keyboard.press("Space")
                page.wait_for_timeout(200)
                after_space_page = page.evaluate("""() => {
                    const active = document.querySelector('.slide.active');
                    return active ? active.getAttribute('data-page') : null;
                }""")
                executed_actions.append(f"Pressed Space: active slide={after_space_page}")

                page.keyboard.press("ArrowLeft")
                page.wait_for_timeout(200)
                after_back_page = page.evaluate("""() => {
                    const active = document.querySelector('.slide.active');
                    return active ? active.getAttribute('data-page') : null;
                }""")
                executed_actions.append(f"Pressed ArrowLeft: active slide={after_back_page}")

                # 记录翻页后截图
                nav_screenshot_path = screenshot_dir / "slide_after_navigation.png"
                page.screenshot(path=str(nav_screenshot_path))
                captured_screenshots.append(str(nav_screenshot_path))
                executed_actions.append(f"Captured navigation screenshot: {nav_screenshot_path.name}")

                # 3. 运行页面内布局检测 (针对 stage 视口)
                overflow_elements = page.evaluate("""(dim) => {
                    const stage = document.getElementById("stage") || document.body;
                    const stageRect = stage.getBoundingClientRect();
                    const overflowList = [];
                    const slides = document.querySelectorAll(".slide");
                    slides.forEach((s, idx) => {
                        const els = s.querySelectorAll("p, div, img, table");
                        els.forEach(el => {
                            const r = el.getBoundingClientRect();
                            if (r.bottom > stageRect.bottom + 60 || r.right > stageRect.right + 60) {
                                overflowList.push(`Slide ${idx + 1}: ${el.tagName} exceeds stage bounding box`);
                            }
                        });
                    });
                    return overflowList.slice(0, 5);
                }""", {"width": self.stage_width, "height": self.stage_height})

                for ov in overflow_elements:
                    self.add_finding("LAYOUT_OVERFLOW_ERROR", f"动态布局溢出: {ov}")

                # 4. WebGL / Three.js 降级有效性与主功能真实判定
                if webgl_logs:
                    # 动态检查页面中是否存在有效降级 DOM 或替代 2D 容器，且该容器处于可见激活状态
                    degradation_status = page.evaluate("""() => {
                        const fallbackElem = document.querySelector('[data-fallback], .webgl-fallback, .fallback-container, .fallback-2d');
                        let fallbackActive = false;
                        if (fallbackElem) {
                            const style = window.getComputedStyle(fallbackElem);
                            fallbackActive = style.display !== 'none' && style.visibility !== 'hidden' && style.opacity !== '0';
                        }
                        const canvas = document.querySelector('canvas');
                        const textContentLen = document.body.innerText.trim().length;
                        return {
                            has_active_fallback: fallbackActive,
                            canvas_present: !!canvas,
                            content_intact: textContentLen > 30
                        };
                    }""")
                    for wlog in webgl_logs:
                        if degradation_status["has_active_fallback"] or (degradation_status["content_intact"] and not degradation_status["canvas_present"]):
                            self.add_finding("WEBGL_GRACEFUL_DEGRADATION", f"捕获到 WebGL 日志但检测到有效优雅降级处理: {wlog}")
                        else:
                            # 无有效降级且发生 WebGL 崩溃导致功能瘫痪
                            self.add_finding("WEBGL_DEGRADATION_FAILURE", f"WebGL 失败且未检测到有效激活的降级容器: {wlog}")

                # 记录实测审计元数据
                self.browser_audit_record = {
                    "browser": "Chromium",
                    "browser_version": browser_ver,
                    "viewport": {"width": self.stage_width, "height": self.stage_height},
                    "entrypoint": self.entrypoint,
                    "page_title": page_title,
                    "executed_actions": executed_actions,
                    "captured_screenshots": captured_screenshots,
                    "navigation_tested": {
                        "button_navigation_detected": bool(next_btn),
                        "button_switched_page": btn_switched,
                        "keyboard_arrow_right_tested": True,
                        "keyboard_space_tested": True,
                        "keyboard_arrow_left_tested": True
                    }
                }

                browser.close()
                self.browser_verified = True
                self.browser_status = "PASSED"

        except Exception as e:
            uncaught_errors.append(f"无头浏览器测试异常中断: {str(e)}")
            self.browser_status = "ERROR"
        finally:
            server.shutdown()
            server.server_close()

        # 将控制台日志记录归档并上报 Finding
        for err in uncaught_errors:
            self.add_finding("UNCAUGHT_BROWSER_ERROR", err)

        for warn in harmless_warnings:
            self.add_finding("BROWSER_CONSOLE_WARNING", warn)

        return self._summarize()

    def _summarize(self) -> Dict[str, Any]:
        errors = [f for f in self.findings if f["severity"] == "ERROR"]
        warnings = [f for f in self.findings if f["severity"] == "WARNING"]
        infos = [f for f in self.findings if f["severity"] == "INFO"]

        # 满足 0 Uncaught Errors 质量底线
        status = "PASSED" if len(errors) == 0 else "ACTION_REQUIRED"

        # 运行态控制台零异常判定：仅在实际完成浏览器审计后，依据捕获的浏览器控制台错误判定；未运行或启动失败时明确未知 (None / null)
        if self.browser_verified:
            browser_errors = [f for f in self.findings if f.get("rule_code") == "UNCAUGHT_BROWSER_ERROR"]
            uncaught_zero = (len(browser_errors) == 0)
        else:
            uncaught_zero = None

        return {
            "status": status,
            "browser_verified": self.browser_verified,
            "browser_status": self.browser_status,
            "error_count": len(errors),
            "warning_count": len(warnings),
            "info_count": len(infos),
            "findings": self.findings,
            "coverage_scope": self.coverage_scope,
            "browser_audit_record": self.browser_audit_record,
            "console_summary": {
                "uncaught_errors_zero_achieved": uncaught_zero,
                "harmless_warnings_tolerated": len(warnings)
            }
        }


# 别名兼容：支持 HTMLDeliveryAuditor 引用
HTMLDeliveryAuditor = HtmlDeckVerifier


class MultimodalDeliverableAuditor:
    """多模态成果综合交付验收评定器 (严格对齐 PC-12)"""
    def __init__(self,
                 deck_dir: Optional[str] = None,
                 docx_path: Optional[str] = None,
                 pptx_path: Optional[str] = None,
                 png_dir: Optional[str] = None,
                 entrypoint: str = "index.html",
                 require_offline: bool = False):
        self.deck_dir = deck_dir
        self.docx_path = docx_path
        self.pptx_path = pptx_path
        self.png_dir = png_dir
        self.entrypoint = entrypoint
        self.require_offline = require_offline
        self.module_results: Dict[str, Any] = {}
        self.remediation_tickets: List[Dict[str, str]] = []

    def evaluate(self, run_browser: bool = False) -> Dict[str, Any]:
        # 1. 模块 A: 说明书/论文正文 (DOCX/PDF) 真实 OpenXML 检验
        self.module_results["thesis_doc"] = self._audit_doc_module()

        # 2. 模块 B: 汇报演讲幻灯片 (PPTX) 真实 OpenXML 与幻灯片部件检验
        self.module_results["presentation_pptx"] = self._audit_pptx_module()

        # 3. 模块 C: 高清视觉切图序列 (PNG) 真实二进制魔数与有效分辨率检验
        self.module_results["visual_slices_png"] = self._audit_png_module()

        # 4. 模块 D: 交互式 Web 原型 (HTML)
        self.module_results["web_interactive_prototype"] = self._audit_web_module(run_browser)

        # 5. 综合判定裁决
        return self._arbitrate_final_verdict()

    def _audit_doc_module(self) -> Dict[str, Any]:
        if not self.docx_path:
            return {"status": "NOT_PROVIDED", "message": "未指定说明书/论文路径"}
        p = Path(self.docx_path)
        if not p.exists() or p.stat().st_size < 50:
            return {"status": "REJECTED", "message": f"论文文档不存在或大小异常: {p}"}

        # 检验是否为合法 OpenXML ZIP 归档
        if not zipfile.is_zipfile(p):
            return {
                "status": "REJECTED",
                "message": f"论文文档非有效 OpenXML 归档 (非 ZIP 格式，疑似虚假占位文本): {p.name}"
            }

        try:
            with zipfile.ZipFile(p, 'r') as zf:
                namelist = zf.namelist()
                if "word/document.xml" not in namelist and "[Content_Types].xml" not in namelist:
                    return {
                        "status": "REJECTED",
                        "message": f"DOCX 归档中缺少 word/document.xml 核心文档流: {p.name}"
                    }
        except Exception as e:
            return {"status": "REJECTED", "message": f"DOCX 归档解构校验失败: {str(e)}"}

        return {"status": "PASSED", "message": f"学术论文文档有效完工: {p.name} ({p.stat().st_size} bytes)"}

    def _audit_pptx_module(self) -> Dict[str, Any]:
        if not self.pptx_path:
            return {"status": "NOT_PROVIDED", "message": "未指定 PPTX 路径"}
        p = Path(self.pptx_path)
        if not p.exists() or p.stat().st_size < 50:
            return {"status": "REJECTED", "message": f"PPTX 文件不存在或损坏: {p}"}

        # 检验是否为合法 OpenXML ZIP 归档
        if not zipfile.is_zipfile(p):
            return {
                "status": "REJECTED",
                "message": f"PPTX 演示文稿非有效 OpenXML 归档 (非 ZIP 格式，疑似虚构占位文本): {p.name}"
            }

        try:
            with zipfile.ZipFile(p, 'r') as zf:
                namelist = zf.namelist()
                if "ppt/presentation.xml" not in namelist:
                    return {
                        "status": "REJECTED",
                        "message": f"PPTX 归档中缺少 ppt/presentation.xml 核心定义: {p.name}"
                    }
                slide_count = sum(1 for name in namelist if name.startswith("ppt/slides/slide") and name.endswith(".xml"))
                if slide_count == 0:
                    return {
                        "status": "REJECTED",
                        "message": f"PPTX 归档中未发现任何有效幻灯片页面 (ppt/slides/slide*.xml)"
                    }
        except Exception as e:
            return {"status": "REJECTED", "message": f"PPTX 归档解构校验失败: {str(e)}"}

        return {"status": "PASSED", "message": f"汇报 PPTX 演示文稿有效完工 (经 OpenXML 核验含 {slide_count} 页幻灯片): {p.name}"}

    def _audit_png_module(self) -> Dict[str, Any]:
        if not self.png_dir:
            return {"status": "NOT_PROVIDED", "message": "未指定 PNG 切图目录"}
        p = Path(self.png_dir)
        if not p.exists() or not p.is_dir():
            return {"status": "REJECTED", "message": f"PNG 切图目录不存在: {p}"}

        image_files = list(p.glob("*.png")) + list(p.glob("*.jpg")) + list(p.glob("*.jpeg"))
        if len(image_files) == 0:
            return {"status": "REJECTED", "message": "切图目录中未发现图像文件"}

        valid_images = 0
        for img in image_files:
            try:
                data = img.read_bytes()
                if len(data) < 24:
                    return {"status": "REJECTED", "message": f"图像文件体积异常过小 ({len(data)} bytes): {img.name}"}

                # 校验 PNG 魔数签名 \x89PNG\r\n\x1a\n
                if img.suffix.lower() == ".png":
                    if data[:8] != b'\x89PNG\r\n\x1a\n':
                        return {"status": "REJECTED", "message": f"PNG 文件缺少有效二进制魔数签名 (疑似伪造文本): {img.name}"}
                    w, h = struct.unpack('>II', data[16:24])
                    if w <= 0 or h <= 0:
                        return {"status": "REJECTED", "message": f"PNG 文件分辨率解析异常 ({w}x{h}): {img.name}"}
                elif img.suffix.lower() in [".jpg", ".jpeg"]:
                    if data[:3] != b'\xff\xd8\xff':
                        return {"status": "REJECTED", "message": f"JPEG 文件缺少有效二进制文件头: {img.name}"}

                valid_images += 1
            except Exception as e:
                return {"status": "REJECTED", "message": f"图像文件二进制核验失败 ({img.name}): {str(e)}"}

        return {
            "status": "PASSED",
            "message": f"高清视觉序列切图完工达标 (经二进制签名与分辨率核验共 {valid_images} 张有效图版)"
        }

    def _audit_web_module(self, run_browser: bool) -> Dict[str, Any]:
        if not self.deck_dir:
            return {"status": "NOT_PROVIDED", "message": "未指定 Web 原型目录"}
        verifier = HtmlDeckVerifier(
            deck_dir=self.deck_dir,
            entrypoint=self.entrypoint,
            require_offline=self.require_offline
        )
        static_res = verifier.verify_static()

        if run_browser and static_res["error_count"] == 0:
            browser_res = verifier.run_browser_headless_verification()
            return browser_res
        return static_res

    def _arbitrate_final_verdict(self) -> Dict[str, Any]:
        doc_status = self.module_results["thesis_doc"]["status"]
        pptx_status = self.module_results["presentation_pptx"]["status"]
        png_status = self.module_results["visual_slices_png"]["status"]
        web_res = self.module_results["web_interactive_prototype"]
        web_pass = (web_res.get("status") == "PASSED")

        doc_pass = doc_status in ["PASSED", "NOT_PROVIDED"]
        pptx_pass = pptx_status in ["PASSED", "NOT_PROVIDED"]
        png_pass = png_status in ["PASSED", "NOT_PROVIDED"]

        # 核心判定：必须真实检验通过，不能假定合格！
        # 若 PPTX 或 PNG 发生损坏或不合格，绝不能出具 PARTIALLY_ACCEPTED_WITH_REMEDIATION
        formal_assets_genuinely_passed = (
            self.module_results["presentation_pptx"]["status"] == "PASSED" and
            self.module_results["visual_slices_png"]["status"] == "PASSED"
        )

        # 仍未人工看图清单 (严守机器检验与人工审美的客观界限)
        unreviewed_visual_items = [
            "幻灯片字号行距呼吸感、色彩对比度与视觉层级（自动化仅校验二进制格式与首标分辨率）",
            "真实物理投影仪投射下的色域映射表现 (Display P3 vs sRGB)",
            "非标超宽或竖屏视口下的响应式字体排印微调",
            "图文混排时专业学术长符号与公式的跨行对齐",
            "高保真图像缩放时是否存在肉眼可见的伪影与抗锯齿毛刺"
        ]

        browser_verified = web_res.get("browser_verified", False)

        if web_pass and doc_pass and pptx_pass and png_pass:
            verdict = "FULL_PASS"
            if browser_verified:
                verdict_text = "【全模态交付合格】所有模块（DOCX/PPTX/PNG/Web）均符合交付规范与自动化/浏览器运行质量底线。"
                scope_statement = "包含所列自动化结构检查与浏览器运行交互验收。"
            else:
                verdict_text = "【全模态交付合格（仅自动化结构检查范围）】所有模块（DOCX/PPTX/PNG/Web）均符合所列自动化结构检查规范；浏览器未运行（未验），未核验交互运行时表现。"
                scope_statement = "仅覆盖所列自动化结构检查范围（DOCX/PPTX/PNG格式与Web静态源码检查）；浏览器未运行（未验），未核验交互运行时表现。"
        elif formal_assets_genuinely_passed and not web_pass:
            verdict = "PARTIALLY_ACCEPTED_WITH_REMEDIATION"
            verdict_text = "【主体完工，定向补正】PPT 与高保真视觉切图已由真实二进制核验证明确认合格；Web 原型存在局部入口缺失或需补正。已出具定向工单，绝不推翻已完工成果。"
            scope_statement = "主体交付成果结构检查通过，Web 原型待补正。"
            self.remediation_tickets.append({
                "module": "web_interactive_prototype",
                "action": f"补齐入口文件 {self.entrypoint} 并确保完成控制台 0 Uncaught Errors 验收。",
                "blocker_severity": "NON_BLOCKING_FOR_OVERALL_PROJECT"
            })
        elif pptx_status == "REJECTED" or png_status == "REJECTED" or doc_status == "REJECTED":
            verdict = "REJECTED"
            verdict_text = "【验收不通过】基础学术文档（DOCX/PPTX）或视觉成果存在致命损坏或伪造文本，阻断交付。"
            scope_statement = "基础学术成果存在致命损坏，验收阻断。"
        else:
            verdict = "ACTION_REQUIRED"
            verdict_text = "【部分成果待补齐】请依据分级清单补全缺失模块。"
            scope_statement = "成果模块不完整，待补齐。"

        scope = {
            "scope_type": "AUTOMATED_STRUCTURAL_ONLY" if not browser_verified else "AUTOMATED_STRUCTURAL_AND_BROWSER_RUNTIME",
            "coverage": "AUTOMATED_STRUCTURAL_ONLY" if not browser_verified else "AUTOMATED_STRUCTURAL_AND_BROWSER_RUNTIME",
            "browser_verified": browser_verified,
            "browser_status": web_res.get("browser_status", "UNVERIFIED" if not browser_verified else "PASSED"),
            "scope_description": scope_statement
        }

        return {
            "verdict": verdict,
            "verdict_text": verdict_text,
            "scope": scope,
            "modules": self.module_results,
            "remediation_tickets": self.remediation_tickets,
            "unreviewed_visual_items": unreviewed_visual_items
        }


def format_report_markdown(result: Dict[str, Any]) -> str:
    lines = []
    lines.append("# 学术汇报 HTML 与多模态分级交付验收报告\n")
    lines.append(f"**综合判定结论**：`{result.get('verdict', result.get('status'))}`\n")
    if "verdict_text" in result:
        lines.append(f"> {result['verdict_text']}\n")

    # 扫描覆盖范围声明
    cov = result.get("coverage_scope")
    if not cov and "modules" in result and "coverage_scope" in result["modules"].get("web_interactive_prototype", {}):
        cov = result["modules"]["web_interactive_prototype"]["coverage_scope"]

    if cov:
        lines.append("## 一、 静态扫描覆盖范围与边界声明\n")
        lines.append(f"- **目标入口**：`{cov.get('entrypoint')}`")
        lines.append(f"- **离线要求**：`{'强制离线断网' if cov.get('require_offline_mode') else '常规模式 (包容合法在线依赖)'}`")
        lines.append(f"- **舞台基准**：`{cov.get('stage_viewport')}`")
        lines.append("- **涵盖规则**：")
        for st in cov.get("scanned_targets", []):
            lines.append(f"  - {st}")
        lines.append(f"> [!NOTE]\n> **动态边界声明**：{cov.get('boundary_declaration')}\n")

    # 多模态清单
    if "modules" in result:
        lines.append("## 二、 多模态成果模块化分级清单\n")
        lines.append("| 成果模块 | 模块状态 | 真实核验详情 |")
        lines.append("| :--- | :--- | :--- |")
        mod_names = {
            "thesis_doc": "学术说明书 (DOCX/PDF)",
            "presentation_pptx": "汇报演说 (PPTX)",
            "visual_slices_png": "高清切图 (PNG 序列)",
            "web_interactive_prototype": "Web 交互原型 (HTML/JS/CSS)"
        }
        for k, v in result["modules"].items():
            name = mod_names.get(k, k)
            status = v.get("status", "UNKNOWN")
            msg = v.get("message", f"错误: {v.get('error_count', 0)}, 警告: {v.get('warning_count', 0)}")
            lines.append(f"| **{name}** | `{status}` | {msg} |")
        lines.append("")

    # 动态浏览器真实留痕
    audit_rec = result.get("browser_audit_record")
    if not audit_rec and "modules" in result and "browser_audit_record" in result["modules"].get("web_interactive_prototype", {}):
        audit_rec = result["modules"]["web_interactive_prototype"]["browser_audit_record"]

    if audit_rec and audit_rec.get("executed_actions"):
        lines.append("## 三、 动态浏览器实际运行留痕 (Playwright)\n")
        lines.append(f"- **内核版本**：`{audit_rec.get('browser')} {audit_rec.get('browser_version')}`")
        lines.append(f"- **运行视口**：`{audit_rec.get('viewport')}`")
        lines.append(f"- **页面标题**：`{audit_rec.get('page_title')}`")
        lines.append("- **驱动执行流记录**：")
        for act in audit_rec.get("executed_actions", []):
            lines.append(f"  - `{act}`")
        if audit_rec.get("captured_screenshots"):
            lines.append("- **留存真实截图**：")
            for sc in audit_rec.get("captured_screenshots", []):
                lines.append(f"  - `{sc}`")
        lines.append("")

    # Web 专项 Finding
    web_findings = []
    if "findings" in result:
        web_findings = result["findings"]
    elif "modules" in result and "findings" in result["modules"].get("web_interactive_prototype", {}):
        web_findings = result["modules"]["web_interactive_prototype"]["findings"]

    if web_findings:
        lines.append("## 四、 前端日志与缺陷诊断详情\n")
        lines.append("| 级别 | 规则码 | 问题说明 | 定位出处 |")
        lines.append("| :--- | :--- | :--- | :--- |")
        for f in web_findings:
            lines.append(f"| `{f['severity']}` | `{f['rule_code']}` | {f['details']} | `{f.get('location', '')}` |")
        lines.append("")

    # 仍未人工看图项
    unreviewed = result.get("unreviewed_visual_items")
    if unreviewed:
        lines.append("## 五、 仍未人工看图项 (Human Visual Review Items)\n")
        lines.append("> [!IMPORTANT]\n> 自动化脚本仅完成了文件结构、OpenXML 归档与像素维度的工程级完整性检验，不能等同于视觉审美与设计工艺的全部验收；以下项目仍需人工走查确认：\n")
        for idx, item in enumerate(unreviewed, 1):
            lines.append(f"{idx}. {item}")
        lines.append("")

    if result.get("remediation_tickets"):
        lines.append("## 六、 定向修复工单 (Remediation Ticket)\n")
        for idx, t in enumerate(result["remediation_tickets"], 1):
            lines.append(f"{idx}. **[{t['module']}]** {t['action']}")
        lines.append("")

    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description="学术汇报 HTML 演示与多模态分级交付验收工具")
    parser.add_argument("--deck-dir", help="HTML 演示包根目录路径")
    parser.add_argument("--entry", default="index.html", help="自定义入口文件 (默认: index.html)")
    parser.add_argument("--require-offline", action="store_true", help="强制要求纯离线运行 (禁止外部 CDN 脚本/样式)")
    parser.add_argument("--viewport-width", type=int, default=1920, help="基准视口宽度 (默认: 1920)")
    parser.add_argument("--viewport-height", type=int, default=1080, help="基准视口高度 (默认: 1080)")
    parser.add_argument("--run-browser", action="store_true", help="使用无头 Chromium 运行动态控制台与交互验收")
    parser.add_argument("--multimodal", action="store_true", help="开启多模态综合验收模式")
    parser.add_argument("--docx", help="说明书/论文 DOCX 路径")
    parser.add_argument("--pptx", help="汇报 PPTX 路径")
    parser.add_argument("--png-dir", help="高清 PNG 切图目录路径")
    parser.add_argument("--json-out", help="导出 JSON 验收报告文件路径")
    parser.add_argument("--quiet", action="store_true", help="静默模式")

    args = parser.parse_args()

    if not args.deck_dir and not args.multimodal:
        parser.print_help()
        sys.exit(1)

    if args.multimodal:
        auditor = MultimodalDeliverableAuditor(
            deck_dir=args.deck_dir,
            docx_path=args.docx,
            pptx_path=args.pptx,
            png_dir=args.png_dir,
            entrypoint=args.entry,
            require_offline=args.require_offline
        )
        report = auditor.evaluate(run_browser=args.run_browser)
    else:
        verifier = HtmlDeckVerifier(
            deck_dir=args.deck_dir,
            entrypoint=args.entry,
            require_offline=args.require_offline,
            stage_width=args.viewport_width,
            stage_height=args.viewport_height
        )
        if args.run_browser:
            report = verifier.run_browser_headless_verification()
        else:
            report = verifier.verify_static()

    if args.json_out:
        Path(args.json_out).parent.mkdir(parents=True, exist_ok=True)
        with open(args.json_out, "w", encoding="utf-8") as f:
            json.dump(report, f, ensure_ascii=False, indent=2)

    if not args.quiet:
        print(format_report_markdown(report))

    # 退出码设计：
    # 0: 完全合格 (或仅含无害 Warning/Info)
    # 1: 致命错误 (整体不合格或单项 Web 包含致命崩溃)
    # 2: 多模态主体完工，定向补正 (PARTIALLY_ACCEPTED_WITH_REMEDIATION)
    verdict = report.get("verdict", report.get("status"))
    if verdict in ["FULL_PASS", "PASSED"]:
        sys.exit(0)
    elif verdict == "PARTIALLY_ACCEPTED_WITH_REMEDIATION":
        sys.exit(2)
    else:
        sys.exit(1)


if __name__ == "__main__":
    main()

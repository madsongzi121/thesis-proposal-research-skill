#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
docx_track_annotator.py
=======================
OOXML 原生 Word 保护性逐句修订与批注引擎别名入口。
直接暴露 inspect_docx_protection.py 中的全部核心类与函数。
"""

import sys
from pathlib import Path

# 导入同目录的 inspect_docx_protection 核心模块
CURRENT_DIR = Path(__file__).parent.resolve()
if str(CURRENT_DIR) not in sys.path:
    sys.path.insert(0, str(CURRENT_DIR))

from inspect_docx_protection import (
    DocxTrackAnnotator,
    ProtectedSectionMutationError,
    ComplexStructureProtectionError,
    inspect_docx_file,
    probe_visual_renderer,
    render_docx_pages,
    compute_sha256,
    NAMESPACES,
    qn,
    main
)

__all__ = [
    'DocxTrackAnnotator',
    'ProtectedSectionMutationError',
    'ComplexStructureProtectionError',
    'inspect_docx_file',
    'probe_visual_renderer',
    'render_docx_pages',
    'compute_sha256',
    'NAMESPACES',
    'qn',
    'main'
]

if __name__ == '__main__':
    main()

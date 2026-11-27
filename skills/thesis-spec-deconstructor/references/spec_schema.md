# 学术规范参数契约与 Schema 定义 (spec_schema.md)

本文档定义 `thesis-spec-deconstructor` 生成的参数化规范契约结构（JSON 与 Markdown），供下游 AI、模板重构引擎以及自动化排版流水线消费。

---

## 一、JSON 参数契约模式规范

```json
{
  "$schema": "http://json-schema.org/draft-07/schema#",
  "title": "ThesisSpecContract",
  "type": "object",
  "required": [
    "metadata",
    "page_geometry",
    "outline_hierarchy",
    "table_structures",
    "images_and_captions",
    "citations_and_references",
    "visual_qa_status"
  ],
  "properties": {
    "metadata": {
      "type": "object",
      "required": ["source_file_name", "document_type", "is_valid_thesis_template", "pii_sanitized"],
      "properties": {
        "source_file_name": { "type": "string", "description": "参考源文件（已脱敏）" },
        "document_type": { "type": "string", "enum": ["auto", "proposal", "review", "thesis"] },
        "is_valid_thesis_template": { "type": "boolean", "description": "模板是否具备基本开题/论文结构" },
        "validation_errors": { "type": "array", "items": { "type": "string" } },
        "pii_sanitized": { "type": "boolean", "description": "是否已脱敏处理" },
        "sanitization_audit": {
          "type": "object",
          "description": "脱敏审计边界与人工复核指引",
          "properties": {
            "is_sanitized": { "type": "boolean" },
            "method": { "type": "string" },
            "universal_100_percent_guaranteed": { "type": "boolean" },
            "requires_human_review": { "type": "boolean" },
            "scholarly_citations_preserved": { "type": "boolean" },
            "audit_disclaimer": { "type": "string" }
          }
        }
      }
    },
    "page_geometry": {
      "type": "array",
      "description": "文档分节页面几何与边距",
      "items": {
        "type": "object",
        "required": ["section_index", "orientation", "page_dimensions", "margins_pt", "margins_cm"],
        "properties": {
          "section_index": { "type": "integer" },
          "orientation": { "type": "string", "enum": ["portrait", "landscape"] },
          "page_dimensions": {
            "type": "object",
            "properties": {
              "width_pt": { "type": "number" },
              "height_pt": { "type": "number" },
              "width_cm": { "type": "number" },
              "height_cm": { "type": "number" }
            }
          },
          "margins_pt": {
            "type": "object",
            "properties": {
              "top": { "type": "number" },
              "bottom": { "type": "number" },
              "left": { "type": "number" },
              "right": { "type": "number" }
            }
          },
          "margins_cm": {
            "type": "object",
            "properties": {
              "top": { "type": "number" },
              "bottom": { "type": "number" },
              "left": { "type": "number" },
              "right": { "type": "number" }
            }
          }
        }
      }
    },
    "outline_hierarchy": {
      "type": "array",
      "description": "大纲层级与标题属性",
      "items": {
        "type": "object",
        "properties": {
          "level": { "type": "integer", "minimum": 0, "maximum": 3 },
          "text": { "type": "string" },
          "font_size_pt": { "type": "number" },
          "bold": { "type": "boolean" },
          "style_name": { "type": "string" }
        }
      }
    },
    "table_structures": {
      "type": "array",
      "description": "表格几何与表单大纲容器",
      "items": {
        "type": "object",
        "properties": {
          "table_index": { "type": "integer" },
          "rows_count": { "type": "integer" },
          "cols_count": { "type": "integer" },
          "estimated_col_widths_pt": { "type": "array", "items": { "type": "number" } },
          "table_category": { 
            "type": "string", 
            "enum": ["data_table", "section_form_container", "schedule_gantt_table", "approval_signoff_table"] 
          },
          "has_nested_tables": { "type": "boolean", "description": "单元格内是否存在嵌套子表格" },
          "nested_tables_count": { "type": "integer", "description": "嵌套子表格数量" },
          "table_notes": { "type": "array", "items": { "type": "string" }, "description": "表底注释与附注" },
          "nested_form_sections": {
            "type": "array",
            "items": {
              "type": "object",
              "properties": {
                "row_index": { "type": "integer" },
                "header_cue": { "type": "string" }
              }
            }
          }
        }
      }
    },
    "images_and_captions": {
      "type": "array",
      "description": "图表与题注规范",
      "items": {
        "type": "object",
        "properties": {
          "type": { "type": "string", "enum": ["figure_caption", "table_caption"] },
          "para_index": { "type": "integer" },
          "caption_label": { "type": "string" },
          "caption_number": { "type": "string" },
          "caption_title": { "type": "string" },
          "style_name": { "type": "string" }
        }
      }
    },
    "citations_and_references": {
      "type": "object",
      "description": "引文与文末参考文献体例",
      "properties": {
        "citation_format": { "type": "string" },
        "sample_citations_detected": { "type": "array", "items": { "type": "string" } },
        "total_references_detected": { "type": "integer" },
        "reference_entry_style": { "type": "string" },
        "sample_ref_entries": { "type": "array", "items": { "type": "string" } }
      }
    },
    "visual_qa_status": {
      "type": "object",
      "description": "视觉排版渲染检验状态与指引",
      "properties": {
        "is_visual_render_complete": { "type": "boolean" },
        "disclaimer": { "type": "string" },
        "recommended_render_command": { "type": "string" }
      }
    }
  }
}
```

---

## 二、占位符命名契约（PII Replacement Standards）

下游 AI 在消费规范契约时，应识别并使用以下保留占位符进行内容合成：

| 占位符宏定义 | 含义说明 | 示例填充内容（下游课题） |
|---|---|---|
| `{{STUDENT_NAME}}` | 研究生姓名 | 张明远 / 合成作者 |
| `{{SUPERVISOR_NAME}}` | 指导教师姓名 | 李华 教授 |
| `{{STUDENT_ID}}` | 学号 | 202420108899 |
| `{{DEPARTMENT}}` | 所在学院或系所 | 人工智能与自动化学院 |
| `{{MAJOR}}` | 学科专业名称 | 计算机科学与技术（工学） |
| `{{THESIS_TITLE}}` | 学位（毕业）论文题目 | 基于几何抽象语法树的文档逆向系统 |
| `{{SUBMISSION_DATE}}` | 提交/开题答辩年月 | 二〇二六年十月 |
| `{{DATE_RANGE}}` | 阶段任务起止时间跨度 | 2026.09 - 2026.11 |
| `{{RESEARCH_BACKGROUND}}` | 立题背景阐述占位区 | [针对目标工程背景阐述时代意义与行业痛点] |
| `{{RESEARCH_TARGETS}}` | 研究目标分点阐述占位区 | [分点阐述1、2、3核心科学或工程目标] |

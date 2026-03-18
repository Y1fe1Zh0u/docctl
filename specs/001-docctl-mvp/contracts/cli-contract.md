# CLI Contract: docctl MVP

**Date**: 2026-03-18
**Branch**: 001-docctl-mvp

所有命令默认输出 JSON。`--text` 切换为人读格式。写操作均需 `--rev <rev>`。

---

## 会话管理

### open

```
docctl open <file_path> [--json]
```

**输入**: `.docx` 文件路径（会验证文件内容是否为合法 docx，不仅检查扩展名）
**输出**:
```json
{
  "ok": true,
  "data": {
    "session_id": "s1a2b3",
    "source_path": "/abs/path/report.docx",
    "rev": 0
  }
}
```
**错误**: `file_not_found`, `invalid_docx`

---

### close

```
docctl close <session_id>
```

**输出**:
```json
{ "ok": true, "data": { "session_id": "s1a2b3", "closed": true } }
```
**错误**: `session_not_found`

---

### save

```
docctl save <session_id> [--force]
```

**输出**:
```json
{ "ok": true, "data": { "saved_to": "/abs/path/report.docx" } }
```
**错误**: `session_not_found`, `permission_denied`, `source_changed`

> 默认校验源文件 hash，若源文件被外部修改则返回 `source_changed`。`--force` 跳过校验强制覆盖。

---

### save-as

```
docctl save-as <session_id> <output_path>
```

**输出**:
```json
{ "ok": true, "data": { "saved_to": "/abs/path/output.docx" } }
```
**错误**: `session_not_found`, `permission_denied`

---

## 只读查询

### outline

```
docctl outline <session_id> [--json | --text]
```

**输出**:
```json
{
  "ok": true,
  "data": {
    "session_id": "s1a2b3",
    "rev": 12,
    "blocks": [
      {
        "node_id": "blk_a3f9c12d4e56",
        "display": "p:0",
        "type": "paragraph",
        "style": "Heading 1",
        "text": "项目背景"
      },
      {
        "node_id": "blk_b7e2f45a1c89",
        "display": "t:0",
        "type": "table",
        "rows": 3,
        "cols": 4,
        "cells": [
          { "cell_id": "cell_b7e2_r0c0", "row": 0, "col": 0, "text_preview": "指标名称" }
        ]
      }
    ]
  }
}
```

---

### inspect

```
docctl inspect <session_id> <node_id> [--json | --text]
```

**输出（段落）**:
```json
{
  "ok": true,
  "data": {
    "node_id": "blk_a3f9c12d4e56",
    "display": "p:0",
    "type": "paragraph",
    "rev": 12,
    "style": "Heading 1",
    "text": "项目背景",
    "alignment": "left",
    "runs": [
      { "run_id": "run_001", "text": "项目背景", "bold": false, "italic": false, "font_size": 16 }
    ],
    "path": { "block_index": 0 }
  }
}
```

**输出（表格单元格）**:
```
docctl inspect <session_id> <cell_id> [--json | --text]
```
```json
{
  "ok": true,
  "data": {
    "cell_id": "cell_b7e2_r1c2",
    "table_node_id": "blk_b7e2f45a1c89",
    "row": 1, "col": 2,
    "text": "99.8%",
    "paragraphs": [...]
  }
}
```

**错误**: `session_not_found`, `node_not_found`

---

### stats

```
docctl stats <session_id> [--json | --text]
```

**输出**:
```json
{
  "ok": true,
  "data": {
    "session_id": "s1a2b3",
    "rev": 12,
    "paragraph_count": 42,
    "table_count": 3,
    "word_count": 1850,
    "char_count": 9200
  }
}
```

---

### search

```
docctl search <session_id> <keyword> [--json | --text]
```

**输出**:
```json
{
  "ok": true,
  "data": {
    "keyword": "关键词",
    "matches": [
      {
        "node_id": "blk_a3f9c12d4e56",
        "display": "p:3",
        "type": "paragraph",
        "text_preview": "...包含关键词的上下文..."
      }
    ]
  }
}
```

---

## 段落编辑

所有写操作需 `--rev <rev>`，成功后返回新 rev。

### insert-paragraph

```
docctl insert-paragraph <session_id> --after <node_id> --rev <rev> --text <text> [--style <style>]
```

**输出**:
```json
{
  "ok": true,
  "rev": 13,
  "snapshot_id": "snap_004",
  "data": {
    "node_id": "blk_new123",
    "display": "p:4",
    "text": "新段落"
  }
}
```

---

### replace-paragraph

```
docctl replace-paragraph <session_id> --target <node_id> --rev <rev> --text <text>
```

---

### append-text

```
docctl append-text <session_id> --target <node_id> --rev <rev> --text <text>
```

---

### prepend-text

```
docctl prepend-text <session_id> --target <node_id> --rev <rev> --text <text>
```

---

### delete-paragraph

```
docctl delete-paragraph <session_id> --target <node_id> --rev <rev>
```

**输出**:
```json
{ "ok": true, "rev": 14, "snapshot_id": "snap_005", "data": { "deleted": "blk_a3f9c12d4e56" } }
```

**错误**: `session_not_found`, `rev_mismatch`, `node_not_found`

---

## 样式与格式

### style-set

```
docctl style-set <session_id> --target <node_id> --rev <rev> --style <style_name>
```

**错误**: `session_not_found`, `rev_mismatch`, `node_not_found`, `invalid_style`

---

### format-paragraph

```
docctl format-paragraph <session_id> --target <node_id> --rev <rev> --alignment <left|center|right|justify>
```

**错误**: `session_not_found`, `rev_mismatch`, `node_not_found`, `invalid_alignment`

---

### format-run

```
docctl format-run <session_id> --target <node_id> --rev <rev> [--bold <true|false>] [--italic <true|false>] [--font-size <pt>] [--font-color <hex>]
```

**错误**: `session_not_found`, `rev_mismatch`, `node_not_found`, `invalid_color`

---

## 表格操作

### table-set-cell

```
docctl table-set-cell <session_id> --table <node_id> --rev <rev> --row <n> --col <n> --text <text>
```

---

### table-add-row

```
docctl table-add-row <session_id> --table <node_id> --rev <rev> --after <row_index>
```

> 新行复制 `after_row` 所在行的结构（列数、单元格属性），非最后一行。

**错误**: `session_not_found`, `rev_mismatch`, `node_not_found`, `index_out_of_range`

---

## 快照

### snapshot-create

```
docctl snapshot-create <session_id> --label <label>
```

**输出**:
```json
{ "ok": true, "data": { "id": "snap_006", "label": "before-edit", "type": "manual" } }
```

> label 自动 sanitize（去除路径分隔符、`..`），文件名格式 `{snap_id}_{label}.docx`。

**错误**: `session_not_found`, `invalid_label`

---

### snapshot-list

```
docctl snapshot-list <session_id> [--json | --text]
```

**输出**:
```json
{
  "ok": true,
  "data": {
    "snapshots": [
      { "id": "snap_001", "label": "auto-1-20260318T143022", "type": "auto", "created_at": "...", "rev_before": 1 },
      { "id": "snap_002", "label": "before-edit", "type": "manual", "created_at": "...", "rev_before": 5 }
    ]
  }
}
```

---

### snapshot-restore

```
docctl snapshot-restore <session_id> <snapshot_id>
```

**输出**:
```json
{ "ok": true, "data": { "restored_from": "snap_002", "rev": 15 } }
```

**错误**: `session_not_found`, `snapshot_not_found`

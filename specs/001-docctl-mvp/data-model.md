# Data Model: docctl MVP

**Date**: 2026-03-18
**Branch**: 001-docctl-mvp

---

## 实体关系

```
Session 1──* Snapshot
Session 1──1 Manifest
Document 1──* Node (paragraph | table)
Table    1──* Cell
Cell     1──* Node (paragraph)
```

---

## Session

会话是 docctl 的核心上下文，对应磁盘上的一个目录。

```
~/.docctl/sessions/<session_id>/
  working.docx        # 工作副本
  manifest.json       # 会话元数据
  session.lock        # 文件锁
  snapshots/
    snap_001_auto-1-20260318T143022.docx
    snap_002_before-edit.docx
```

> 存储根目录默认 `~/.docctl/sessions/`，可通过 `DOCCTL_SESSIONS_ROOT` 环境变量覆盖。

### Manifest (manifest.json)

```json
{
  "session_id": "s1a2b3",
  "source_path": "/abs/path/report.docx",
  "working_path": "~/.docctl/sessions/s1a2b3/working.docx",
  "created_at": "2026-03-18T14:30:00Z",
  "updated_at": "2026-03-18T14:35:00Z",
  "rev": 12,
  "source_hash": "a1b2c3d4e5f6...",
  "snapshots": [
    {
      "id": "snap_001",
      "label": "auto-1-20260318T143022",
      "type": "auto",
      "path": "snapshots/snap_001_auto-1-20260318T143022.docx",
      "created_at": "2026-03-18T14:30:22Z",
      "rev_before": 1
    },
    {
      "id": "snap_002",
      "label": "before-edit",
      "type": "manual",
      "path": "snapshots/snap_002_before-edit.docx",
      "created_at": "2026-03-18T14:32:00Z",
      "rev_before": 5
    }
  ]
}
```

**字段说明**:

| 字段 | 类型 | 说明 |
|------|------|------|
| session_id | string | 6位字母数字，如 `s1a2b3` |
| source_path | string | 原始文件绝对路径 |
| working_path | string | working.docx 绝对路径 |
| created_at | ISO8601 | 会话创建时间 |
| updated_at | ISO8601 | 最后写操作时间 |
| rev | int | 当前文档版本号，从 0 开始，每次写操作递增 |
| source_hash | string | 源文件 SHA256，`save` 时校验是否被外部修改 |
| snapshots | array | 快照列表，按创建时间升序 |

**约束**:
- `session_id` 全局唯一，随机生成
- `rev` 单调递增，不可回退（restore 后 rev 继续递增）
- 自动快照（type=auto）最多保留 20 个，超出时删除最旧的

---

## Node

文档中的一个顶层 block 单元。

### Paragraph Node

```json
{
  "node_id": "blk_a3f9c12d4e56",
  "display": "p:3",
  "type": "paragraph",
  "rev": 12,
  "style": "Heading 2",
  "text": "项目背景",
  "path": {
    "block_index": 2
  }
}
```

### Table Node

```json
{
  "node_id": "blk_b7e2f45a1c89",
  "display": "t:1",
  "type": "table",
  "rev": 12,
  "rows": 3,
  "cols": 4,
  "path": {
    "block_index": 5
  },
  "cells": [
    {
      "cell_id": "cell_b7e2_r0c0",
      "row": 0,
      "col": 0,
      "text_preview": "指标名称"
    },
    {
      "cell_id": "cell_b7e2_r0c1",
      "row": 0,
      "col": 1,
      "text_preview": "Q1"
    }
  ]
}
```

**字段说明**:

| 字段 | 类型 | 说明 |
|------|------|------|
| node_id | string | `blk_` + SHA256(xml+position)[:12]，跨会话稳定 |
| display | string | 展示地址，`p:<n>` 或 `t:<n>`，仅展示用 |
| type | enum | `paragraph` \| `table` |
| rev | int | 生成此节点时的文档 rev |
| style | string | 段落样式名，如 `Normal`、`Heading 1` |
| text | string | 段落全文（表格节点无此字段） |
| path.block_index | int | 在文档顶层 block 列表中的位置（0-based） |
| cells | array | 表格节点专有，单元格摘要列表 |

**约束**:
- `node_id` 在写操作后可能变化，调用方不得跨写操作缓存
- `display` 地址不得用于写操作，仅供人读
- `rev` 字段与 manifest.rev 一致时，node_id 有效

---

## Cell（表格单元格）

```json
{
  "cell_id": "cell_b7e2_r1c2",
  "table_node_id": "blk_b7e2f45a1c89",
  "row": 1,
  "col": 2,
  "text": "99.8%",
  "paragraphs": [
    {
      "node_id": "blk_c9d1e23f5a67",
      "display": "t:1.r:1.c:2.p:0",
      "type": "paragraph",
      "style": "Normal",
      "text": "99.8%"
    }
  ]
}
```

**字段说明**:

| 字段 | 类型 | 说明 |
|------|------|------|
| cell_id | string | `cell_<table_hash_prefix>_r<row>c<col>` |
| table_node_id | string | 所属表格的 node_id |
| row | int | 行索引（0-based） |
| col | int | 列索引（0-based） |
| text | string | 单元格全文（多段落合并，换行符分隔） |
| paragraphs | array | 单元格内段落列表（`inspect` 时返回） |

---

## Snapshot

```json
{
  "id": "snap_003",
  "label": "auto-12-20260318T143500",
  "type": "auto",
  "path": "snapshots/snap_003_auto-12-20260318T143500.docx",
  "created_at": "2026-03-18T14:35:00Z",
  "rev_before": 12
}
```

| 字段 | 类型 | 说明 |
|------|------|------|
| id | string | `snap_` + 3位零填充序号 |
| label | string | 自动快照：`auto-<rev>-<timestamp>`；手动：用户指定（自动 sanitize） |
| type | enum | `auto` \| `manual` |
| path | string | 相对于 session 目录的路径，格式 `snapshots/{snap_id}_{label}.docx` |
| rev_before | int | 快照创建时的 rev（恢复后 rev 从此值继续） |

---

## 错误响应

所有命令的错误统一格式：

```json
{
  "ok": false,
  "error": "rev_mismatch",
  "message": "Expected rev 12, got 11. Run 'outline' to refresh.",
  "current_rev": 12
}
```

**错误码表**:

| error | 触发条件 |
|-------|---------|
| `session_not_found` | session_id 不存在 |
| `session_locked` | 会话被其他进程锁定 |
| `rev_mismatch` | 提供的 rev 与当前 rev 不符 |
| `node_not_found` | node_id 在当前文档中不存在 |
| `file_not_found` | 源文件路径不存在 |
| `invalid_docx` | 文件不是有效的 .docx |
| `snapshot_not_found` | snapshot id 不存在 |
| `index_out_of_range` | 表格行列索引越界 |
| `permission_denied` | 目标路径无写权限 |
| `source_changed` | save 时源文件已被外部修改（需 `--force` 覆盖） |
| `invalid_style` | style-set 中指定的样式名不存在 |
| `invalid_alignment` | format-paragraph 中对齐值无效 |
| `invalid_color` | format-run 中颜色值格式无效 |
| `invalid_label` | snapshot label 包含非法字符 |

---

## 成功响应

所有命令的成功统一格式：

```json
{
  "ok": true,
  "data": { ... }
}
```

写操作额外包含：

```json
{
  "ok": true,
  "data": { ... },
  "rev": 13,
  "snapshot_id": "snap_004"
}
```

# Agent 集成指南

docctl 的设计目标是让 AI Agent 通过 CLI 命令编辑 .docx 文件。这篇文档说明 agent 怎么用。

## 给 Agent 的 System Prompt

把下面这段加到 agent 的 system prompt 里，它就知道怎么调用 docctl 了：

```
你可以通过 docctl CLI 编辑 .docx 文件。所有命令返回 JSON。

工作流程：
1. docctl open <file> — 打开文件，拿到 session_id 和 rev
2. docctl outline <sid> — 查看文档结构，拿到每个 block 的 node_id
3. docctl search <sid> <keyword> — 搜索内容定位目标
4. docctl inspect <sid> <node_id> — 查看节点详情（runs、格式）
5. 用写命令编辑（必须传 --rev，不匹配会被拒绝）
6. docctl save <sid> — 保存回源文件
7. docctl close <sid> — 关闭会话

写命令：
- replace-paragraph <sid> --target <node_id> --rev <n> --text "..."
- insert-paragraph <sid> --after <node_id> --rev <n> --text "..." [--style "..."]
- delete-paragraph <sid> --target <node_id> --rev <n>
- style-set <sid> --target <node_id> --rev <n> --style "Heading 1"
- format-run <sid> --target <node_id> --rev <n> [--bold] [--italic] [--font-size 14] [--font-color FF0000]
- format-paragraph <sid> --target <node_id> --rev <n> --alignment center
- table-set-cell <sid> --table <node_id> --rev <n> --row <r> --col <c> --text "..."
- table-add-row <sid> --table <node_id> --rev <n> --after <row_index>

快照：
- snapshot create <sid> --label "checkpoint"
- snapshot list <sid>
- snapshot restore <sid> <snapshot_id>

注意：
- 每次写操作后 rev 会递增，node_id 可能变化，需要重新 outline
- 写操作失败不会递增 rev
- 改错了用 snapshot restore 回滚
```

## Agent 调用模式

### 模式 1：直接 shell 调用

Agent 有 shell 访问权限时，直接执行命令：

```bash
docctl open /path/to/report.docx
docctl outline a1b2c3
docctl replace-paragraph a1b2c3 --target blk_xxx --rev 0 --text "新内容"
docctl save a1b2c3
docctl close a1b2c3
```

### 模式 2：MCP Tool

把 docctl 包装成 MCP tool，agent 通过 tool_use 调用。每个命令对应一个 tool：

```json
{
  "name": "docctl",
  "description": "编辑 .docx 文件",
  "input_schema": {
    "type": "object",
    "properties": {
      "command": {"type": "string"},
      "args": {"type": "array", "items": {"type": "string"}}
    }
  }
}
```

MCP server 实现就是 subprocess 调用 docctl CLI，返回 JSON 输出。

### 模式 3：Python 直接调用

不想走 CLI 的话，也可以直接 import：

```python
from docctl.session.store import create_session, load_session
from docctl.docx.loader import load_document, save_document
from docctl.docx.query import outline, search, inspect_node
from docctl.docx.paragraph_ops import replace_paragraph
from docctl.session.write_op import execute_write_op
```

## Agent 工作流示例

### 示例 1：修改一个段落

```
Agent 思考：用户要把摘要里的"增长 23%"改成"增长 35%"

1. docctl open report.docx
   → session_id: a1b2c3, rev: 0

2. docctl search a1b2c3 "增长 23%"
   → matches: [{node_id: "blk_xxx", display: "p:2", text_preview: "...增长 23%..."}]

3. docctl inspect a1b2c3 blk_xxx
   → 看到完整文本和 runs

4. docctl replace-paragraph a1b2c3 --target blk_xxx --rev 0 --text "...增长 35%..."
   → rev: 1

5. docctl save a1b2c3
6. docctl close a1b2c3
```

### 示例 2：跨段落+表格协调编辑

```
Agent 思考：收入从 3200 改成 4100，需要同时改表格和摘要段落

1. docctl open report.docx → sid, rev=0
2. docctl search sid "3200" → 找到 2 处：p:2 和 table cell_r1c1
3. docctl snapshot create sid --label "before-edit"  # 安全起见先存档

4. docctl table-set-cell sid --table blk_tbl --rev 0 --row 1 --col 1 --text "4100"
   → rev: 1

5. docctl outline sid  # 刷新，拿到最新 node_id
6. docctl replace-paragraph sid --target blk_summary --rev 1 --text "...收入 4100 万..."
   → rev: 2

7. docctl search sid "3200"  # 验证：应该 0 matches
8. docctl search sid "4100"  # 验证：应该 2 matches

9. docctl save sid
10. docctl close sid
```

### 示例 3：出错回滚

```
Agent 思考：改错了，需要撤销

1. (之前的编辑操作...)
2. docctl snapshot list sid → 找到 snap_003 是出错前的状态
3. docctl snapshot restore sid snap_003 → rev: N+1，文档恢复
4. 继续正确的编辑
```

## Agent 常见错误和处理

| 错误码 | 原因 | Agent 应该怎么做 |
|--------|------|-----------------|
| `rev_mismatch` | 传的 rev 过期了 | 重新 `outline` 拿最新 rev |
| `node_not_found` | node_id 在当前 rev 不存在 | 重新 `outline` 拿最新 node_id |
| `source_changed` | 源文件被外部修改 | 用 `--force` 或 `save-as` |
| `invalid_style` | 样式名不存在 | 用 `inspect` 查看可用样式 |
| `session_locked` | 其他进程在操作 | 等一下重试 |

## 关键约束

1. **先读后写**：永远先 `outline` / `search` 确认目标，再编辑
2. **每次写后刷新**：写操作会改变 node_id，必须重新 `outline`
3. **传正确的 rev**：不要缓存 rev，用上一次操作返回的 rev
4. **复杂操作前存档**：`snapshot create` 是免费的，多用
5. **验证结果**：编辑后用 `search` 确认改动生效、没有遗漏

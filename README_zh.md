# docctl

`.docx` 文件的结构化编辑 CLI。把 Word 文档的读写操作封装成 JSON 输入输出的命令行接口，给 AI Agent 或自动化脚本调用。

基于 python-docx，加了 session 管理、版本控制（rev 乐观锁）、自动快照和内容寻址（node_id）。

[English](README.md)

## 安装

```bash
pip install -e .
```

## 基本用法

```bash
# 打开文档，创建 session
docctl open report.docx

# 查看文档结构
docctl outline <session_id>

# 搜索内容
docctl search <session_id> "关键词"

# 编辑（需要传 --rev 防止并发冲突）
docctl replace-paragraph <session_id> --target <node_id> --rev 0 --text "新内容"

# 保存回源文件
docctl save <session_id>

# 关闭 session
docctl close <session_id>
```

所有命令输出 JSON：

```json
{"ok": true, "data": {"session_id": "a1b2c3", "rev": 0}}
{"ok": false, "error": "rev_mismatch", "message": "Expected rev 2, got 1."}
```

## 命令列表

| 分类 | 命令 |
|------|------|
| Session | `open`, `close`, `save [--force]`, `save-as` |
| 查询 | `outline`, `inspect`, `search`, `stats` |
| 段落编辑 | `insert-paragraph`, `replace-paragraph`, `delete-paragraph`, `append-text`, `prepend-text` |
| 样式 | `style-set`, `format-paragraph`, `format-run` |
| 表格 | `table-set-cell`, `table-add-row` |
| 快照 | `snapshot create`, `snapshot list`, `snapshot restore` |

所有写命令需要 `--rev <当前版本号>`。

## 设计要点

- session 工作在源文件的副本上，`save` 前源文件不会被修改
- 每次写操作自动创建快照，可以随时 `snapshot restore` 回滚
- node_id 基于内容 hash（`blk_` + SHA256[:12]），同一个 rev 内稳定
- 写操作必须传当前 rev，不匹配就拒绝，防止基于过期状态编辑
- session 存储在 `~/.docctl/sessions/`，可通过 `DOCCTL_SESSIONS_ROOT` 环境变量覆盖

## Agent 调用流程

```
1. open        → 拿到 session_id 和 rev
2. outline     → 了解文档结构，拿到 node_id
3. search      → 找到目标内容
4. edit        → 带 --rev 编辑（拿到新 rev）
5. 重复 2-4
6. save        → 写回源文件
7. close       → 清理
```

## Playground

`playground/` 下有演示脚本，跑完生成每一步的 .docx 和 HTML 可视化：

```bash
python playground/demo.py           # 基础流程
python playground/demo_complex.py   # 复杂场景
```

## 技术栈

Python 3.11+ · typer · python-docx · lxml · filelock

## License

[MIT](LICENSE)

# docctl

docctl 是一个 `.docx` 文件的结构化编辑 CLI。它把 Word 文档的读写操作封装成 JSON 输入输出的命令行接口，主要给 AI Agent 或自动化脚本调用。

基于 python-docx，在上面加了 session 管理、版本控制（rev 乐观锁）、自动快照和内容寻址（node_id）。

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

**Session**: `open`, `close`, `save [--force]`, `save-as`

**读取**: `outline`, `inspect`, `search`, `stats`

**写入**（均需 `--rev`）: `replace-paragraph`, `insert-paragraph`, `delete-paragraph`, `style-set`, `format-paragraph`, `format-run`, `table-set-cell`, `table-add-row`

**快照**: `snapshot create`, `snapshot list`, `snapshot restore`

## 几个设计点

- session 工作在源文件的副本上，`save` 前源文件不会被修改
- 每次写操作自动创建快照，可以随时 `snapshot restore` 回滚
- node_id 基于内容 hash（`blk_` + SHA256[:12]），同一个 rev 内稳定
- 写操作必须传当前 rev，不匹配就拒绝，防止基于过期状态编辑
- session 存储在 `~/.docctl/sessions/`，可通过 `DOCCTL_SESSIONS_ROOT` 环境变量覆盖

## Playground

`playground/` 下有两个演示脚本，跑完会生成每一步的 .docx 文件和 HTML 可视化页面：

```bash
python playground/demo.py           # 基础流程
python playground/demo_complex.py   # 复杂场景（跨段落+表格协调编辑、快照回滚）
```

## 项目结构

```
src/docctl/
  cli.py              # 命令入口
  errors.py            # 错误码
  models/              # Manifest, Node, CellSummary 等数据结构
  session/             # session CRUD, 写操作封装, filelock
  docx/                # 文档操作（walker, query, resolver, 各类 ops）
  snapshot/            # 快照管理
  output/              # JSON 输出
tests/                 # pytest 测试
playground/            # 演示脚本
specs/                 # 设计文档
```

## 依赖

Python 3.11+, python-docx, lxml, typer, filelock

## License

MIT

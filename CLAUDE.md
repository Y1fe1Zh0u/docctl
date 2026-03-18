# docctl

面向 Agent 的 `.docx` 结构化编辑 CLI 工具。

## Quick Start

```bash
source .venv/bin/activate
pytest -q                # 跑测试
docctl --help            # CLI 入口
```

## Tech Stack

- Python 3.11+, hatchling 构建
- typer (CLI), python-docx + lxml (docx XML), filelock (并发锁)
- pytest (测试), fixtures 在 `tests/fixtures/`

## Project Layout

```
src/docctl/
  cli.py                 # typer app，所有命令入口
  errors.py              # 错误码 + DocctlError
  models/
    session.py           # Manifest / Snapshot dataclass
    node.py              # Node / CellSummary / Run / Cell dataclass
  session/
    store.py             # session CRUD，存储在 ~/.docctl/sessions/
    write_op.py          # 写操作流程：lock → rev check → snapshot → op → save
    locking.py           # filelock 封装
  docx/
    loader.py            # load/save Document
    walker.py            # 遍历 body blocks → Node 列表
    resolver.py          # node_id / cell_id → lxml element
    query.py             # outline, inspect, stats, search
    paragraph_ops.py     # insert / replace / delete / append / prepend
    style_ops.py         # set_style, set_alignment
    run_ops.py           # format_runs (bold/italic/size/color)
    table_ops.py         # set_cell_text, add_row_after
  snapshot/
    manager.py           # create / list / restore / auto_cleanup
  output/
    renderers.py         # JSON 输出 render_success / render_error
tests/
  fixtures/              # .docx 测试文件
```

## Key Conventions

- 所有写操作必须传 `--rev <rev>`，rev 不匹配时拒绝（`rev_mismatch`）
- 每次写操作前自动创建快照，auto 快照最多保留 20 个
- node_id = `blk_` + SHA256(xml_content + block_index)[:12]
- display 地址（p:3, t:1）仅展示用，不作为写入句柄
- 所有命令默认 JSON 输出
- 错误响应统一格式：`{"ok": false, "error": "<code>", "message": "..."}`
- 会话存储在 `~/.docctl/sessions/`，跨 cwd 可用；可通过 `DOCCTL_SESSIONS_ROOT` 环境变量覆盖
- `open` 在创建 session 前验证文件内容是合法 docx，不仅检查扩展名
- `save` 校验 `source_hash`，源文件被外部修改时返回 `source_changed`，需 `--force` 覆盖
- 快照 label 自动 sanitize，文件名格式 `{snap_id}_{label}.docx` 防同名覆盖和路径穿越
- 表格 search/stats 基于 cell 全文（`text_full`），outline 中 `text_preview` 截断到 50 字符
- `style-set`/`format-paragraph`/`format-run` 校验输入，无效值返回结构化错误
- `table-add-row` 复制 `after_row` 所在行结构

## Error Codes

| code | 触发条件 |
|------|---------|
| `session_not_found` | session_id 不存在 |
| `session_locked` | 会话被其他进程锁定 |
| `rev_mismatch` | 提供的 rev 与当前 rev 不符 |
| `node_not_found` | node_id 在当前文档中不存在 |
| `file_not_found` | 源文件路径不存在 |
| `invalid_docx` | 文件不是有效的 .docx |
| `snapshot_not_found` | snapshot id 不存在 |
| `index_out_of_range` | 表格行列索引越界 |
| `permission_denied` | 目标路径无写权限 |
| `source_changed` | save 时源文件已被外部修改 |
| `invalid_style` | 样式名不存在 |
| `invalid_alignment` | 对齐值无效（需 left/center/right/justify） |
| `invalid_color` | 颜色值格式无效（需 6 位 hex） |
| `invalid_label` | snapshot label 包含非法字符 |

## Coding Style

遵循 Linux 内核精神的 Python 风格，核心原则：可读、直接、不过度设计。

- 函数短小，只做一件事。超过 40 行考虑拆分，超过 4 层缩进必须重构
- 提前返回，减少嵌套。用 guard clause 把错误路径先排掉
- 命名清晰胜过注释。变量名、函数名要让意图一目了然，不用缩写（除非是领域内公认的）
- 不写没用的注释。代码能说清楚的不加注释，注释只解释 why，不解释 what
- 不做投机性抽象。三次重复之前不提取公共函数，不为假想的未来需求写代码
- 每个模块有明确的单一职责。`walker` 只遍历，`resolver` 只定位，`query` 只查询
- 错误处理在边界做。内部函数信任调用方，校验放在入口层（CLI 命令、公开 API）
- 不吞异常。要么处理，要么让它传播，不写空的 `except: pass`
- import 放文件顶部，除非有循环依赖需要延迟导入
- 类型标注用于公开接口和数据模型，内部工具函数可省略
- 测试覆盖行为而非实现。测试函数名描述场景：`test_save_rejects_when_source_changed`
- 不 mock 能直接测的东西。用真实 .docx fixture，不 mock python-docx 内部

## Testing

```bash
source .venv/bin/activate
pytest -q                # 快速跑全量
pytest -q --tb=short     # 失败时显示简短 traceback
pytest tests/test_xxx.py # 跑单个文件
```

- 每次改完代码必须跑 `pytest -q` 确认全绿再提交
- 新功能和 bugfix 必须带对应测试
- 测试文件命名 `test_<module>.py`，放 `tests/` 下
- fixture .docx 文件放 `tests/fixtures/`
- 测试函数名描述场景，不描述实现：`test_save_rejects_when_source_changed`
- 优先测边界条件和错误路径，happy path 不够

## Spec Artifacts

- Spec: `specs/001-docctl-mvp/spec.md`
- Plan: `specs/001-docctl-mvp/plan.md`
- Data Model: `specs/001-docctl-mvp/data-model.md`
- CLI Contract: `specs/001-docctl-mvp/contracts/cli-contract.md`
- Research: `specs/001-docctl-mvp/research.md`
- Tasks: `specs/001-docctl-mvp/tasks.md`
- Checklist: `specs/001-docctl-mvp/checklists/requirements.md`

## Workflow

- 每次 spec/实现完成后，必须同步更新相关文档（spec.md、plan.md、data-model.md、cli-contract.md、CLAUDE.md）
- 文档更新范围：新增/变更的命令签名、错误码、数据模型字段、存储路径、行为约定
- 文档和代码不一致时以代码为准，但必须尽快修正文档

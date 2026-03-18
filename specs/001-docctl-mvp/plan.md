# Implementation Plan: docctl MVP

**Branch**: `001-docctl-mvp`
**Created**: 2026-03-18
**Spec**: [spec.md](spec.md)
**Data Model**: [data-model.md](data-model.md)
**CLI Contract**: [contracts/cli-contract.md](contracts/cli-contract.md)
**Research**: [research.md](research.md)

---

## Technical Context

| 项目 | 决策 |
|------|------|
| 语言 | Python 3.11+ |
| CLI 框架 | typer |
| docx 操作 | python-docx + lxml（XML 层直接操作） |
| 文件锁 | filelock |
| 数据序列化 | 标准 json + dataclasses |
| 测试框架 | pytest |
| 打包 | pyproject.toml + hatchling |
| 会话存储 | 磁盘（`.docctl/sessions/<sid>/`） |
| node_id 生成 | SHA256(xml_content + position)[:12]，前缀 `blk_` |

---

## 目录结构

```
word-cli/
  pyproject.toml
  src/
    docctl/
      __init__.py
      cli.py              # typer app，所有命令注册
      errors.py           # 错误码常量 + DocctlError
      models/
        session.py        # Manifest, Snapshot dataclass
        node.py           # Node, Cell dataclass
      session/
        store.py          # 会话 CRUD
        locking.py        # FileLock 封装
      docx/
        loader.py         # Document 加载/保存
        walker.py         # block 遍历，生成 Node 列表
        resolver.py       # node_id / cell_id → lxml element
        query.py          # outline / inspect / search / stats
        paragraph_ops.py  # insert / replace / delete / append / prepend
        run_ops.py        # format-run
        table_ops.py      # set-cell / add-row
        style_ops.py      # style-set / format-paragraph
      snapshot/
        manager.py        # 快照创建/列表/恢复/自动清理
      output/
        renderers.py      # JSON / text 输出
  tests/
    fixtures/
      simple_paragraphs.docx
      headings_and_body.docx
      mixed_runs.docx
      simple_table.docx
    test_session.py
    test_walker.py
    test_resolver.py
    test_paragraph_ops.py
    test_table_ops.py
    test_snapshot.py
    test_cli.py
```

---

## 实现阶段

### Phase 0: 项目骨架

**目标**: 可安装、可运行 `docctl --help`

1. 创建 `pyproject.toml`，依赖：`typer`, `python-docx`, `lxml`, `filelock`
2. 创建 `src/docctl/__init__.py` 和 `cli.py`（空 typer app）
3. 创建 `errors.py`，定义所有错误码和 `DocctlError`
4. 创建 `output/renderers.py`，实现 `render_success()` / `render_error()`

**交付标准**: `pip install -e .` 后 `docctl --help` 可运行

---

### Phase 1: 会话管理 + 只读查询

**目标**: `open` → `outline` → `inspect` → `stats` 完整链路

1. `models/session.py`：Manifest, Snapshot dataclass，JSON 序列化/反序列化
2. `models/node.py`：Node, Cell dataclass
3. `session/locking.py`：FileLock 封装，timeout=10，session_locked 错误
4. `session/store.py`：`create_session()`, `load_session()`, `save_manifest()`, `delete_session()`
5. `docx/loader.py`：`load_document()`, `save_document()`
6. `docx/walker.py`：遍历文档顶层 block，生成 Node 列表；表格节点包含 cell 摘要（cell_id、行列坐标、文本前50字符）
7. `docx/resolver.py`：`node_id → lxml element`，`cell_id → cell element`
8. `docx/query.py`：`outline()`, `inspect()`, `stats()`, `search()`
9. `cli.py`：注册 `open`, `close`, `save`, `save-as`, `outline`, `inspect`, `stats`, `search`
10. 测试：`test_session.py`, `test_walker.py`, `test_resolver.py`

**交付标准**:
- `docctl open report.docx` 返回 session_id
- `docctl outline <sid>` 返回 JSON 文档树
- `docctl inspect <sid> <node_id>` 返回节点详情

---

### Phase 2: 段落编辑 + rev 机制

**目标**: 安全的段落增删改，rev 过期拒绝

1. `docx/paragraph_ops.py`：
   - `insert_paragraph_after()`：lxml XML 层插入
   - `replace_paragraph()`：`clear()` + `add_run()`
   - `delete_paragraph()`：`getparent().remove()`
   - `append_text()` / `prepend_text()`
2. `snapshot/manager.py`：`create_snapshot()`, `list_snapshots()`, `restore_snapshot()`, `auto_cleanup()`（保留最近20个auto快照）
3. `cli.py`：注册 `insert-paragraph`, `replace-paragraph`, `delete-paragraph`, `append-text`, `prepend-text`；所有写命令执行流程：验证 rev → 创建自动快照 → 执行操作 → 递增 rev → 保存 manifest
4. 测试：`test_paragraph_ops.py`，覆盖 rev_mismatch、node_not_found、插入后地址漂移

**交付标准**:
- 写操作后旧 rev 被拒绝
- 插入/删除后 `outline` 返回更新树
- 每次写操作前自动快照

---

### Phase 3: 样式格式 + 快照命令

**目标**: 样式/格式操作，手动快照管理

1. `docx/style_ops.py`：`set_style()`, `set_paragraph_alignment()`
2. `docx/run_ops.py`：`format_runs()`（bold/italic/font_size/font_color，作用于段落所有 run）
3. `cli.py`：注册 `style-set`, `format-paragraph`, `format-run`, `snapshot-create`, `snapshot-list`, `snapshot-restore`
4. 测试：`test_snapshot.py`，覆盖自动清理、restore 后 rev 更新

**交付标准**:
- `style-set` 后 `inspect` 返回新样式
- `snapshot-restore` 后文档恢复，rev 更新

---

### Phase 4: 表格操作 + 集成测试

**目标**: 基础表格编辑，全链路集成测试

1. `docx/table_ops.py`：`set_cell_text()`, `add_row_after()`
2. `cli.py`：注册 `table-set-cell`, `table-add-row`
3. `tests/test_table_ops.py`：覆盖越界、rev_mismatch
4. `tests/test_cli.py`：端到端集成测试，覆盖 SC-001 ~ SC-007
5. 准备测试 fixture：`simple_paragraphs.docx`, `headings_and_body.docx`, `mixed_runs.docx`, `simple_table.docx`

**交付标准**:
- SC-007：8 个核心命令全部通过集成测试
- SC-006：100+ 段落文档 `outline` 在 2 秒内返回

---

## 关键实现细节

### rev 验证流程（所有写命令）

```
1. load_session(sid)           → 获取 manifest
2. acquire_lock(sid)           → filelock
3. if manifest.rev != req_rev  → raise RevMismatchError
4. create_auto_snapshot()      → 写操作前快照
5. load_document()             → 加载 working.docx
6. execute_operation()         → 实际修改
7. save_document()             → 写回 working.docx
8. manifest.rev += 1           → 递增
9. save_manifest()             → 持久化
10. release_lock()
11. return {ok, rev, snapshot_id, data}
```

### node_id 生成

```python
def make_node_id(element, block_index: int) -> str:
    xml = etree.tostring(element, encoding='unicode')
    h = hashlib.sha256(f"{xml}:{block_index}".encode()).hexdigest()[:12]
    return f"blk_{h}"
```

### 自动快照清理

- 每次写操作后检查 auto 快照数量
- 超过 20 个时删除最旧的 auto 快照文件 + manifest 记录
- manual 快照不受影响

### display 地址生成

- 顶层段落：`p:<n>`（只计段落）
- 顶层表格：`t:<n>`
- 单元格内段落：`t:<ti>.r:<ri>.c:<ci>.p:<pi>`

---

## 依赖清单

```toml
[project]
dependencies = [
  "typer>=0.12",
  "python-docx>=1.1",
  "lxml>=5.0",
  "filelock>=3.13",
]

[project.optional-dependencies]
dev = ["pytest>=8.0", "pytest-cov"]
```

---

## 风险与缓解

| 风险 | 缓解 |
|------|------|
| node_id 在编辑后变化，Agent 缓存失效 | 错误信息明确提示写后必须重新 outline |
| lxml XML 操作破坏文档结构 | 每次写操作前自动快照；集成测试用真实 .docx fixture |
| 并发写导致 manifest 不一致 | filelock 保证单写；锁超时 10s 返回 session_locked |
| 表格合并单元格导致行列索引错误 | 第一版只支持简单矩形表格，遇到合并单元格返回明确错误 |

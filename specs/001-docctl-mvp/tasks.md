# Tasks: docctl MVP

**Feature**: 001-docctl-mvp
**Branch**: `001-docctl-mvp`
**Spec**: spec.md | **Plan**: plan.md | **Data Model**: data-model.md | **Contract**: contracts/cli-contract.md

## Format: `[ID] [P?] [Story?] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (US1–US6)

---

## Phase 1: Setup (项目骨架)

**Purpose**: 可安装、可运行 `docctl --help`

- [X] T001 Create `pyproject.toml` with dependencies: typer>=0.12, python-docx>=1.1, lxml>=5.0, filelock>=3.13, pytest>=8.0 in `word-cli/pyproject.toml`
- [X] T002 Create package entry point `src/docctl/__init__.py` and empty typer app in `src/docctl/cli.py`
- [X] T003 [P] Create `src/docctl/errors.py` with all error codes (`session_not_found`, `session_locked`, `rev_mismatch`, `node_not_found`, `file_not_found`, `invalid_docx`, `snapshot_not_found`, `index_out_of_range`, `permission_denied`) and `DocctlError` exception class
- [X] T004 [P] Create `src/docctl/output/renderers.py` with `render_success(data, extra=None)` and `render_error(error_code, message, **kwargs)` — success format: `{"ok": true, "data": {...}}`, error format: `{"ok": false, "error": "...", "message": "..."}`

**Checkpoint**: `pip install -e .` → `docctl --help` 输出正常

---

## Phase 2: Foundational (核心基础设施)

**Purpose**: 所有 User Story 依赖的底层模块，必须先完成

⚠️ **CRITICAL**: 所有 User Story 阶段依赖此阶段完成

- [X] T005 Create `src/docctl/models/session.py` with `Snapshot` dataclass (id, label, type, path, created_at, rev_before) and `Manifest` dataclass (session_id, source_path, working_path, created_at, updated_at, rev, snapshots) with `to_dict()` / `from_dict()` methods
- [X] T006 [P] Create `src/docctl/models/node.py` with `Node` dataclass (node_id, display, type, rev, style, text, path, rows, cols, cells) and `Cell` dataclass (cell_id, table_node_id, row, col, text_preview, text, paragraphs) with `to_dict()` methods
- [X] T007 Create `src/docctl/session/locking.py` with `SessionLock` context manager wrapping `filelock.FileLock` at `<session_dir>/session.lock`, timeout=10s, raises `DocctlError("session_locked")` on timeout
- [X] T008 Create `src/docctl/session/store.py` with `create_session(source_path) -> Manifest`, `load_session(session_id) -> Manifest`, `save_manifest(manifest)`, `delete_session(session_id)` — sessions stored at `.docctl/sessions/<sid>/`; session_id is 6-char alphanumeric random string
- [X] T009 [P] Create `src/docctl/docx/loader.py` with `load_document(working_path) -> Document` and `save_document(doc, working_path)` using python-docx
- [X] T010 Create `src/docctl/docx/walker.py` with `walk_blocks(doc, rev) -> list[Node]` — iterates document body XML children, generates Node for each `<w:p>` (paragraph) and `<w:tbl>` (table); table nodes include cell summaries (cell_id=`cell_<hash_prefix>_r<row>c<col>`, text_preview=first 50 chars); node_id = `blk_` + SHA256(etree.tostring(element) + `:` + str(block_index))[:12]
- [X] T011 Create `src/docctl/docx/resolver.py` with `resolve_node(doc, node_id, rev) -> (element, block_index)` and `resolve_cell(doc, cell_id) -> cell_element` — rebuilds walker index and matches by node_id; raises `DocctlError("node_not_found")` if not found

**Checkpoint**: 基础模块就绪，所有 User Story 可并行开始

---

## Phase 3: User Story 1 + 6 — 打开文档、查看结构、保存关闭 (Priority: P1) 🎯 MVP

**Goal**: `open` → `outline` → `inspect` → `stats` → `save-as` → `close` 完整链路

**Independent Test**: `docctl open report.docx` 返回 session_id；`docctl outline <sid>` 返回 JSON 树；`docctl save-as <sid> out.docx` 生成有效文件

- [X] T012 [US1] Create `src/docctl/docx/query.py` with `outline(doc, rev) -> list[Node]` (calls walker), `inspect_node(doc, node_id_or_cell_id, rev) -> dict` (returns full node detail including runs with run_id/text/bold/italic/font_size), `stats(doc) -> dict` (paragraph_count, table_count, word_count, char_count), `search(doc, keyword, rev) -> list[dict]` (text match, returns node_id/display/text_preview)
- [X] T013 [US1] Register `open` command in `src/docctl/cli.py`: validate file exists and is .docx, call `create_session()`, copy source to working.docx, return `{"ok":true,"data":{"session_id":...,"source_path":...,"rev":0}}`
- [X] T014 [US1] Register `outline` command in `src/docctl/cli.py`: load session + doc, call `outline()`, render JSON with blocks array per contract
- [X] T015 [US1] Register `inspect` command in `src/docctl/cli.py`: load session + doc, call `inspect_node()`, render full node detail JSON per contract (supports both node_id and cell_id)
- [X] T016 [US1] Register `stats` command in `src/docctl/cli.py`: load session + doc, call `stats()`, render JSON
- [X] T017 [P] [US1] Register `search` command in `src/docctl/cli.py`: load session + doc, call `search()`, render matches JSON
- [X] T018 [P] [US6] Register `save` command in `src/docctl/cli.py`: load session, copy working.docx to source_path, render `{"ok":true,"data":{"saved_to":...}}`
- [X] T019 [P] [US6] Register `save-as` command in `src/docctl/cli.py`: load session, copy working.docx to output_path, render result
- [X] T020 [P] [US6] Register `close` command in `src/docctl/cli.py`: call `delete_session()`, remove session directory, render result

**Checkpoint**: MVP 可用 — open/outline/inspect/stats/search/save/save-as/close 全部工作

---

## Phase 4: User Story 2 — 安全段落编辑 + rev 机制 (Priority: P1)

**Goal**: insert/replace/delete/append/prepend 段落，rev 过期拒绝，写前自动快照

**Independent Test**: `insert-paragraph` 后旧 rev 被拒绝；`outline` 返回更新树；快照自动创建

- [X] T021 Create `src/docctl/snapshot/manager.py` with `create_snapshot(manifest, session_dir, label=None, type="auto") -> Snapshot` (copies working.docx to snapshots/<label>.docx, appends to manifest.snapshots), `list_snapshots(manifest) -> list[Snapshot]`, `restore_snapshot(manifest, session_dir, snapshot_id) -> int` (copies snapshot file back to working.docx, returns new rev), `auto_cleanup(manifest, session_dir)` (keeps only 20 most recent auto snapshots, deletes older files + manifest entries)
- [X] T022 Create `src/docctl/docx/paragraph_ops.py` with:
  - `insert_paragraph_after(doc, node_id, rev, text, style=None) -> Node` — lxml: find element via resolver, `parent.insert(idx+1, new_p_element)`, copy pPr if style given
  - `replace_paragraph(doc, node_id, rev, text) -> Node` — `para.clear(); para.add_run(text)`
  - `delete_paragraph(doc, node_id, rev)` — `element.getparent().remove(element)`
  - `append_text(doc, node_id, rev, text) -> Node` — `para.add_run(text)`
  - `prepend_text(doc, node_id, rev, text) -> Node` — insert new run at position 0 in element
- [X] T023 Create `src/docctl/session/write_op.py` with `execute_write_op(session_id, req_rev, operation_fn)` context manager implementing the full write flow: load_session → acquire_lock → verify rev → create_auto_snapshot → load_doc → call operation_fn(doc) → save_doc → increment rev → save_manifest → auto_cleanup → return {rev, snapshot_id}
- [X] T024 [US2] Register `insert-paragraph` command in `src/docctl/cli.py` using `execute_write_op`, options: `--after`, `--rev`, `--text`, `--style`
- [X] T025 [P] [US2] Register `replace-paragraph` command in `src/docctl/cli.py` using `execute_write_op`, options: `--target`, `--rev`, `--text`
- [X] T026 [P] [US2] Register `delete-paragraph` command in `src/docctl/cli.py` using `execute_write_op`, options: `--target`, `--rev`
- [X] T027 [P] [US2] Register `append-text` command in `src/docctl/cli.py` using `execute_write_op`, options: `--target`, `--rev`, `--text`
- [X] T028 [P] [US2] Register `prepend-text` command in `src/docctl/cli.py` using `execute_write_op`, options: `--target`, `--rev`, `--text`

**Checkpoint**: 段落编辑完整工作，rev 机制保护生效，每次写操作前自动快照

---

## Phase 5: User Story 3 — 搜索与样式格式 (Priority: P2)

**Goal**: style-set / format-paragraph / format-run 操作

**Independent Test**: `style-set` 后 `inspect` 返回新样式名；`format-run` 后 `inspect` 返回新 bold/font_size

- [X] T029 Create `src/docctl/docx/style_ops.py` with `set_style(doc, node_id, rev, style_name) -> Node` (sets `para.style = style_name`) and `set_alignment(doc, node_id, rev, alignment) -> Node` (maps left/center/right/justify to `WD_ALIGN_PARAGRAPH` enum, sets `para.paragraph_format.alignment`)
- [X] T030 [P] Create `src/docctl/docx/run_ops.py` with `format_runs(doc, node_id, rev, bold=None, italic=None, font_size=None, font_color=None) -> Node` — iterates all runs in paragraph, applies non-None attributes; font_color is hex string converted to `RGBColor`
- [X] T031 [US3] Register `style-set` command in `src/docctl/cli.py` using `execute_write_op`, options: `--target`, `--rev`, `--style`
- [X] T032 [P] [US3] Register `format-paragraph` command in `src/docctl/cli.py` using `execute_write_op`, options: `--target`, `--rev`, `--alignment`
- [X] T033 [P] [US3] Register `format-run` command in `src/docctl/cli.py` using `execute_write_op`, options: `--target`, `--rev`, `--bold`, `--italic`, `--font-size`, `--font-color`

**Checkpoint**: 样式格式操作完整工作

---

## Phase 6: User Story 5 — 快照管理命令 (Priority: P2)

**Goal**: snapshot-create / snapshot-list / snapshot-restore 命令

**Independent Test**: `snapshot-create --label x` → `snapshot-list` 返回该快照 → `snapshot-restore` 恢复文档

- [X] T034 [US5] Register `snapshot-create` command in `src/docctl/cli.py`: load session, call `create_snapshot(manifest, session_dir, label=label, type="manual")`, save manifest, render `{"ok":true,"data":{"id":...,"label":...,"type":"manual"}}`
- [X] T035 [P] [US5] Register `snapshot-list` command in `src/docctl/cli.py`: load session, call `list_snapshots(manifest)`, render snapshots array with id/label/type/created_at/rev_before
- [X] T036 [US5] Register `snapshot-restore` command in `src/docctl/cli.py`: load session, acquire lock, call `restore_snapshot()`, increment rev, save manifest, render `{"ok":true,"data":{"restored_from":...,"rev":...}}`

**Checkpoint**: 快照管理完整工作，可从任意历史状态恢复

---

## Phase 7: User Story 4 — 基础表格操作 (Priority: P2)

**Goal**: table-set-cell / table-add-row

**Independent Test**: `table-set-cell` 后 `inspect <cell_id>` 返回新文本；`table-add-row` 后 `outline` 显示新行数

- [X] T037 Create `src/docctl/docx/table_ops.py` with:
  - `set_cell_text(doc, table_node_id, rev, row, col, text) -> dict` — resolve table element, validate row/col bounds (raise `index_out_of_range`), clear cell paragraphs, set text; raises error for merged cells
  - `add_row_after(doc, table_node_id, rev, after_row) -> dict` — resolve table element, validate row index, copy last row's XML structure as new row, insert after target row index
- [X] T038 [US4] Register `table-set-cell` command in `src/docctl/cli.py` using `execute_write_op`, options: `--table`, `--rev`, `--row`, `--col`, `--text`
- [X] T039 [P] [US4] Register `table-add-row` command in `src/docctl/cli.py` using `execute_write_op`, options: `--table`, `--rev`, `--after`

**Checkpoint**: 表格基础操作完整工作

---

## Phase 8: Polish & 集成测试

**Purpose**: 测试 fixtures、集成测试、边界验证

- [X] T040 Create test fixtures using python-docx: `tests/fixtures/simple_paragraphs.docx` (10 paragraphs, Normal style), `tests/fixtures/headings_and_body.docx` (Heading1/2/3 + body paragraphs), `tests/fixtures/mixed_runs.docx` (paragraphs with multiple runs, bold/italic), `tests/fixtures/simple_table.docx` (3x4 table with text content) — create via `tests/fixtures/create_fixtures.py`
- [X] T041 [P] Create `tests/test_session.py`: test create_session generates 6-char alphanumeric id, load_session raises on missing id, delete_session removes directory, manifest JSON round-trips correctly
- [X] T042 [P] Create `tests/test_walker.py`: test walk_blocks returns correct node count, node_id is stable across two loads of same file, table nodes contain cell summaries, display addresses are correct (p:0, t:0, etc.)
- [X] T043 [P] Create `tests/test_paragraph_ops.py`: test insert_paragraph_after inserts at correct position, replace_paragraph preserves style, delete_paragraph removes element, rev_mismatch raises error, node_not_found raises error
- [X] T044 [P] Create `tests/test_snapshot.py`: test auto_cleanup keeps max 20 auto snapshots, manual snapshots not cleaned, restore_snapshot restores file content, snapshot_not_found raises error
- [X] T045 [P] Create `tests/test_table_ops.py`: test set_cell_text updates content, add_row_after inserts at correct position, index_out_of_range raises on invalid row/col
- [X] T046 Create `tests/test_cli.py` end-to-end integration tests covering SC-001 to SC-007: open→outline→inspect chain (SC-001), rev_mismatch rejection (SC-002), auto snapshot on write (SC-003), save-as produces valid docx (SC-007), outline on 100+ paragraph doc completes in <2s (SC-006)

**Checkpoint**: 所有测试通过，SC-001 ~ SC-007 验证完成

---

## Dependencies & Execution Order

### Phase Dependencies

- **Phase 1 (Setup)**: 无依赖，立即开始
- **Phase 2 (Foundational)**: 依赖 Phase 1 完成，阻塞所有 User Story
- **Phase 3–7 (User Stories)**: 依赖 Phase 2 完成，可并行推进
- **Phase 8 (Polish)**: 依赖所有 User Story 阶段完成

### User Story Dependencies

- **US1+US6 (Phase 3)**: Phase 2 完成后即可开始，无其他依赖 — **MVP 最小集**
- **US2 (Phase 4)**: 依赖 Phase 3（需要 session/doc 加载链路）
- **US3 (Phase 5)**: 依赖 Phase 4（复用 `execute_write_op`）
- **US5 (Phase 6)**: 依赖 Phase 4（复用 `execute_write_op` 和 snapshot manager）
- **US4 (Phase 7)**: 依赖 Phase 4（复用 `execute_write_op`）

### Parallel Opportunities

- T003, T004 可与 T002 并行
- T006, T009 可与 T005 并行（不同文件）
- Phase 3 中 T017–T020 可与 T013–T016 并行
- Phase 4 中 T025–T028 可与 T024 并行
- Phase 5 中 T030, T032, T033 可与 T029, T031 并行
- Phase 8 中 T041–T045 全部可并行

---

## Parallel Example: Phase 2

```
并行启动:
  Task T005: src/docctl/models/session.py
  Task T006: src/docctl/models/node.py      [P]
  Task T009: src/docctl/docx/loader.py      [P]

T005 完成后启动:
  Task T007: src/docctl/session/locking.py
  Task T008: src/docctl/session/store.py

T009 完成后启动:
  Task T010: src/docctl/docx/walker.py

T010 完成后启动:
  Task T011: src/docctl/docx/resolver.py
```

---

## Implementation Strategy

### MVP First (Phase 1–3 Only)

1. Phase 1: Setup → `docctl --help` 可运行
2. Phase 2: Foundational → 底层模块就绪
3. Phase 3: US1+US6 → open/outline/inspect/stats/search/save/close 完整链路
4. **STOP & VALIDATE**: 8 个核心命令通过测试，可交付 Agent 使用

### Incremental Delivery

1. Phase 1+2+3 → MVP 交付
2. Phase 4 → 段落编辑上线
3. Phase 5+6 → 样式格式 + 快照管理
4. Phase 7 → 表格操作
5. Phase 8 → 全量测试验收

---

## Summary

| 阶段 | User Story | 任务数 | 关键产物 |
|------|-----------|--------|---------|
| Phase 1 | Setup | 4 | pyproject.toml, cli.py, errors.py, renderers.py |
| Phase 2 | Foundational | 7 | models, session store, walker, resolver |
| Phase 3 | US1+US6 (P1) | 8 | open/outline/inspect/stats/search/save/close |
| Phase 4 | US2 (P1) | 8 | paragraph_ops, write_op, 5 edit commands |
| Phase 5 | US3 (P2) | 5 | style_ops, run_ops, 3 format commands |
| Phase 6 | US5 (P2) | 3 | snapshot 3 commands |
| Phase 7 | US4 (P2) | 3 | table_ops, 2 table commands |
| Phase 8 | Polish | 7 | fixtures, 6 test files |
| **Total** | | **45** | |

# docctl

Structured editing CLI for `.docx` files. Wraps Word document read/write operations into a JSON-in, JSON-out command-line interface, designed for AI agents and automation scripts.

Built on python-docx, with session management, optimistic locking (`rev`), auto snapshots, and content-addressed nodes (`node_id`).

[中文文档](README_zh.md)

## Install

```bash
pip install -e .
```

## Usage

```bash
# Open a document, create a session
docctl open report.docx

# View document structure
docctl outline <session_id>

# Search content
docctl search <session_id> "keyword"

# Edit (requires --rev to prevent conflicts)
docctl replace-paragraph <session_id> --target <node_id> --rev 0 --text "New content"

# Save back to source file
docctl save <session_id>

# Close session
docctl close <session_id>
```

All commands output JSON:

```json
{"ok": true, "data": {"session_id": "a1b2c3", "rev": 0}}
{"ok": false, "error": "rev_mismatch", "message": "Expected rev 2, got 1."}
```

## Commands

| Category | Commands |
|----------|----------|
| Session | `open`, `close`, `save [--force]`, `save-as` |
| Query | `outline`, `inspect`, `search`, `stats` |
| Paragraph | `insert-paragraph`, `replace-paragraph`, `delete-paragraph`, `append-text`, `prepend-text` |
| Style | `style-set`, `format-paragraph`, `format-run` |
| Table | `table-set-cell`, `table-add-row` |
| Snapshot | `snapshot create`, `snapshot list`, `snapshot restore` |

All write commands require `--rev <current_rev>`.

## Design

- Sessions work on a copy of the source file; the original is untouched until `save`
- Auto snapshot before each write, rollback anytime with `snapshot restore`
- node_id = `blk_` + SHA256(xml_content + block_index)[:12], stable within a revision
- Writes require the current rev; mismatch is rejected to prevent stale-state edits
- Sessions stored in `~/.docctl/sessions/`, override with `DOCCTL_SESSIONS_ROOT`

## Agent Workflow

```
1. open        → get session_id and rev
2. outline     → get document structure and node_ids
3. search      → find target content
4. edit        → write with --rev (get new rev back)
5. repeat 2-4
6. save        → persist to source file
7. close       → clean up
```

## Playground

Demo scripts in `playground/` generate step-by-step `.docx` files and HTML visualizations:

```bash
python playground/demo.py           # Basic workflow
python playground/demo_complex.py   # Complex scenarios
```

## Tech Stack

Python 3.11+ · typer · python-docx · lxml · filelock

## License

[MIT](LICENSE)

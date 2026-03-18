#!/usr/bin/env python3
"""docctl playground — complex scenario: coordinated multi-edit across paragraphs + tables.

Scenario: CEO requests quarterly report changes:
1. Enterprise revenue 3200 -> 4100 (text + table)
2. Growth rate 28% -> 64%
3. Add new product line "AI Assistant" to table
4. Update summary with new total revenue
5. Promote all Heading2 -> Heading1
6. Insert new "Risk" section before "Next Steps"
7. Use snapshots as checkpoints, rollback if needed

Usage:
    source .venv/bin/activate
    python playground/demo_complex.py
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

PLAYGROUND = Path(__file__).parent
OUTPUT = PLAYGROUND / "output_complex"
SEED = PLAYGROUND / "complex_report.docx"
ENV = {**os.environ, "DOCCTL_SESSIONS_ROOT": str(PLAYGROUND / ".sessions_complex")}

G = "\033[32m"; Y = "\033[33m"; C = "\033[36m"; B = "\033[1m"; R = "\033[0m"; DIM = "\033[2m"
RED = "\033[31m"

# ── Logging ───────────────────────────────────────────────────────────────────

log_entries: list[dict] = []
step_counter = [0]


def run(args: list[str], label: str, save_as: str | None = None) -> dict:
    cmd_str = "docctl " + " ".join(args)
    step_counter[0] += 1
    step = step_counter[0]
    print(f"\n{C}{'─'*60}{R}")
    print(f"{B}[{step:02d}] {label}{R}")
    print(f"{DIM}  $ {cmd_str}{R}")

    result = subprocess.run(
        [sys.executable, "-m", "docctl.cli"] + args,
        capture_output=True, text=True, env=ENV,
    )
    output = result.stdout.strip() or result.stderr.strip()
    try:
        data = json.loads(output)
    except json.JSONDecodeError:
        print(f"  {RED}parse error: {output[:200]}{R}")
        log_entries.append({"step": step, "label": label, "cmd": cmd_str, "ok": False, "error": output[:200]})
        return {}

    ok = data.get("ok", False)
    status = f"{G}ok{R}" if ok else f"{RED}error: {data.get('error')}{R}"
    print(f"  {status}")

    entry = {"step": step, "label": label, "cmd": cmd_str, "ok": ok}
    if ok and "data" in data:
        for k, v in data["data"].items():
            if isinstance(v, list):
                print(f"  {Y}{k}{R}: [{len(v)} items]")
            else:
                print(f"  {Y}{k}{R}: {str(v)[:80]}")
    if "rev" in data:
        print(f"  {Y}rev{R}: {data['rev']}")
        entry["rev"] = data["rev"]
    if "snapshot_id" in data:
        entry["snapshot_id"] = data["snapshot_id"]
    if not ok:
        msg = data.get("message", "")[:80]
        print(f"  {Y}message{R}: {msg}")
        entry["error"] = data.get("error", "")
        entry["message"] = msg

    if save_as:
        save_step(save_as)
        entry["saved"] = save_as

    log_entries.append(entry)
    return data


sid = ""
rev = 0


def save_step(name: str):
    sessions_root = PLAYGROUND / ".sessions_complex"
    manifest_path = sessions_root / sid / "manifest.json"
    manifest = json.loads(manifest_path.read_text())
    working = manifest["working_path"]
    dst = OUTPUT / f"{name}.docx"
    shutil.copy2(working, str(dst))
    print(f"  {DIM}saved -> {dst.name}{R}")


def get_outline() -> list[dict]:
    data = run(["outline", sid], "refresh outline")
    return data["data"]["blocks"]


def find_block(blocks, text_contains=None, btype=None):
    for b in blocks:
        if btype and b["type"] != btype:
            continue
        if text_contains and text_contains not in (b.get("text") or ""):
            continue
        return b
    return None


def get_table_id(blocks=None):
    if blocks is None:
        blocks = get_outline()
    return next(b for b in blocks if b["type"] == "table")["node_id"]


# ── Seed document ─────────────────────────────────────────────────────────────

def create_seed():
    from docx import Document
    doc = Document()
    doc.add_heading("2026 Q1 季度报告", level=1)
    doc.add_heading("摘要", level=2)
    doc.add_paragraph(
        "本季度总收入 5960 万元，同比增长 23%。"
        "企业版贡献收入 3200 万，占比最大。"
        "个人版和 API 服务保持稳定增长。"
    )
    doc.add_heading("业务数据", level=2)
    doc.add_paragraph("以下表格展示了各产品线的核心指标：")
    table = doc.add_table(rows=4, cols=4)
    table.style = "Table Grid"
    for i, h in enumerate(["产品线", "收入(万)", "用户数(万)", "增长率"]):
        table.cell(0, i).text = h
    for ri, row_data in enumerate([
        ["企业版", "3200", "45", "28%"],
        ["个人版", "1800", "320", "15%"],
        ["API服务", "960", "12", "42%"],
    ]):
        for ci, v in enumerate(row_data):
            table.cell(ri + 1, ci).text = v
    doc.add_heading("客户反馈", level=2)
    doc.add_paragraph("企业版客户满意度 92%，较上季度提升 3 个百分点。")
    doc.add_paragraph("个人版 NPS 从 45 提升至 52。")
    doc.add_paragraph("API 服务 SLA 达标率 99.95%。")
    doc.add_heading("下一步计划", level=2)
    doc.add_paragraph("Q2 重点推进企业版 v2.0 发布，预计 6 月上线。")
    doc.add_paragraph("API 服务将新增批量处理接口，目标提升吞吐量 3 倍。")
    doc.add_paragraph("启动海外市场调研，目标 Q3 进入东南亚。")
    doc.save(str(SEED))


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    global sid, rev

    print(f"\n{B}{'='*60}{R}")
    print(f"{B}  docctl complex scenario — CEO 季度报告修改{R}")
    print(f"{B}{'='*60}{R}")

    # cleanup
    if OUTPUT.exists():
        shutil.rmtree(OUTPUT)
    OUTPUT.mkdir(parents=True)
    (OUTPUT / "screenshots").mkdir()
    sessions = PLAYGROUND / ".sessions_complex"
    if sessions.exists():
        shutil.rmtree(sessions)

    # seed
    print(f"\n{B}Creating seed document...{R}")
    create_seed()
    shutil.copy2(str(SEED), str(OUTPUT / "00_original.docx"))

    # ── Phase 1: Open + Explore ───────────────────────────────────────────────

    data = run(["open", str(SEED)], "open document", save_as=None)
    sid = data["data"]["session_id"]
    rev = data["data"]["rev"]

    blocks = get_outline()

    # show structure
    print(f"\n  {B}Document structure:{R}")
    for b in blocks:
        if b["type"] == "paragraph":
            print(f"    {b['display']} [{b.get('style','')}] {(b.get('text','') or '')[:50]}")
        else:
            print(f"    {b['display']} [table] {b['rows']}x{b['cols']}")

    run(["search", sid, "3200"], "search '3200' — find all locations")
    run(["search", sid, "28%"], "search '28%' — find growth rate")

    # ── Phase 2: Create checkpoint before edits ───────────────────────────────

    run(["snapshot", "create", sid, "--label", "before-ceo-changes"], "manual snapshot: checkpoint before changes")

    # ── Phase 3: Table edits — revenue + growth rate ──────────────────────────

    tbl_id = get_table_id(blocks)
    data = run(
        ["table-set-cell", sid, "--table", tbl_id, "--rev", str(rev),
         "--row", "1", "--col", "1", "--text", "4100"],
        "table: enterprise revenue 3200 -> 4100",
        save_as="01_table_revenue",
    )
    rev = data["rev"]

    tbl_id = get_table_id()
    data = run(
        ["table-set-cell", sid, "--table", tbl_id, "--rev", str(rev),
         "--row", "1", "--col", "3", "--text", "64%"],
        "table: enterprise growth 28% -> 64%",
        save_as="02_table_growth",
    )
    rev = data["rev"]

    # ── Phase 4: Add new product line row ─────────────────────────────────────

    tbl_id = get_table_id()
    data = run(
        ["table-add-row", sid, "--table", tbl_id, "--rev", str(rev), "--after", "3"],
        "table: add row after last data row",
    )
    rev = data["rev"]

    new_row_data = [("AI助手", 0), ("520", 1), ("8", 2), ("NEW", 3)]
    for val, col in new_row_data:
        tbl_id = get_table_id()
        data = run(
            ["table-set-cell", sid, "--table", tbl_id, "--rev", str(rev),
             "--row", "4", "--col", str(col), "--text", val],
            f"table: fill new row col {col} = '{val}'",
        )
        rev = data["rev"]
    save_step("03_table_new_row")

    # ── Phase 5: Update summary paragraph (coordinated with table changes) ───

    blocks = get_outline()
    summary = find_block(blocks, text_contains="本季度总收入")
    data = run(
        ["replace-paragraph", sid, "--target", summary["node_id"], "--rev", str(rev),
         "--text", "本季度总收入 7380 万元，同比增长 35%。企业版贡献收入 4100 万，增长 64%，占比过半。新上线 AI 助手产品线，首季收入 520 万。"],
        "replace summary — sync with new revenue numbers",
        save_as="04_summary_updated",
    )
    rev = data["rev"]

    # ── Phase 6: Promote Heading2 -> Heading1 ─────────────────────────────────

    blocks = get_outline()
    h2_nodes = [b for b in blocks if b.get("style") in ("Heading2", "Heading 2")]
    for h2 in h2_nodes:
        data = run(
            ["style-set", sid, "--target", h2["node_id"], "--rev", str(rev), "--style", "Heading 1"],
            f"promote '{(h2.get('text',''))[:20]}' Heading2 -> Heading1",
        )
        rev = data["rev"]
        blocks = get_outline()  # refresh after each style change
    save_step("05_headings_promoted")

    # ── Phase 7: Insert "Risk" section before "Next Steps" ───────────────────

    blocks = get_outline()
    # find the paragraph BEFORE "下一步计划"
    next_steps = find_block(blocks, text_contains="下一步计划")
    # insert before it — we need the node before it
    idx = blocks.index(next_steps)
    before_node = blocks[idx - 1] if idx > 0 else blocks[0]

    data = run(
        ["insert-paragraph", sid, "--after", before_node["node_id"], "--rev", str(rev),
         "--text", "风险提示", "--style", "Heading 1"],
        "insert 'Risk' heading before 'Next Steps'",
    )
    rev = data["rev"]

    blocks = get_outline()
    risk_heading = find_block(blocks, text_contains="风险提示")
    data = run(
        ["insert-paragraph", sid, "--after", risk_heading["node_id"], "--rev", str(rev),
         "--text", "AI 助手产品线尚处早期阶段，用户留存数据不足一个完整周期，收入预测存在较大不确定性。"],
        "insert risk paragraph 1",
    )
    rev = data["rev"]

    blocks = get_outline()
    risk_p1 = find_block(blocks, text_contains="AI 助手产品线尚处")
    data = run(
        ["insert-paragraph", sid, "--after", risk_p1["node_id"], "--rev", str(rev),
         "--text", "企业版 v2.0 交付时间紧张，若延期可能影响 Q3 续约率。"],
        "insert risk paragraph 2",
        save_as="06_risk_section",
    )
    rev = data["rev"]

    # ── Phase 8: Intentional mistake — wrong edit, then rollback ──────────────

    run(["snapshot", "create", sid, "--label", "before-mistake"], "checkpoint before risky edit")

    blocks = get_outline()
    api_para = find_block(blocks, text_contains="API 服务将新增")
    data = run(
        ["replace-paragraph", sid, "--target", api_para["node_id"], "--rev", str(rev),
         "--text", "API 服务已停止维护。"],
        "MISTAKE: accidentally replace API plan with wrong text",
        save_as="07_mistake",
    )
    rev = data["rev"]

    # Realize mistake, find the checkpoint and restore
    data = run(["snapshot", "list", sid], "list snapshots — find checkpoint to restore")
    snapshots = data["data"]["snapshots"]
    checkpoint = next(s for s in snapshots if s["label"] == "before-mistake")

    data = run(
        ["snapshot", "restore", sid, checkpoint["id"]],
        f"ROLLBACK to '{checkpoint['label']}' — undo mistake",
        save_as="08_after_rollback",
    )
    rev = data["data"]["rev"]

    # ── Phase 9: Correct edit after rollback ──────────────────────────────────

    blocks = get_outline()
    api_para = find_block(blocks, text_contains="API 服务将新增")
    data = run(
        ["replace-paragraph", sid, "--target", api_para["node_id"], "--rev", str(rev),
         "--text", "API 服务将新增批量处理接口和 WebSocket 推送，目标提升吞吐量 3 倍，延迟降低 50%。"],
        "correct edit: enhance API plan paragraph",
    )
    rev = data["rev"]

    # ── Phase 10: Format title ────────────────────────────────────────────────

    blocks = get_outline()
    title = blocks[0]
    data = run(
        ["format-run", sid, "--target", title["node_id"], "--rev", str(rev),
         "--bold", "--font-color", "1A237E"],
        "format title: bold + dark blue",
        save_as="09_final",
    )
    rev = data["rev"]

    # ── Phase 11: Verify ──────────────────────────────────────────────────────

    run(["stats", sid], "final stats")
    run(["search", sid, "4100"], "verify: search '4100' — should appear in summary + table")
    run(["search", sid, "AI助手"], "verify: search 'AI助手' — should appear in table + risk")
    run(["search", sid, "已停止"], "verify: search '已停止' — should NOT appear (was rolled back)")

    # ── Phase 12: Save + Close ────────────────────────────────────────────────

    run(["save", sid], "save to source file")
    run(["snapshot", "list", sid], "final snapshot list")
    run(["close", sid], "close session")

    # ── Generate screenshots ──────────────────────────────────────────────────

    print(f"\n{B}Generating screenshots...{R}")
    for f in sorted(OUTPUT.glob("*.docx")):
        subprocess.run(
            ["qlmanage", "-t", "-s", "1600", "-o", str(OUTPUT / "screenshots"), str(f)],
            capture_output=True,
        )
        print(f"  {DIM}screenshot: {f.name}{R}")

    # ── Generate HTML ─────────────────────────────────────────────────────────

    generate_html()

    print(f"\n{C}{'─'*60}{R}")
    print(f"{B}Done! Open: playground/output_complex/playground.html{R}")
    print(f"{C}{'─'*60}{R}\n")


def generate_html():
    import html as h

    step_files = [
        ("00_original.docx", "Original", "原始文档", ""),
        ("01_table_revenue.docx", "Table Edit", "企业版收入 3200 -> 4100", "table-set-cell --row 1 --col 1 --text 4100"),
        ("02_table_growth.docx", "Table Edit", "增长率 28% -> 64%", "table-set-cell --row 1 --col 3 --text 64%"),
        ("03_table_new_row.docx", "Table Edit", "新增 AI 助手产品线", "table-add-row + table-set-cell x4"),
        ("04_summary_updated.docx", "Paragraph", "摘要同步更新（总收入 7380 万）", "replace-paragraph"),
        ("05_headings_promoted.docx", "Style", "所有 Heading2 提升为 Heading1", "style-set --style 'Heading 1' x4"),
        ("06_risk_section.docx", "Insert", "插入风险提示章节", "insert-paragraph x3"),
        ("07_mistake.docx", "Mistake!", "误操作：API 服务已停止维护", "replace-paragraph (wrong)"),
        ("08_after_rollback.docx", "Rollback", "快照恢复：撤销误操作", "snapshot restore"),
        ("09_final.docx", "Final", "最终版本：标题格式化 + 正确编辑", "format-run + save"),
    ]

    tag_colors = {
        "Original": "#4caf50", "Table Edit": "#ff9800", "Paragraph": "#2196f3",
        "Style": "#9c27b0", "Insert": "#00bcd4", "Mistake!": "#f44336",
        "Rollback": "#e91e63", "Final": "#4caf50",
    }

    parts = ["""<!DOCTYPE html>
<html><head><meta charset="utf-8">
<title>docctl Complex Scenario</title>
<style>
  body { font-family: -apple-system, "PingFang SC", sans-serif; max-width: 1400px; margin: 0 auto; padding: 20px; background: #f5f5f5; }
  h1 { text-align: center; color: #1a237e; margin-bottom: 4px; }
  .subtitle { text-align: center; color: #888; margin-bottom: 10px; font-size: 15px; }
  .scenario { background: #fff3e0; padding: 16px 20px; border-radius: 8px; margin-bottom: 24px; font-size: 14px; line-height: 1.8; border-left: 4px solid #ff9800; }
  .step { background: #fff; border-radius: 12px; padding: 24px; margin: 24px 0; box-shadow: 0 2px 12px rgba(0,0,0,0.07); }
  .step-header { display: flex; align-items: center; gap: 12px; margin-bottom: 14px; }
  .step-num { background: #1a237e; color: #fff; border-radius: 50%; width: 36px; height: 36px; display: flex; align-items: center; justify-content: center; font-weight: bold; font-size: 15px; flex-shrink: 0; }
  .step-title { font-size: 18px; font-weight: 600; color: #333; }
  .step-tag { font-size: 12px; padding: 3px 10px; border-radius: 4px; color: #fff; }
  .cmd { background: #263238; color: #80cbc4; padding: 10px 16px; border-radius: 6px; font-size: 13px; margin-bottom: 14px; font-family: "SF Mono", Menlo, monospace; }
  .cmd::before { content: "$ docctl "; color: #78909c; }
  .screenshot img { max-width: 100%; border: 1px solid #e0e0e0; border-radius: 8px; box-shadow: 0 1px 6px rgba(0,0,0,0.06); }
  .arrow { text-align: center; font-size: 32px; color: #bbb; margin: 8px 0; }
  .mistake { border: 2px solid #f44336; }
  .rollback { border: 2px solid #e91e63; }
  .stats { background: #e8f5e9; padding: 12px 16px; border-radius: 6px; font-size: 13px; margin: 20px 0; }
</style>
</head><body>
<h1>docctl Complex Scenario</h1>
<p class="subtitle">CEO 季度报告修改 &mdash; 跨段落+表格协调编辑 + 快照回滚</p>
<div class="scenario">
  <strong>Task:</strong> CEO 要求修改季度报告<br>
  1. 企业版收入 3200 -> 4100（文本+表格同步）<br>
  2. 增长率 28% -> 64%<br>
  3. 新增 AI 助手产品线<br>
  4. 摘要反映新总收入<br>
  5. Heading2 全部提升为 Heading1<br>
  6. 插入风险提示章节<br>
  7. 模拟误操作 + 快照回滚
</div>
"""]

    for i, (fname, tag, title, cmd) in enumerate(step_files):
        img = f"screenshots/{fname}.png"
        color = tag_colors.get(tag, "#666")
        extra_cls = ""
        if tag == "Mistake!":
            extra_cls = " mistake"
        elif tag == "Rollback":
            extra_cls = " rollback"
        arrow = '<div class="arrow">&#11015;</div>' if i > 0 else ""
        cmd_html = f'<div class="cmd">{h.escape(cmd)}</div>' if cmd else ""
        parts.append(f"""
{arrow}
<div class="step{extra_cls}">
  <div class="step-header">
    <div class="step-num">{i}</div>
    <div class="step-title">{h.escape(title)}</div>
    <span class="step-tag" style="background:{color}">{h.escape(tag)}</span>
  </div>
  {cmd_html}
  <div class="screenshot"><img src="{img}" alt="{h.escape(title)}"></div>
</div>
""")

    # Add operation log
    parts.append('<div class="stats"><strong>Operation Log:</strong><br>')
    for entry in log_entries:
        icon = "&#9989;" if entry.get("ok") else "&#10060;"
        rev_str = f" rev={entry['rev']}" if "rev" in entry else ""
        snap_str = f" snap={entry['snapshot_id']}" if "snapshot_id" in entry else ""
        parts.append(f"[{entry['step']:02d}] {icon} {h.escape(entry['label'])}{rev_str}{snap_str}<br>")
    parts.append("</div>")

    parts.append("</body></html>")

    out = OUTPUT / "playground.html"
    out.write_text("\n".join(parts), encoding="utf-8")
    print(f"  {G}Generated: {out}{R}")


if __name__ == "__main__":
    main()

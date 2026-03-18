#!/usr/bin/env python3
"""docctl playground — 可视化演示完整 agent 工作流。

运行方式:
    source .venv/bin/activate
    python playground/demo.py

输出:
    playground/output/
      step_0_original.docx          # 原始文档
      step_1_after_replace.docx     # 替换段落后
      step_2_after_insert.docx      # 插入段落后
      step_3_after_format.docx      # 格式化后
      step_4_after_table_edit.docx  # 表格编辑后
      step_5_after_add_row.docx     # 添加行后
      step_6_restored.docx          # 快照恢复后
      step_7_final.docx             # 最终保存
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

# ── Config ────────────────────────────────────────────────────────────────────

PLAYGROUND = Path(__file__).parent
OUTPUT = PLAYGROUND / "output"
SEED = PLAYGROUND / "seed.docx"
ENV = {**os.environ, "DOCCTL_SESSIONS_ROOT": str(PLAYGROUND / ".sessions")}

# Colors
G = "\033[32m"  # green
Y = "\033[33m"  # yellow
C = "\033[36m"  # cyan
B = "\033[1m"   # bold
R = "\033[0m"   # reset
DIM = "\033[2m"


def run(args: list[str], label: str) -> dict:
    """Run a docctl command, print flow, return parsed JSON."""
    cmd_str = "docctl " + " ".join(args)
    print(f"\n{C}{'─' * 60}{R}")
    print(f"{B}▶ {label}{R}")
    print(f"{DIM}  $ {cmd_str}{R}")

    result = subprocess.run(
        [sys.executable, "-m", "docctl.cli"] + args,
        capture_output=True, text=True, env=ENV,
    )
    output = result.stdout.strip() or result.stderr.strip()

    try:
        data = json.loads(output)
    except json.JSONDecodeError:
        print(f"  {output}")
        return {}

    ok = data.get("ok", False)
    status = f"{G}✓ ok{R}" if ok else f"\033[31m✗ error: {data.get('error')}{R}"
    print(f"  {status}")

    # Print key fields
    if ok and "data" in data:
        for k, v in data["data"].items():
            if k in ("blocks", "snapshots", "runs", "cells", "paragraphs"):
                print(f"  {Y}{k}{R}: [{len(v)} items]")
            else:
                val = str(v)[:80]
                print(f"  {Y}{k}{R}: {val}")
    if "rev" in data:
        print(f"  {Y}rev{R}: {data['rev']}")
    if "snapshot_id" in data:
        print(f"  {Y}snapshot{R}: {data['snapshot_id']}")
    if not ok:
        print(f"  {Y}message{R}: {data.get('message', '')[:80]}")

    return data


def save_step(sid: str, step: int, name: str):
    """Copy current working docx to output dir for comparison."""
    sessions_root = PLAYGROUND / ".sessions"
    manifest_path = sessions_root / sid / "manifest.json"
    manifest = json.loads(manifest_path.read_text())
    working = manifest["working_path"]
    dst = OUTPUT / f"step_{step}_{name}.docx"
    shutil.copy2(working, str(dst))
    print(f"  {DIM}📄 saved → {dst.name}{R}")


def create_seed():
    """Create a realistic seed document."""
    from docx import Document
    from docx.shared import Pt, Inches
    from docx.enum.text import WD_ALIGN_PARAGRAPH

    doc = Document()

    # Title
    title = doc.add_heading("2026 Q1 季度报告", level=1)

    # Summary
    doc.add_heading("摘要", level=2)
    doc.add_paragraph(
        "本报告总结了 2026 年第一季度的业务表现。"
        "整体收入同比增长 23%，用户活跃度持续提升。"
    )

    # Details
    doc.add_heading("业务数据", level=2)
    doc.add_paragraph("以下表格展示了各产品线的核心指标：")

    # Table
    table = doc.add_table(rows=4, cols=4)
    table.style = "Table Grid"
    headers = ["产品线", "收入(万)", "用户数(万)", "增长率"]
    for i, h in enumerate(headers):
        table.cell(0, i).text = h
    data = [
        ["企业版", "3200", "45", "28%"],
        ["个人版", "1800", "320", "15%"],
        ["API服务", "960", "12", "42%"],
    ]
    for ri, row in enumerate(data):
        for ci, val in enumerate(row):
            table.cell(ri + 1, ci).text = val

    # Conclusion
    doc.add_heading("下一步计划", level=2)
    doc.add_paragraph("Q2 重点推进企业版 v2.0 发布，预计 6 月上线。")
    doc.add_paragraph("API 服务将新增批量处理接口，目标提升吞吐量 3 倍。")

    doc.save(str(SEED))
    print(f"{G}✓ 种子文档已创建: {SEED.name}{R}")


# ── Main flow ─────────────────────────────────────────────────────────────────

def main():
    print(f"\n{B}{'═' * 60}{R}")
    print(f"{B}  docctl playground — Agent 工作流演示{R}")
    print(f"{B}{'═' * 60}{R}")

    # Clean up
    if OUTPUT.exists():
        shutil.rmtree(OUTPUT)
    OUTPUT.mkdir(parents=True)
    sessions_dir = PLAYGROUND / ".sessions"
    if sessions_dir.exists():
        shutil.rmtree(sessions_dir)

    # Step 0: Create seed
    print(f"\n{C}{'─' * 60}{R}")
    print(f"{B}▶ Step 0: 创建种子文档{R}")
    create_seed()
    shutil.copy2(str(SEED), str(OUTPUT / "step_0_original.docx"))
    print(f"  {DIM}📄 saved → step_0_original.docx{R}")

    # Step 1: Open session
    data = run(["open", str(SEED)], "Step 1: 打开文档，创建会话")
    sid = data["data"]["session_id"]
    rev = data["data"]["rev"]

    # Step 2: Outline — agent reads document structure
    data = run(["outline", sid], "Step 2: 获取文档结构 (outline)")
    blocks = data["data"]["blocks"]

    # Show structure summary
    print(f"\n  {B}文档结构:{R}")
    for b in blocks:
        if b["type"] == "paragraph":
            style = b.get("style", "")
            text = (b.get("text", "") or "")[:40]
            print(f"    {b['display']} [{style}] {text}...")
        else:
            print(f"    {b['display']} [table] {b['rows']}×{b['cols']}")

    # Step 3: Search
    run(["search", sid, "收入"], "Step 3: 搜索关键词 '收入'")

    # Step 4: Inspect a paragraph
    heading_node = next(b for b in blocks if "摘要" in (b.get("text") or ""))
    run(["inspect", sid, heading_node["node_id"]], "Step 4: 检查 '摘要' 段落详情")

    # Step 5: Replace paragraph — agent edits content
    summary_node = next(b for b in blocks if "本报告总结" in (b.get("text") or ""))
    data = run(
        ["replace-paragraph", sid,
         "--target", summary_node["node_id"],
         "--rev", str(rev),
         "--text", "本报告总结了 2026 年第一季度的业务表现。整体收入同比增长 23%，用户活跃度创历史新高，月活突破 400 万。"],
        "Step 5: 替换摘要段落（补充月活数据）",
    )
    rev = data["rev"]
    save_step(sid, 1, "after_replace")

    # Step 6: Insert paragraph
    last_para = next(b for b in blocks if "API 服务" in (b.get("text") or ""))
    data = run(
        ["insert-paragraph", sid,
         "--after", last_para["node_id"],
         "--rev", str(rev),
         "--text", "同时启动数据分析平台 MVP，预计 Q3 内测。",
         "--style", "Normal"],
        "Step 6: 在最后一段后插入新计划",
    )
    rev = data["rev"]
    save_step(sid, 2, "after_insert")

    # Step 7: Format — bold the title
    title_node = blocks[0]
    data = run(
        ["format-run", sid,
         "--target", title_node["node_id"],
         "--rev", str(rev),
         "--bold",
         "--font-color", "1F4E79"],
        "Step 7: 标题加粗 + 深蓝色",
    )
    rev = data["rev"]
    save_step(sid, 3, "after_format")

    # Step 8: Table edit — need to refresh outline after each table write (node_id changes)
    def get_table_id():
        d = run(["outline", sid], "  ↻ 刷新 outline（获取最新 node_id）")
        bs = d["data"]["blocks"]
        return next(b for b in bs if b["type"] == "table")["node_id"]

    tbl_id = get_table_id()
    data = run(
        ["table-set-cell", sid,
         "--table", tbl_id,
         "--rev", str(rev),
         "--row", "1", "--col", "1",
         "--text", "3500"],
        "Step 8: 修改表格 — 企业版收入 3200→3500",
    )
    rev = data["rev"]
    save_step(sid, 4, "after_table_edit")

    # Step 9: Add table row
    tbl_id = get_table_id()
    data = run(
        ["table-add-row", sid,
         "--table", tbl_id,
         "--rev", str(rev),
         "--after", "3"],
        "Step 9: 表格末尾添加新行",
    )
    rev = data["rev"]

    # Fill the new row
    tbl_id = get_table_id()
    data = run(
        ["table-set-cell", sid,
         "--table", tbl_id,
         "--rev", str(rev),
         "--row", "4", "--col", "0",
         "--text", "数据平台"],
        "Step 9b: 填写新行 — 产品线",
    )
    rev = data["rev"]
    for ci, val in enumerate(["0", "0", "新增"]):
        tbl_id = get_table_id()
        data = run(
            ["table-set-cell", sid,
             "--table", tbl_id,
             "--rev", str(rev),
             "--row", "4", "--col", str(ci + 1),
             "--text", val],
            f"Step 9{chr(99+ci)}: 填写新行 — col {ci+1}",
        )
        rev = data["rev"]
    save_step(sid, 5, "after_add_row")

    # Step 10: Snapshot list
    run(["snapshot", "list", sid], "Step 10: 查看所有快照")

    # Step 11: Snapshot restore — undo to step 5 state
    data = run(
        ["snapshot", "restore", sid, "snap_001"],
        "Step 11: 恢复到最初快照（演示回滚）",
    )
    rev = data["data"]["rev"]
    save_step(sid, 6, "restored")

    # Step 12: Re-do and save
    # Re-read outline after restore
    data = run(["outline", sid], "Step 12: 恢复后重新读取结构")
    blocks = data["data"]["blocks"]
    summary_node = next(b for b in blocks if "本报告总结" in (b.get("text") or ""))
    data = run(
        ["replace-paragraph", sid,
         "--target", summary_node["node_id"],
         "--rev", str(rev),
         "--text", "本报告总结了 2026 年第一季度的业务表现。收入同比增长 23%，月活突破 400 万，各项指标均超预期。"],
        "Step 13: 重新编辑摘要（最终版本）",
    )
    rev = data["rev"]

    # Step 14: Save
    data = run(["save", sid], "Step 14: 保存回源文件")
    save_step(sid, 7, "final")

    # Step 15: Close
    run(["close", sid], "Step 15: 关闭会话")

    # Summary
    print(f"\n{C}{'─' * 60}{R}")
    print(f"{B}演示完成！输出文件:{R}\n")
    for f in sorted(OUTPUT.glob("step_*.docx")):
        print(f"  📄 {f.name}")
    print(f"\n  用 Word/WPS 打开 output/ 下的文件对比每一步的变化。")
    print(f"{C}{'─' * 60}{R}\n")


if __name__ == "__main__":
    main()

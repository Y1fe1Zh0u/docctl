"""Generate HTML visualization using real docx screenshots."""
from pathlib import Path
import html as h

OUTPUT = Path("/Users/zhou/Code/word-cli/playground/output")

steps = [
    ("step_0_original.docx.png", "Step 0: 原始文档", "tag-save", "原始", ""),
    ("step_1_after_replace.docx.png", "Step 1: 替换摘要段落", "tag-write", "段落编辑",
     'replace-paragraph --target blk_xxx --rev 0 --text "...月活突破 400 万。"'),
    ("step_2_after_insert.docx.png", "Step 2: 插入新段落", "tag-write", "段落编辑",
     'insert-paragraph --after blk_xxx --rev 1 --text "同时启动数据分析平台 MVP..."'),
    ("step_3_after_format.docx.png", "Step 3: 标题加粗 + 深蓝色", "tag-write", "格式化",
     'format-run --target blk_xxx --rev 2 --bold --font-color 1F4E79'),
    ("step_4_after_table_edit.docx.png", "Step 4: 企业版收入 3200 改为 3500", "tag-table", "表格编辑",
     'table-set-cell --table blk_xxx --rev 3 --row 1 --col 1 --text "3500"'),
    ("step_5_after_add_row.docx.png", "Step 5: 新增数据平台行", "tag-table", "表格编辑",
     'table-add-row --after 3 + table-set-cell x4'),
    ("step_6_restored.docx.png", "Step 6: 快照恢复到最初状态", "tag-restore", "快照恢复",
     'snapshot restore snap_001'),
    ("step_7_final.docx.png", "Step 7: 最终版本", "tag-save", "最终",
     'replace-paragraph + save'),
]

html_parts = ["""<!DOCTYPE html>
<html><head><meta charset="utf-8">
<title>docctl Playground</title>
<style>
  body { font-family: -apple-system, "PingFang SC", sans-serif; max-width: 1400px; margin: 0 auto; padding: 20px; background: #f5f5f5; }
  h1 { text-align: center; color: #1a237e; margin-bottom: 4px; }
  .subtitle { text-align: center; color: #888; margin-bottom: 30px; font-size: 15px; }
  .step { background: #fff; border-radius: 12px; padding: 24px; margin: 24px 0; box-shadow: 0 2px 12px rgba(0,0,0,0.07); }
  .step-header { display: flex; align-items: center; gap: 12px; margin-bottom: 14px; }
  .step-num { background: #1a237e; color: #fff; border-radius: 50%; width: 36px; height: 36px; display: flex; align-items: center; justify-content: center; font-weight: bold; font-size: 15px; flex-shrink: 0; }
  .step-title { font-size: 18px; font-weight: 600; color: #333; }
  .step-tag { font-size: 12px; padding: 3px 10px; border-radius: 4px; color: #fff; }
  .tag-save { background: #4caf50; }
  .tag-write { background: #2196f3; }
  .tag-table { background: #ff9800; }
  .tag-restore { background: #e91e63; }
  .cmd { background: #263238; color: #80cbc4; padding: 10px 16px; border-radius: 6px; font-size: 13px; margin-bottom: 14px; font-family: "SF Mono", Menlo, monospace; }
  .cmd::before { content: "$ docctl "; color: #78909c; }
  .screenshot { text-align: center; }
  .screenshot img { max-width: 100%; border: 1px solid #e0e0e0; border-radius: 8px; box-shadow: 0 1px 6px rgba(0,0,0,0.06); }
  .arrow { text-align: center; font-size: 32px; color: #bbb; margin: 8px 0; }
  .flow { display: flex; align-items: center; justify-content: center; gap: 8px; margin: 30px 0 10px 0; flex-wrap: wrap; }
  .flow-step { background: #e8eaf6; padding: 6px 14px; border-radius: 20px; font-size: 13px; color: #333; }
  .flow-arrow { color: #999; font-size: 18px; }
</style>
</head><body>
<h1>docctl Playground</h1>
<p class="subtitle">Agent 工作流可视化 &mdash; 真实文档截图</p>

<div class="flow">
  <span class="flow-step">open</span><span class="flow-arrow">&rarr;</span>
  <span class="flow-step">outline</span><span class="flow-arrow">&rarr;</span>
  <span class="flow-step">search</span><span class="flow-arrow">&rarr;</span>
  <span class="flow-step">inspect</span><span class="flow-arrow">&rarr;</span>
  <span class="flow-step" style="background:#bbdefb">replace</span><span class="flow-arrow">&rarr;</span>
  <span class="flow-step" style="background:#bbdefb">insert</span><span class="flow-arrow">&rarr;</span>
  <span class="flow-step" style="background:#bbdefb">format</span><span class="flow-arrow">&rarr;</span>
  <span class="flow-step" style="background:#ffe0b2">table-edit</span><span class="flow-arrow">&rarr;</span>
  <span class="flow-step" style="background:#ffe0b2">add-row</span><span class="flow-arrow">&rarr;</span>
  <span class="flow-step" style="background:#f8bbd0">restore</span><span class="flow-arrow">&rarr;</span>
  <span class="flow-step" style="background:#c8e6c9">save</span>
</div>
"""]

for i, (img, title, tag_cls, tag_label, cmd) in enumerate(steps):
    arrow = '<div class="arrow">&#11015;</div>' if i > 0 else ""
    cmd_html = f'<div class="cmd">{h.escape(cmd)}</div>' if cmd else ""
    html_parts.append(f"""
{arrow}
<div class="step">
  <div class="step-header">
    <div class="step-num">{i}</div>
    <div class="step-title">{h.escape(title)}</div>
    <span class="step-tag {tag_cls}">{h.escape(tag_label)}</span>
  </div>
  {cmd_html}
  <div class="screenshot">
    <img src="screenshots/{img}" alt="{h.escape(title)}">
  </div>
</div>
""")

html_parts.append("</body></html>")

out = OUTPUT / "playground.html"
out.write_text("\n".join(html_parts), encoding="utf-8")
print(f"Generated: {out}")

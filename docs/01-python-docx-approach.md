# 方案一：基于 python-docx 的轻量级方案

## 核心思路

直接用 python-docx 操作 OOXML 对象树，封装成 CLI 指令集，让 Agent 精确控制 .docx 文件。

```
Agent → CLI 指令 → python-docx → .docx 文件
```

## 优势

- **部署简单**：`pip install python-docx`，无外部依赖
- **性能高**：纯 Python 操作 XML，毫秒级响应
- **并发友好**：无状态，可同时处理多个文档
- **易于开发**：API 简单清晰，快速出原型

## 劣势

- **格式保真度有限**：只操作 XML 节点，复杂格式（如嵌套表格、图表、SmartArt）可能丢失或无法处理
- **仅支持 .docx**：不支持 .doc、.pdf 导出等
- **排版无感知**：不知道分页位置、实际渲染效果
- **高级功能缺失**：邮件合并、目录自动生成、宏等无法实现

## 技术架构

```
┌──────────────────────────────────────────────────┐
│                  Agent / LLM                      │
└─────────────────────┬────────────────────────────┘
                      │
                      ▼
┌──────────────────────────────────────────────────┐
│              CLI 指令层 (Click/Typer)              │
│                                                   │
│  docctl open report.docx --session=s1             │
│  docctl s1 outline                                │
│  docctl s1 inspect p:3                            │
│  docctl s1 insert text --after=p:2 --text="..."   │
│  docctl s1 format p:3 --bold --size=14            │
│  docctl s1 save --as=output.docx                  │
│                                                   │
└─────────────────────┬────────────────────────────┘
                      │
                      ▼
┌──────────────────────────────────────────────────┐
│           文档引擎层 (python-docx)                 │
│                                                   │
│  ┌────────────┐ ┌────────────┐ ┌──────────────┐  │
│  │ Document   │ │ Addressing │ │ Snapshot     │  │
│  │ Model      │ │ System     │ │ Manager      │  │
│  │ (对象树)    │ │ (寻址系统)  │ │ (版本管理)   │  │
│  └────────────┘ └────────────┘ └──────────────┘  │
│                                                   │
│  ┌────────────┐ ┌────────────┐ ┌──────────────┐  │
│  │ Command    │ │ Query      │ │ Batch        │  │
│  │ Executor   │ │ Engine     │ │ Transaction  │  │
│  │ (操作执行)  │ │ (查询引擎)  │ │ (事务管理)   │  │
│  └────────────┘ └────────────┘ └──────────────┘  │
└──────────────────────────────────────────────────┘
                      │
                      ▼
                  .docx 文件
```

## python-docx 底层能力映射

### 文档对象模型

```python
from docx import Document

doc = Document('report.docx')

# 段落
doc.paragraphs                      # 所有段落列表
doc.paragraphs[2].text              # 第3段文本
doc.paragraphs[2].style.name        # 段落样式名
doc.paragraphs[2].runs              # 段落内的 run 列表
doc.paragraphs[2].runs[0].bold      # 第1个 run 是否加粗
doc.paragraphs[2].runs[0].font.size # 字号

# 表格
doc.tables                          # 所有表格
doc.tables[0].rows[1].cells[2].text # 表格1第2行第3列
doc.tables[0].add_row()             # 添加行

# 图片
doc.inline_shapes                   # 内联图片
doc.paragraphs[3].add_run().add_picture('img.png', width=Inches(4))

# 节/页面设置
doc.sections[0].page_width
doc.sections[0].page_height
doc.sections[0].left_margin

# 页眉页脚
doc.sections[0].header.paragraphs[0].text
doc.sections[0].footer.paragraphs[0].text

# 样式
doc.styles['Heading 1']
doc.styles.add_style('CustomStyle', WD_STYLE_TYPE.PARAGRAPH)
```

### 操作示例

```python
from docx import Document
from docx.shared import Pt, Inches, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH

doc = Document('input.docx')

# 插入段落
new_para = doc.paragraphs[2].insert_paragraph_before('新段落内容')
new_para.style = doc.styles['Heading 2']

# 格式化
run = doc.paragraphs[3].runs[0]
run.bold = True
run.font.size = Pt(14)
run.font.color.rgb = RGBColor(0xFF, 0x00, 0x00)

# 段落对齐
doc.paragraphs[3].alignment = WD_ALIGN_PARAGRAPH.CENTER

# 插入表格
table = doc.add_table(rows=3, cols=4, style='Table Grid')
table.cell(0, 0).text = '标题'

# 查找替换（python-docx 无内置，需自己实现）
for para in doc.paragraphs:
    if '旧文本' in para.text:
        for run in para.runs:
            run.text = run.text.replace('旧文本', '新文本')

# 保存
doc.save('output.docx')
```

## 寻址系统设计

```
寻址语法：
  p:3          → 第3个段落 (paragraph)
  p:3.r:2      → 第3段第2个 run
  t:1          → 第1个表格 (table)
  t:1.r:2.c:3  → 表格1的第2行第3列
  img:2        → 第2张图片
  h:1          → 第1个页眉 (header)
  f:1          → 第1个页脚 (footer)
  sec:2        → 第2个节 (section)
  @"项目介绍"   → 内容匹配（模糊搜索）

映射到 python-docx:
  p:3          → doc.paragraphs[2]
  p:3.r:2      → doc.paragraphs[2].runs[1]
  t:1          → doc.tables[0]
  t:1.r:2.c:3  → doc.tables[0].rows[1].cells[2]
```

## CLI 指令集设计

### 查询指令

```bash
# 文档大纲
docctl s1 outline
# 输出:
# [1] [Heading 1] 项目概述
# [2] [Heading 2] 背景介绍
# [3] [Body Text] 本项目旨在解决...
# [4] [Table 3x4]
# [5] [Heading 2] 实施计划
# [6] [Image 400x300]

# 查看元素详情
docctl s1 inspect p:3
# 输出:
# {
#   "id": "p:3",
#   "type": "paragraph",
#   "style": "Body Text",
#   "text": "本项目旨在解决...",
#   "runs": [
#     {"text": "本项目", "bold": true, "size": 12},
#     {"text": "旨在解决...", "bold": false, "size": 12}
#   ],
#   "alignment": "left"
# }

# 搜索
docctl s1 search "关键词"
# 输出:
# p:3 (offset 5-8): "...解决关键词相关的..."
# p:7 (offset 0-3): "关键词是本项目的..."

# 统计
docctl s1 stats
# 输出:
# paragraphs: 25, tables: 3, images: 5, words: 3420

# 完整文档树
docctl s1 tree
```

### 内容操作指令

```bash
# 插入段落
docctl s1 insert paragraph --after=p:3 --text="新段落" --style="Heading 2"

# 插入文本到现有段落
docctl s1 insert text --target=p:3 --pos=end --text="追加的文字"

# 删除
docctl s1 delete p:3
docctl s1 delete t:1.r:2          # 删除表格的某一行

# 移动
docctl s1 move p:5 --after=p:2

# 替换
docctl s1 replace --target=p:3 --text="完全替换的新文本"
docctl s1 replace-all --find="旧词" --with="新词"

# 插入表格
docctl s1 insert table --after=p:5 --rows=3 --cols=4 --style="Table Grid"

# 插入图片
docctl s1 insert image --after=p:3 --src=chart.png --width=400
```

### 格式操作指令

```bash
# 段落格式
docctl s1 format p:3 --bold --font-size=14 --color=#FF0000
docctl s1 format p:3 --alignment=center
docctl s1 style p:3 --set="Heading 2"

# run 级格式
docctl s1 format p:3.r:2 --italic --underline

# 表格格式
docctl s1 format t:1.r:1 --background=#F0F0F0  # 表头行底色
```

### 表格操作指令

```bash
docctl s1 table t:1 add-row --after=2
docctl s1 table t:1 add-col --after=3
docctl s1 table t:1 delete-row 2
docctl s1 table t:1 set-cell --row=2 --col=3 --text="99.8%"
docctl s1 table t:1 merge --from=r1c1 --to=r1c3
```

### 版本管理指令

```bash
docctl s1 snapshot create --label="v1.0"
docctl s1 snapshot list
docctl s1 snapshot restore --label="v1.0"
docctl s1 snapshot diff --from="v1.0" --to="v2.0"
```

### 批量/事务指令

```bash
docctl s1 batch begin
docctl s1 insert paragraph --after=p:3 --text="..."
docctl s1 format p:4 --bold
docctl s1 delete p:7
docctl s1 batch commit    # 原子提交，全成功或全回滚
# 或
docctl s1 batch abort     # 放弃所有变更
```

### 保存/导出

```bash
docctl s1 save                         # 覆盖保存
docctl s1 save --as=report_v2.docx     # 另存为
docctl s1 close
```

## 项目结构

```
word-cli/
├── pyproject.toml
├── src/
│   └── docctl/
│       ├── __init__.py
│       ├── cli.py              # CLI 入口 (Click/Typer)
│       ├── engine/
│       │   ├── __init__.py
│       │   ├── document.py     # 文档模型封装
│       │   ├── addressing.py   # 寻址系统 (p:3, t:1.r:2.c:3)
│       │   ├── query.py        # 查询引擎
│       │   ├── operations.py   # 内容/格式操作
│       │   ├── table_ops.py    # 表格专用操作
│       │   └── snapshot.py     # 快照/版本管理
│       ├── session/
│       │   ├── __init__.py
│       │   └── manager.py      # 文档会话管理
│       ├── batch/
│       │   ├── __init__.py
│       │   └── transaction.py  # 事务/批量操作
│       └── mcp/
│           ├── __init__.py
│           └── server.py       # MCP Server 适配
├── tests/
│   ├── test_addressing.py
│   ├── test_operations.py
│   └── fixtures/
│       └── sample.docx
└── README.md
```

## 开发路线

### Phase 1 — MVP (2-3周)
- [ ] 寻址系统 (addressing.py)
- [ ] 查询指令: outline, inspect, search, stats
- [ ] 内容指令: insert paragraph/text, delete, replace, replace-all
- [ ] 格式指令: format (bold/italic/size/color), style
- [ ] 保存: save, save --as
- [ ] 基础 CLI 框架

### Phase 2 — 增强 (1-2周)
- [ ] 表格操作: add-row, add-col, set-cell, merge
- [ ] 图片操作: insert image
- [ ] 页眉页脚操作
- [ ] 快照/版本管理

### Phase 3 — Agent 接入 (1周)
- [ ] MCP Server 适配
- [ ] 批量/事务操作
- [ ] Agent 友好的错误信息和提示

### Phase 4 — 高级功能 (长期)
- [ ] 模板系统
- [ ] 样式管理
- [ ] 文档对比 (diff)
- [ ] 与方案二 (LibreOffice) 的引擎可切换

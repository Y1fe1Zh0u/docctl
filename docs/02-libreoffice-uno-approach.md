# 方案二：基于 LibreOffice UNO 的完整方案

## 核心思路

利用 LibreOffice 作为无头文档引擎，通过 Python-UNO 桥接操作文档，封装成 CLI 指令集。

```
Agent → CLI 指令 → Python-UNO Bridge → LibreOffice (headless) → .docx
```

## 优势

- **格式保真度最高**：LibreOffice 是完整排版引擎，打开和保存 .docx 的效果接近 MS Word
- **操作能力最强**：支持表格合并/拆分、邮件合并、宏、图表、目录自动生成
- **格式转换丰富**：.docx .doc .odt .pdf .html .rtf .epub 等多种格式互转
- **排版感知**：能知道分页位置、渲染效果
- **如果项目已集成 LibreOffice，直接复用，零额外成本**

## 劣势

- **部署重**：需安装完整 LibreOffice (300MB+)
- **启动慢**：首次启动进程 1-2s（常驻进程模式可解决）
- **并发受限**：UNO 非线程安全，单进程单文档（进程池可解决）
- **Python 版本绑定**：uno 模块需与 LibreOffice 内置 Python 匹配
- **API 设计陈旧**：UNO 接口复杂冗长，需要厚封装层

## 技术架构

```
┌──────────────────────────────────────────────────────┐
│                    Agent / LLM                        │
└───────────────────────┬──────────────────────────────┘
                        │
                        ▼
┌──────────────────────────────────────────────────────┐
│               CLI 指令层 (Click/Typer)                │
│                                                       │
│  docctl server start                                  │
│  docctl open report.docx --session=s1                 │
│  docctl s1 outline                                    │
│  docctl s1 insert text --after=p:2 --text="..."       │
│  docctl s1 save --as=report_v2.docx                   │
│  docctl s1 export --format=pdf                        │
│                                                       │
└───────────────────────┬──────────────────────────────┘
                        │
                        ▼
┌──────────────────────────────────────────────────────┐
│            UNO 封装层 (Python Wrapper)                │
│                                                       │
│  ┌────────────┐ ┌────────────┐ ┌──────────────┐      │
│  │ Document   │ │ Addressing │ │ Session      │      │
│  │ Wrapper    │ │ System     │ │ Manager      │      │
│  │ (文档封装)  │ │ (寻址系统)  │ │ (会话管理)   │      │
│  └────────────┘ └────────────┘ └──────────────┘      │
│                                                       │
│  ┌────────────┐ ┌────────────┐ ┌──────────────┐      │
│  │ Query      │ │ Command    │ │ Snapshot     │      │
│  │ Engine     │ │ Executor   │ │ Manager      │      │
│  │ (查询引擎)  │ │ (操作执行)  │ │ (快照管理)   │      │
│  └────────────┘ └────────────┘ └──────────────┘      │
└───────────────────────┬──────────────────────────────┘
                        │ Python-UNO Bridge
                        ▼
┌──────────────────────────────────────────────────────┐
│           LibreOffice (Headless 常驻进程)              │
│                                                       │
│  ┌──────────────────────────────────────────────┐    │
│  │  soffice --headless --norestore               │    │
│  │  --accept="socket,host=localhost,port=2002;   │    │
│  │           urp;StarOffice.ComponentContext"     │    │
│  └──────────────────────────────────────────────┘    │
│                                                       │
│  内部:                                                │
│  ┌──────────┐ ┌──────────┐ ┌────────────────┐       │
│  │ 排版引擎  │ │ 格式解析  │ │ 格式转换引擎    │       │
│  │ (Layout)  │ │ (Import) │ │ (Export/Filter)│       │
│  └──────────┘ └──────────┘ └────────────────┘       │
└──────────────────────────────────────────────────────┘
                        │
                        ▼
              .docx / .pdf / .odt / ...
```

## LibreOffice UNO 核心 API 详解

### 1. 进程管理与连接

```python
import subprocess
import time
import uno
from com.sun.star.beans import PropertyValue

# 启动 LibreOffice 无头进程
def start_libreoffice(port=2002):
    proc = subprocess.Popen([
        'soffice',
        '--headless',
        '--norestore',
        '--nologo',
        f'--accept=socket,host=localhost,port={port};urp;StarOffice.ComponentContext'
    ])
    time.sleep(2)  # 等待启动
    return proc

# 连接到 LibreOffice
def connect(port=2002):
    local_context = uno.getComponentContext()
    resolver = local_context.ServiceManager.createInstanceWithContext(
        "com.sun.star.bridge.UnoUrlResolver", local_context)
    ctx = resolver.resolve(
        f"uno:socket,host=localhost,port={port};urp;StarOffice.ComponentContext")
    smgr = ctx.ServiceManager
    desktop = smgr.createInstanceWithContext("com.sun.star.frame.Desktop", ctx)
    return desktop

# 打开文档
def open_document(desktop, file_path):
    url = uno.systemPathToFileUrl(file_path)
    doc = desktop.loadComponentFromURL(url, "_blank", 0, ())
    return doc
```

### 2. 文档查询（Agent "看"文档）

```python
def get_outline(doc):
    """获取文档大纲"""
    text = doc.getText()
    enum = text.createEnumeration()
    result = []
    idx = 0
    while enum.hasMoreElements():
        element = enum.nextElement()
        if element.supportsService("com.sun.star.text.Paragraph"):
            style = element.getPropertyValue("ParaStyleName")
            content = element.getString()
            result.append({
                'id': f'p:{idx}',
                'style': style,
                'text': content[:80] + ('...' if len(content) > 80 else ''),
            })
        elif element.supportsService("com.sun.star.text.TextTable"):
            table = element
            result.append({
                'id': f't:{idx}',
                'type': 'table',
                'rows': table.getRows().getCount(),
                'cols': table.getColumns().getCount(),
            })
        idx += 1
    return result

def inspect_paragraph(doc, para_index):
    """查看段落详情"""
    text = doc.getText()
    enum = text.createEnumeration()
    para = None
    i = 0
    while enum.hasMoreElements():
        el = enum.nextElement()
        if el.supportsService("com.sun.star.text.Paragraph"):
            if i == para_index:
                para = el
                break
            i += 1

    if not para:
        return None

    # 获取 runs
    runs = []
    run_enum = para.createEnumeration()
    while run_enum.hasMoreElements():
        portion = run_enum.nextElement()
        runs.append({
            'text': portion.getString(),
            'bold': portion.getPropertyValue("CharWeight") > 100,
            'italic': portion.getPropertyValue("CharPosture").value != 0,
            'size': portion.getPropertyValue("CharHeight"),
            'color': f'#{portion.getPropertyValue("CharColor"):06X}',
            'font': portion.getPropertyValue("CharFontName"),
        })

    return {
        'id': f'p:{para_index}',
        'style': para.getPropertyValue("ParaStyleName"),
        'text': para.getString(),
        'alignment': para.getPropertyValue("ParaAdjust").value,
        'runs': runs,
    }

def search_text(doc, keyword):
    """搜索文本"""
    search = doc.createSearchDescriptor()
    search.SearchString = keyword
    search.SearchRegularExpression = False
    found = doc.findAll(search)
    results = []
    if found:
        for i in range(found.getCount()):
            match = found.getByIndex(i)
            results.append({
                'text': match.getString(),
                'start': match.getStart(),
                'end': match.getEnd(),
            })
    return results
```

### 3. 内容操作

```python
def insert_text(doc, para_index, text_content, position='after'):
    """在指定位置插入文字"""
    text = doc.getText()
    cursor = text.createTextCursor()

    # 定位到目标段落
    target_para = _get_paragraph(doc, para_index)
    cursor.gotoStart(False)

    if position == 'after':
        # 在段落末尾后插入新段落
        text_range = target_para.getEnd()
        cursor = text.createTextCursorByRange(text_range)
        text.insertControlCharacter(cursor, PARAGRAPH_BREAK, False)
        text.insertString(cursor, text_content, False)
    elif position == 'before':
        text_range = target_para.getStart()
        cursor = text.createTextCursorByRange(text_range)
        text.insertString(cursor, text_content, False)
        text.insertControlCharacter(cursor, PARAGRAPH_BREAK, False)

def delete_paragraph(doc, para_index):
    """删除段落"""
    text = doc.getText()
    para = _get_paragraph(doc, para_index)
    cursor = text.createTextCursorByRange(para)
    # 扩展选区包含段落分隔符
    cursor.goRight(1, True)
    text.insertString(cursor, "", True)  # 用空字符串替换 = 删除

def replace_all(doc, find_str, replace_str):
    """全局替换"""
    search = doc.createSearchDescriptor()
    search.SearchString = find_str
    search.ReplaceString = replace_str
    count = doc.replaceAll(search)
    return count

def insert_table(doc, para_index, rows, cols):
    """插入表格"""
    text = doc.getText()
    target_para = _get_paragraph(doc, para_index)
    cursor = text.createTextCursorByRange(target_para.getEnd())
    text.insertControlCharacter(cursor, PARAGRAPH_BREAK, False)

    table = doc.createInstance("com.sun.star.text.TextTable")
    table.initialize(rows, cols)
    text.insertTextContent(cursor, table, False)
    return table

def insert_image(doc, para_index, image_path, width=None, height=None):
    """插入图片"""
    text = doc.getText()
    target_para = _get_paragraph(doc, para_index)
    cursor = text.createTextCursorByRange(target_para.getEnd())
    text.insertControlCharacter(cursor, PARAGRAPH_BREAK, False)

    image = doc.createInstance("com.sun.star.text.TextGraphicObject")
    image.GraphicURL = uno.systemPathToFileUrl(image_path)
    if width:
        image.Width = width * 100   # mm to 1/100mm
    if height:
        image.Height = height * 100
    text.insertTextContent(cursor, image, False)
```

### 4. 格式操作

```python
from com.sun.star.awt.FontWeight import BOLD, NORMAL
from com.sun.star.awt.FontSlant import ITALIC as FONT_ITALIC, NONE as FONT_NONE

def format_paragraph(doc, para_index, **kwargs):
    """格式化段落"""
    para = _get_paragraph(doc, para_index)

    # 对整个段落创建游标
    text = doc.getText()
    cursor = text.createTextCursorByRange(para.getStart())
    cursor.gotoEndOfParagraph(True)  # 选中整个段落

    if 'bold' in kwargs:
        cursor.setPropertyValue("CharWeight", BOLD if kwargs['bold'] else NORMAL)
    if 'italic' in kwargs:
        cursor.setPropertyValue("CharPosture", FONT_ITALIC if kwargs['italic'] else FONT_NONE)
    if 'font_size' in kwargs:
        cursor.setPropertyValue("CharHeight", kwargs['font_size'])
    if 'color' in kwargs:
        cursor.setPropertyValue("CharColor", kwargs['color'])
    if 'font_name' in kwargs:
        cursor.setPropertyValue("CharFontName", kwargs['font_name'])
    if 'alignment' in kwargs:
        from com.sun.star.style.ParagraphAdjust import LEFT, CENTER, RIGHT, BLOCK
        align_map = {'left': LEFT, 'center': CENTER, 'right': RIGHT, 'justify': BLOCK}
        cursor.setPropertyValue("ParaAdjust", align_map[kwargs['alignment']])

def set_paragraph_style(doc, para_index, style_name):
    """设置段落样式"""
    para = _get_paragraph(doc, para_index)
    para.setPropertyValue("ParaStyleName", style_name)
```

### 5. 表格操作

```python
def table_set_cell(doc, table_index, row, col, text_content):
    """设置表格单元格内容"""
    table = doc.getTextTables().getByIndex(table_index)
    cell = table.getCellByPosition(col, row)
    cell.setString(text_content)

def table_add_row(doc, table_index, after_row=None):
    """添加表格行"""
    table = doc.getTextTables().getByIndex(table_index)
    rows = table.getRows()
    if after_row is not None:
        rows.insertByIndex(after_row + 1, 1)
    else:
        rows.insertByIndex(rows.getCount(), 1)

def table_merge_cells(doc, table_index, start_row, start_col, end_row, end_col):
    """合并单元格"""
    table = doc.getTextTables().getByIndex(table_index)
    cell_range = table.getCellRangeByPosition(start_col, start_row, end_col, end_row)
    cell_range.merge(True)
```

### 6. 保存/导出

```python
def save_as_docx(doc, output_path):
    """保存为 .docx"""
    url = uno.systemPathToFileUrl(output_path)
    props = (PropertyValue("FilterName", 0, "MS Word 2007 XML", 0),)
    doc.storeToURL(url, props)

def save_as_pdf(doc, output_path):
    """导出为 PDF"""
    url = uno.systemPathToFileUrl(output_path)
    props = (PropertyValue("FilterName", 0, "writer_pdf_Export", 0),)
    doc.storeToURL(url, props)

def save_as_odt(doc, output_path):
    """保存为 .odt"""
    url = uno.systemPathToFileUrl(output_path)
    props = (PropertyValue("FilterName", 0, "writer8", 0),)
    doc.storeToURL(url, props)

# 支持的 FilterName 列表:
# "MS Word 2007 XML"     → .docx
# "MS Word 97"           → .doc
# "writer8"              → .odt
# "writer_pdf_Export"    → .pdf
# "HTML (StarWriter)"   → .html
# "Rich Text Format"    → .rtf
# "Text"                → .txt
```

## 进程池管理（解决并发问题）

```python
class LibreOfficePool:
    """LibreOffice 进程池，支持多文档并发操作"""

    def __init__(self, pool_size=4, base_port=2002):
        self.pool_size = pool_size
        self.base_port = base_port
        self.processes = []
        self.available = []  # 可用的 (port, desktop) 元组

    def start(self):
        for i in range(self.pool_size):
            port = self.base_port + i
            proc = start_libreoffice(port)
            self.processes.append(proc)
            desktop = connect(port)
            self.available.append((port, desktop))

    def acquire(self):
        """获取一个可用的 LibreOffice 实例"""
        if not self.available:
            raise RuntimeError("No available LibreOffice instances")
        return self.available.pop()

    def release(self, instance):
        """归还实例"""
        self.available.append(instance)

    def shutdown(self):
        for proc in self.processes:
            proc.terminate()
```

## 寻址系统（与方案一相同）

```
寻址语法：
  p:3          → 第3个段落
  p:3.r:2      → 第3段第2个 text portion
  t:1          → 第1个表格
  t:1.r:2.c:3  → 表格1的第2行第3列
  img:2        → 第2张图片
  h:1          → 第1个页眉
  f:1          → 第1个页脚
  @"项目介绍"   → 内容匹配

映射到 UNO:
  p:3          → text.createEnumeration() 遍历到第3个段落
  t:1          → doc.getTextTables().getByIndex(0)
  t:1.r:2.c:3  → table.getCellByPosition(2, 1)
  img:2        → doc.getGraphicObjects().getByIndex(1)
  h:1          → doc.getTextFields()... (通过 section 的 header)
```

## CLI 指令集（在方案一基础上扩展）

### 方案二独有指令

```bash
# 服务管理
docctl server start --pool-size=4      # 启动 LO 进程池
docctl server status                   # 查看进程池状态
docctl server stop                     # 停止所有进程

# 格式转换（方案一不支持）
docctl s1 export --format=pdf --output=report.pdf
docctl s1 export --format=html --output=report.html
docctl s1 export --format=odt --output=report.odt

# 目录操作（方案一不支持）
docctl s1 toc generate               # 自动生成目录
docctl s1 toc update                 # 更新目录

# 高级格式（方案一难以支持）
docctl s1 page-setup --size=A4 --orientation=portrait --margin-top=2.54cm
docctl s1 insert page-break --after=p:10
docctl s1 insert section-break --after=p:20

# 排版信息（方案一无法提供）
docctl s1 layout info                # 页数、每页的段落分布
docctl s1 layout page 3              # 第3页包含哪些元素
```

## 项目结构

```
word-cli/
├── pyproject.toml
├── Dockerfile                    # 包含 LibreOffice 的 Docker 镜像
├── docker-compose.yml
├── src/
│   └── docctl/
│       ├── __init__.py
│       ├── cli.py                # CLI 入口
│       ├── server/
│       │   ├── __init__.py
│       │   ├── process_pool.py   # LO 进程池管理
│       │   └── connection.py     # UNO 连接管理
│       ├── engine/
│       │   ├── __init__.py
│       │   ├── document.py       # UNO 文档封装
│       │   ├── addressing.py     # 寻址系统
│       │   ├── query.py          # 查询引擎
│       │   ├── content_ops.py    # 内容操作
│       │   ├── format_ops.py     # 格式操作
│       │   ├── table_ops.py      # 表格操作
│       │   ├── image_ops.py      # 图片操作
│       │   ├── export.py         # 导出/格式转换
│       │   └── layout.py         # 排版信息查询
│       ├── session/
│       │   ├── __init__.py
│       │   └── manager.py        # 文档会话管理
│       ├── snapshot/
│       │   ├── __init__.py
│       │   └── manager.py        # 快照/版本管理
│       ├── batch/
│       │   ├── __init__.py
│       │   └── transaction.py    # 事务/批量操作
│       └── mcp/
│           ├── __init__.py
│           └── server.py         # MCP Server 适配
├── tests/
│   ├── test_addressing.py
│   ├── test_operations.py
│   ├── test_export.py
│   └── fixtures/
│       └── sample.docx
└── README.md
```

## Docker 部署

```dockerfile
FROM libreofficedocker/libreoffice-unoserver:latest

# 安装 Python 依赖
COPY requirements.txt /app/
RUN pip install -r /app/requirements.txt

# 复制项目代码
COPY src/ /app/src/
WORKDIR /app

# LibreOffice 在容器启动时自动运行
EXPOSE 2002

CMD ["python", "-m", "docctl.server"]
```

## 可借力的开源生态

| 项目 | 用途 | 地址 |
|------|------|------|
| **unoserver** | LO 进程管理，参考其进程启动/连接逻辑 | https://github.com/unoconv/unoserver |
| **libreoffice-unoserver Docker** | 已打包好的 LO Docker 镜像 | https://github.com/libreofficedocker/libreoffice-unoserver |
| **OOO Dev Tools** | 更友好的 Python UNO 封装 | https://python-ooo-dev-tools.readthedocs.io/ |
| **unoserver-rest-api** | REST API 封装参考 | https://github.com/libreofficedocker/unoserver-rest-api |

## 开发路线

### Phase 1 — 基础设施 (1-2周)
- [ ] LO 进程管理（启动/连接/进程池）
- [ ] 文档会话管理（打开/关闭/多文档）
- [ ] 寻址系统
- [ ] Docker 化

### Phase 2 — 核心指令 (2-3周)
- [ ] 查询指令: outline, inspect, search, stats, tree
- [ ] 内容指令: insert, delete, replace, replace-all, move
- [ ] 格式指令: format, style
- [ ] 保存/导出: save, export (docx/pdf/html/odt)

### Phase 3 — 高级能力 (2-3周)
- [ ] 表格操作: add-row, add-col, set-cell, merge, delete-row
- [ ] 图片操作: insert image
- [ ] 页面设置: page-setup, page-break, section-break
- [ ] 目录: toc generate, toc update
- [ ] 排版信息: layout info, layout page

### Phase 4 — Agent 接入 (1-2周)
- [ ] MCP Server 适配
- [ ] 批量/事务操作
- [ ] 快照/版本管理
- [ ] Agent 友好的错误处理和输出格式

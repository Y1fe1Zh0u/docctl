# 两种方案对比与推荐策略

## 核心对比

```
                        方案一: python-docx         方案二: LibreOffice UNO
─────────────────────────────────────────────────────────────────────────
定位                    轻量快速                    完整可靠
格式保真度              ★★★☆☆                      ★★★★★
操作能力                基本 CRUD + 格式            全部（含排版、目录、宏）
格式转换                仅 .docx                   .docx .pdf .html .odt .rtf ...
性能                    毫秒级                     秒级（常驻进程后接近毫秒）
部署复杂度              pip install                需 LibreOffice + Docker
并发                    无限制                     进程池 (4-8 实例)
开发速度                快 (2-3周MVP)              慢 (4-6周MVP)
排版感知                无                         有（知道分页位置）
适用场景                简单编辑、快速原型           生产级、复杂文档、格式要求高
```

## 推荐策略：引擎可切换架构

**不要二选一，设计一个引擎可切换的架构：**

```
                Agent / LLM
                    │
                    ▼
┌─────────────────────────────────────┐
│         CLI 指令层 (统一接口)         │
│  docctl s1 outline                  │
│  docctl s1 insert text --after=p:2  │
│  docctl s1 format p:3 --bold        │
│  docctl s1 save --as=output.docx    │
└──────────────────┬──────────────────┘
                   │
         ┌─────────┴─────────┐
         ▼                   ▼
┌────────────────┐  ┌────────────────┐
│  Engine:       │  │  Engine:       │
│  python-docx   │  │  LibreOffice   │
│  (轻量/快速)    │  │  (完整/可靠)    │
└────────────────┘  └────────────────┘
```

### 引擎接口定义

```python
from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional

class DocumentEngine(ABC):
    """文档引擎抽象接口"""

    # ── 生命周期 ──
    @abstractmethod
    def open(self, file_path: str) -> str:
        """打开文档，返回 session_id"""

    @abstractmethod
    def save(self, session_id: str, output_path: str, format: str = 'docx'):
        """保存文档"""

    @abstractmethod
    def close(self, session_id: str):
        """关闭文档"""

    # ── 查询 ──
    @abstractmethod
    def outline(self, session_id: str) -> List[Dict]:
        """获取文档大纲"""

    @abstractmethod
    def inspect(self, session_id: str, address: str) -> Dict:
        """查看元素详情"""

    @abstractmethod
    def search(self, session_id: str, keyword: str) -> List[Dict]:
        """搜索文本"""

    @abstractmethod
    def stats(self, session_id: str) -> Dict:
        """文档统计"""

    # ── 内容操作 ──
    @abstractmethod
    def insert_paragraph(self, session_id: str, after: str,
                         text: str, style: Optional[str] = None) -> str:
        """插入段落，返回新元素地址"""

    @abstractmethod
    def insert_text(self, session_id: str, target: str,
                    text: str, position: str = 'end'):
        """在现有段落中插入文本"""

    @abstractmethod
    def delete(self, session_id: str, address: str):
        """删除元素"""

    @abstractmethod
    def replace(self, session_id: str, target: str, text: str):
        """替换元素内容"""

    @abstractmethod
    def replace_all(self, session_id: str, find: str, replace_with: str) -> int:
        """全局替换，返回替换次数"""

    # ── 格式操作 ──
    @abstractmethod
    def format(self, session_id: str, address: str, **properties):
        """格式化元素 (bold, italic, font_size, color, alignment...)"""

    @abstractmethod
    def set_style(self, session_id: str, address: str, style_name: str):
        """设置段落样式"""

    # ── 表格操作 ──
    @abstractmethod
    def table_set_cell(self, session_id: str, table_address: str,
                       row: int, col: int, text: str):
        """设置表格单元格"""

    @abstractmethod
    def table_add_row(self, session_id: str, table_address: str,
                      after: Optional[int] = None):
        """添加表格行"""

    @abstractmethod
    def table_add_col(self, session_id: str, table_address: str,
                      after: Optional[int] = None):
        """添加表格列"""

    # ── 图片操作 ──
    @abstractmethod
    def insert_image(self, session_id: str, after: str,
                     src: str, width: Optional[int] = None,
                     height: Optional[int] = None):
        """插入图片"""
```

### 引擎实现

```python
class PythonDocxEngine(DocumentEngine):
    """基于 python-docx 的轻量引擎"""
    # 实现所有抽象方法...

class LibreOfficeEngine(DocumentEngine):
    """基于 LibreOffice UNO 的完整引擎"""
    # 实现所有抽象方法...
    # 额外方法:
    def export(self, session_id, format, output_path): ...
    def toc_generate(self, session_id): ...
    def layout_info(self, session_id): ...
```

### CLI 中切换引擎

```bash
# 使用 python-docx 引擎（默认，轻量快速）
docctl --engine=docx open report.docx

# 使用 LibreOffice 引擎（完整能力）
docctl --engine=libreoffice open report.docx

# 或通过环境变量
export DOCCTL_ENGINE=libreoffice
docctl open report.docx
```

## 推荐开发顺序

```
Week 1-2: 基础框架 + python-docx 引擎 MVP
  ├── 引擎抽象接口
  ├── 寻址系统
  ├── python-docx 引擎实现（查询 + 基本 CRUD）
  └── CLI 框架

Week 3: python-docx 引擎完善
  ├── 格式操作
  ├── 表格操作
  └── 快照/版本

Week 4-5: LibreOffice 引擎
  ├── LO 进程管理
  ├── UNO 封装 → 实现同一套接口
  ├── 格式转换（PDF/HTML/ODT）
  └── Docker 化

Week 6: Agent 接入
  ├── MCP Server
  ├── 事务/批量操作
  └── 测试 + 文档
```

## 竞品/参考项目

| 项目 | 方向 | 参考价值 |
|------|------|---------|
| [Office-Word-MCP-Server](https://github.com/GongRzhe/Office-Word-MCP-Server) | MCP + python-docx | MCP 接口设计参考 |
| [Docling (IBM)](https://github.com/docling-project/docling) | 文档→结构化数据 | 文档解析思路 |
| [Morph Apply](https://www.morphllm.com/use-cases/ai-document-editor-agents) | 结构安全的AI编辑 | 结构保护思路 |
| [unoserver](https://github.com/unoconv/unoserver) | LO 进程管理 | 进程管理参考 |
| [BlockSuite/AFFiNE](https://github.com/toeverything/blocksuite) | Block + CRDT 编辑器 | Block 模型 + 协作参考 |
| [Univer.ai](https://github.com/dream-num/univer) | 可编程文档引擎 | 文档引擎架构参考 |
| [Typst](https://github.com/typst/typst) | 文档即代码 | CLI + 可编程文档理念 |
| Google Docs API | 原子操作体系 | 操作设计参考 |
| Notion API | Block CRUD | 寻址 + Block 模型参考 |
| ProseMirror | Transaction + Step | 原子操作 + 协作参考 |

## 差异化定位

现有项目的不足（你的机会）：

1. **MCP Word Server 太粗糙** — 只有几个工具，没有寻址系统，操作粒度大
2. **python-docx 是库不是工具** — 需要写代码，Agent 无法直接用
3. **LibreOffice UNO 太底层** — API 复杂，无人做过 Agent 友好的封装
4. **没有"查询"能力** — 现有方案都只能写，不能让 Agent 先"看"文档结构
5. **没有事务/快照** — 操作不可逆，Agent 容易搞坏文档

你的项目可以成为**第一个完整的、Agent-native 的文档 CLI 工具**：
- 精确寻址 + 原子操作 + 查询能力 + 事务安全 + 引擎可切换

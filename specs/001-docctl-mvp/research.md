# Research: docctl MVP

**Date**: 2026-03-18
**Branch**: 001-docctl-mvp

---

## 1. python-docx 内部结构

**Decision**: 使用 `element._element` 访问底层 lxml XML 元素，直接操作 OOXML。

**Findings**:
- 段落 → `<w:p>`，通过 `paragraph._element` 获取
- 表格 → `<w:tbl>`，通过 `table._element` 获取
- 段落属性 → `<w:pPr>`（样式、对齐等）
- 文本 run → `<w:r>` 内含 `<w:t>`
- 所有 XML 操作通过 lxml 完成，python-docx 高层 API 不足以支撑插入/删除操作

**Rationale**: python-docx 的高层 API 不支持在任意位置插入段落，必须走 lxml XML 层。

---

## 2. node_id 生成策略

**Decision**: SHA256(XML内容序列化 + 位置索引)，取前 16 位十六进制，格式 `blk_<hash>`。

```python
import hashlib
from lxml import etree

def generate_node_id(element, position: int) -> str:
    xml_content = etree.tostring(element, encoding='unicode')
    hash_input = f"{xml_content}:{position}".encode('utf-8')
    return "blk_" + hashlib.sha256(hash_input).hexdigest()[:12]
```

**Rationale**: 内容 + 位置组合保证同文档跨会话稳定；纯内容哈希在有重复段落时会碰撞；纯位置在编辑后漂移。

**Alternatives considered**:
- UUID：每次 open 不同，不跨会话稳定，排除
- 纯顺序递增：编辑后漂移，排除
- 纯内容哈希：重复段落碰撞，排除

**Caveat**: 编辑操作（replace/insert/delete）会改变内容或位置，导致 node_id 变化。这是预期行为——写操作后必须重新 `outline`。

---

## 3. 段落插入（XML 层）

**Decision**: 使用 lxml `parent.insert(index + 1, new_element)` 在目标段落后插入。

```python
def insert_paragraph_after(target_para, text: str):
    target_el = target_para._element
    parent = target_el.getparent()
    idx = list(parent).index(target_el)
    W = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'
    new_p = etree.Element(f'{{{W}}}p')
    r = etree.SubElement(new_p, f'{{{W}}}r')
    t = etree.SubElement(r, f'{{{W}}}t')
    t.text = text
    parent.insert(idx + 1, new_p)
```

---

## 4. 段落删除（XML 层）

**Decision**: `element.getparent().remove(element)`

```python
def delete_paragraph(para):
    para._element.getparent().remove(para._element)
```

---

## 5. 段落文本替换（保留样式）

**Decision**: `paragraph.clear()` 清除所有 run，再 `paragraph.add_run(new_text)`。段落级样式（`<w:pPr>`）由 `clear()` 保留。

**Rationale**: `paragraph.text = x` 会破坏 run 结构；`clear()` 只清除 run，保留段落属性。

---

## 6. 文件锁方案

**Decision**: 使用 `filelock` 库（`FileLock`），锁文件路径为 `<session_dir>/session.lock`。

```python
from filelock import FileLock
lock = FileLock(f"{session_dir}/session.lock", timeout=10)
with lock:
    # 读取 working.docx，修改，写回
```

**Rationale**: `filelock` 比 `fcntl` 有更好的超时支持、异常处理和跨平台兼容性。CLI 工具未来可能在 Windows 上运行。

**Alternatives considered**:
- `fcntl.flock`：Unix-only，API 低级，排除
- 无锁：并发写会损坏文档，排除

---

## 7. CLI 框架结构

**Decision**: 使用 `typer`，扁平命令结构（非嵌套 subapp），每个命令直接注册到主 `app`。

```
docctl open <file>
docctl outline <sid>
docctl inspect <sid> <node_id>
docctl insert-paragraph <sid> --after <node_id> --rev <rev> --text "..."
```

**Rationale**: 命令数量约 20 个，扁平结构比嵌套 subapp 更简洁，Agent 调用时命令名更直观。

**File structure**:
```
src/docctl/
  cli.py              # typer app + 所有命令注册
  models/
    session.py        # Session / Manifest dataclass
    node.py           # Node dataclass
  session/
    store.py          # 会话 CRUD
    locking.py        # FileLock 封装
  docx/
    loader.py         # Document 加载/保存
    walker.py         # block 遍历
    resolver.py       # node_id → element
    query.py          # outline / inspect / search / stats
    paragraph_ops.py  # insert / replace / delete / append / prepend
    run_ops.py        # format-run
    table_ops.py      # set-cell / add-row
    style_ops.py      # style-set / format-paragraph
  snapshot/
    manager.py        # 快照创建/列表/恢复/自动清理
  output/
    renderers.py      # JSON / text 输出格式化
  errors.py           # 统一错误码
```

---

## 8. node_id 稳定性边界说明

| 操作 | node_id 变化？ | 原因 |
|------|--------------|------|
| open 同一文件两次 | 否 | 内容+位置不变 |
| replace-paragraph | 是 | 内容变化 |
| insert-paragraph（其他节点） | 是（后续节点） | 位置偏移 |
| delete-paragraph（其他节点） | 是（后续节点） | 位置偏移 |
| style-set / format | 是 | XML 内容变化 |

**结论**: 每次写操作后，Agent 必须重新调用 `outline` 获取最新 node_id，不能缓存旧句柄。这与 `rev` 机制配合，强制 Agent 刷新状态。

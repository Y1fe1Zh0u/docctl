# Python-docx MVP Plan

## 1. 目标

本计划只聚焦 `python-docx` 方案，不处理 LibreOffice、PDF 导出、分页感知、目录生成等高风险能力。

第一版产品定义：

- 输入：`.docx`
- 交互：CLI
- 用户：人类开发者 + Agent
- 核心价值：先看文档结构，再做安全、可控、可恢复的结构化编辑

一句话定义：

> 一个面向 Agent 的 `.docx` 结构化编辑 CLI，而不是一个完整的 Word 替代品。

## 2. 第一版要解决的问题

- 能打开文档并创建可持续操作的会话
- 能稳定列出文档结构，给 Agent 可读的树和节点详情
- 能在段落和基础表格层面做低风险编辑
- 能保存、另存为、回滚
- 能避免“按序号寻址”在编辑后立刻失效

## 3. 非目标

第一版明确不做：

- PDF、HTML、ODT 导出
- 精确分页、页面布局感知
- Word 级别格式保真承诺
- 目录生成、域字段、修订、批注、宏
- 浮动图片、图表、SmartArt
- 通用 `move`
- 通用 `replace-all`
- 复杂表格操作：`add-col`、复杂 merge、复杂 delete-row
- 后台常驻 daemon

## 4. 核心设计决定

### 4.1 会话模型：磁盘持久化会话

第一版不做后台常驻服务，直接做磁盘持久化会话。

建议目录结构：

```text
.docctl/
  sessions/
    <session_id>/
      working.docx
      manifest.json
      snapshots/
        0001-initial.docx
        0002-before-edit.docx
```

工作方式：

1. `open` 时把源文件复制到 `working.docx`
2. 每条 CLI 命令都是独立进程
3. 命令执行时读取 `working.docx`，修改后写回
4. `save` / `save --as` 把 `working.docx` 输出到目标路径
5. `close` 删除会话，或保留用于调试

优点：

- 不需要 daemon
- 进程崩溃不丢会话
- CLI 更容易测试
- 更适合后续包装成 MCP 工具

### 4.2 双地址模型：展示地址 != 写入地址

`p:3` 只能作为展示地址，不能作为稳定写入句柄。

建议引入两层地址：

- 展示地址：`p:3`、`t:1`
- 写入句柄：`node_id + rev`

示例：

```json
{
  "node_id": "blk_17",
  "display": "p:3",
  "rev": 12,
  "type": "paragraph"
}
```

规则：

- 每次写操作都让文档 `rev + 1`
- 所有旧 `rev` 的写入句柄默认过期
- Agent 在写操作之后应重新获取 `outline` 或 `inspect`

这样可以正面解决插入、删除后地址漂移的问题。

### 4.3 输出格式：默认 JSON

第一版 CLI 对 Agent 友好优先，默认 JSON 输出。

建议保留两种模式：

- `--json`：结构化输出，给 Agent/MCP 用
- `--text`：人读友好的简洁输出

如果只能先做一种，先做 JSON。

### 4.4 快照策略：文件级回滚优先

`.docx` 本质是压缩包文件，第一版没必要做细粒度事务系统。

第一版策略：

- 每次写操作前自动生成快照
- 手动支持 `snapshot create/list/restore`
- 恢复方式就是旧文件覆盖 `working.docx`

这比“通用事务回滚”更便宜，也更可靠。

## 5. MVP 命令范围

### 5.1 第一版必须支持

- `open`
- `close`
- `save`
- `save --as`
- `outline`
- `inspect`
- `search`
- `stats`
- `insert paragraph`
- `replace paragraph`
- `append text`
- `prepend text`
- `delete paragraph`
- `style set`
- `format paragraph`
- `format run`
- `table set-cell`
- `table add-row`
- `snapshot create`
- `snapshot list`
- `snapshot restore`

### 5.2 第一版明确延后

- `move`
- `replace-all`
- `table add-col`
- `table delete-row`
- `table merge`
- 页眉页脚编辑
- 图片高级布局
- 批量事务
- MCP server

## 6. 文档模型建议

### 6.1 Block 层优先

不要把实现直接建立在 `doc.paragraphs` 之上。

需要先抽象一个统一的 block 遍历层，至少覆盖：

- 正文段落
- 正文表格
- 表格单元格内段落

第一版先把“正文顺序里的 paragraph/table”走通，再决定是否向表格内更深层扩展统一地址。

### 6.2 节点最小结构

建议内部统一节点结构：

```json
{
  "node_id": "blk_17",
  "rev": 12,
  "display": "p:3",
  "type": "paragraph",
  "style": "Heading 2",
  "text": "项目背景",
  "path": {
    "block_index": 2
  }
}
```

如果是表格单元格：

```json
{
  "node_id": "cell_8",
  "rev": 12,
  "display": "t:1.r:2.c:3",
  "type": "table_cell",
  "text": "99.8%",
  "path": {
    "table_index": 0,
    "row_index": 1,
    "col_index": 2
  }
}
```

### 6.3 Manifest 建议

`manifest.json` 至少包含：

```json
{
  "session_id": "s1",
  "source_path": "/abs/path/input.docx",
  "working_path": "/abs/path/.docctl/sessions/s1/working.docx",
  "created_at": "2026-03-18T00:00:00Z",
  "updated_at": "2026-03-18T00:10:00Z",
  "rev": 12,
  "snapshots": [
    {
      "id": "0001",
      "label": "initial",
      "path": "snapshots/0001-initial.docx"
    }
  ]
}
```

## 7. 模块拆分

建议目录：

```text
src/docctl/
  cli.py
  models/
    session.py
    node.py
  session/
    store.py
    locking.py
  docx/
    loader.py
    walker.py
    resolver.py
    query.py
    paragraph_ops.py
    run_ops.py
    table_ops.py
    style_ops.py
  snapshot/
    manager.py
  output/
    renderers.py
  errors.py
```

职责划分：

- `cli.py`: 参数解析和命令注册
- `session/store.py`: 会话创建、读取、保存、删除
- `session/locking.py`: 避免并发写坏 `working.docx`
- `docx/walker.py`: 文档 block 遍历
- `docx/resolver.py`: `node_id` / `display` 到真实对象的解析
- `docx/query.py`: `outline`、`inspect`、`search`、`stats`
- `docx/paragraph_ops.py`: 插入、替换、删除段落
- `docx/run_ops.py`: run 级格式控制
- `docx/table_ops.py`: `set-cell`、`add-row`
- `docx/style_ops.py`: 样式、对齐
- `snapshot/manager.py`: 快照创建和恢复

## 8. 最难的几个点

### 8.1 地址漂移

这是第一优先级风险。

解决方法：

- `display address` 只用于展示
- 真正写入只接受 `node_id + rev`
- 写后强制刷新

### 8.2 `replace-all`

第一版不要做。

原因：

- 文本经常跨多个 run
- 替换后容易破坏局部格式
- 很难在不损坏结构的情况下保证结果正确

替代方案：

- 先做 `search`
- 再让 Agent 针对命中的节点逐个 `replace`

### 8.3 `move`

第一版不要做。

原因：

- 本质是节点复制 + 原节点删除
- 涉及 XML 层结构稳定性
- 对表格、样式、图片锚点的影响复杂

### 8.4 表格操作

第一版只做：

- `set-cell`
- `add-row`

延后：

- `add-col`
- `delete-row`
- 复杂 merge

### 8.5 进程并发

即使没有 daemon，也要有文件锁。

最少要保证：

- 同一 session 同时只有一个写操作
- 读操作在写入期间不会读到半写状态

## 9. 命令接口草案

### 9.1 生命周期

```bash
docctl open report.docx
docctl close s1
docctl save s1
docctl save-as s1 output.docx
```

### 9.2 查询

```bash
docctl outline s1 --json
docctl inspect s1 blk_17 --rev 12 --json
docctl search s1 "关键词" --json
docctl stats s1 --json
```

### 9.3 编辑

```bash
docctl insert-paragraph s1 --after blk_17 --rev 12 --text "新段落"
docctl replace-paragraph s1 --target blk_17 --rev 12 --text "完全替换"
docctl append-text s1 --target blk_17 --rev 12 --text "追加内容"
docctl prepend-text s1 --target blk_17 --rev 12 --text "前置内容"
docctl delete-paragraph s1 --target blk_17 --rev 12
docctl style-set s1 --target blk_17 --rev 12 --style "Heading 2"
docctl format-paragraph s1 --target blk_17 --rev 12 --alignment center
docctl format-run s1 --target run_5 --rev 12 --bold true --font-size 14
```

### 9.4 表格

```bash
docctl table-set-cell s1 --table tbl_2 --rev 12 --row 2 --col 3 --text "99.8%"
docctl table-add-row s1 --table tbl_2 --rev 12 --after 2
```

### 9.5 快照

```bash
docctl snapshot-create s1 --label before-edit
docctl snapshot-list s1 --json
docctl snapshot-restore s1 0003
```

## 10. 开发阶段

### Phase 0: 项目骨架

- 建 `pyproject.toml`
- 建 `src/docctl`
- 接入 `typer`
- 定义统一错误和 JSON 输出格式

### Phase 1: 会话与只读查询

- `open`
- `close`
- `save`
- `save-as`
- `manifest`
- 文件锁
- `outline`
- `inspect`
- `stats`

交付标准：

- 能打开一份 `.docx`
- 能返回结构化文档树
- 能稳定返回节点详情

### Phase 2: 基础编辑

- `insert-paragraph`
- `replace-paragraph`
- `append-text`
- `prepend-text`
- `delete-paragraph`
- 写前自动快照
- `rev` 递增

交付标准：

- 能完成基本段落增删改
- 写后旧句柄失效，新树可重取

### Phase 3: 样式与搜索

- `search`
- `style-set`
- `format-paragraph`
- `format-run`

交付标准：

- 能做基础搜索
- 能改常见段落和 run 格式

### Phase 4: 基础表格与快照

- `table-set-cell`
- `table-add-row`
- `snapshot-create`
- `snapshot-list`
- `snapshot-restore`

交付标准：

- 能稳定修改简单表格
- 能从错误编辑中恢复

## 11. 测试计划

至少准备这些 fixture：

- `simple_paragraphs.docx`
- `headings_and_body.docx`
- `mixed_runs.docx`
- `simple_table.docx`
- `image_inline.docx`
- `real_world_sample.docx`

测试类型：

- 地址解析测试
- 会话持久化测试
- 写后 `rev` 失效测试
- 段落插入/删除/替换测试
- run 格式测试
- 表格单元格编辑测试
- 快照恢复测试

## 12. 当前建议的最小可交付版本

如果要尽快做出可用版本，可以进一步收缩成：

- `open`
- `outline`
- `inspect`
- `stats`
- `insert-paragraph`
- `replace-paragraph`
- `delete-paragraph`
- `save-as`

只要这 8 个命令稳定，就已经足够证明方案成立。

## 13. 后续扩展顺序

MVP 稳定后再考虑：

1. `search`
2. run 级格式
3. 表格基础操作
4. 快照完善
5. MCP 封装
6. 再评估是否需要 LibreOffice sidecar

## 14. 一句话判断

`python-docx` 方案适合先做一个 Agent-safe 的 `.docx` 结构化编辑器 MVP，但前提是：

- 收窄能力边界
- 放弃用 `p:3` 作为稳定写入地址
- 不在第一版追求完整 Word 能力

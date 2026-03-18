# Feature Specification: docctl MVP — 面向 Agent 的 .docx 结构化编辑 CLI

**Feature Branch**: `001-docctl-mvp`
**Created**: 2026-03-18
**Status**: Draft

## User Scenarios & Testing *(mandatory)*

### User Story 1 - 打开文档并查看结构 (Priority: P1)

开发者或 Agent 拿到一份 `.docx` 文件，需要先了解文档结构，再决定如何编辑。通过 `docctl open` 建立会话，再用 `outline` 获取文档树，用 `inspect` 查看节点详情，用 `stats` 获取统计信息。

**Why this priority**: 这是所有编辑操作的前提。没有稳定的文档结构视图，Agent 无法安全地寻址和操作节点。

**Independent Test**: 对任意 `.docx` 执行 `open` + `outline`，能返回包含 `node_id`、`display`、`rev` 的 JSON 树，即为可用 MVP。

**Acceptance Scenarios**:

1. **Given** 一份合法的 `.docx` 文件，**When** 执行 `docctl open report.docx`，**Then** 返回 `session_id`，并在 `.docctl/sessions/<id>/` 下生成 `working.docx` 和 `manifest.json`
2. **Given** 已打开的会话，**When** 执行 `docctl outline <session_id> --json`，**Then** 返回包含所有顶层 block 节点的 JSON 数组，每个节点含 `node_id`、`display`、`type`、`rev`、`text`
3. **Given** 已打开的会话，**When** 执行 `docctl inspect <session_id> <node_id> --rev <rev>`，**Then** 返回该节点的完整详情 JSON
4. **Given** 已打开的会话，**When** 执行 `docctl stats <session_id>`，**Then** 返回段落数、表格数、字数等统计信息

---

### User Story 2 - 安全编辑段落内容 (Priority: P1)

Agent 需要对文档中的段落做增删改操作，且操作必须是幂等可验证的。使用 `node_id + rev` 作为写入句柄，写操作后 `rev` 递增，旧句柄自动失效，防止地址漂移导致的错误编辑。

**Why this priority**: 段落编辑是核心价值。`rev` 机制是防止 Agent 在插入/删除后用过期地址写坏文档的关键安全保障。

**Independent Test**: 执行 `insert-paragraph` 后，旧 `rev` 的写操作被拒绝，新 `outline` 返回更新后的树，即验证通过。

**Acceptance Scenarios**:

1. **Given** 已打开的会话和有效的 `node_id + rev`，**When** 执行 `docctl insert-paragraph <sid> --after <node_id> --rev <rev> --text "新段落"`，**Then** 文档中插入新段落，`rev` 递增，返回新节点信息
2. **Given** 已打开的会话，**When** 使用过期的 `rev` 执行任意写操作，**Then** 返回错误 `{"error": "rev_mismatch", ...}`，文档不被修改
3. **Given** 已打开的会话，**When** 执行 `docctl replace-paragraph <sid> --target <node_id> --rev <rev> --text "替换内容"`，**Then** 目标段落文本被完全替换
4. **Given** 已打开的会话，**When** 执行 `docctl delete-paragraph <sid> --target <node_id> --rev <rev>`，**Then** 目标段落被删除，后续节点 `display` 地址更新，`node_id` 不变
5. **Given** 已打开的会话，**When** 执行 `append-text` 或 `prepend-text`，**Then** 文本追加/前置到目标段落末尾/开头

---

### User Story 3 - 搜索与样式格式操作 (Priority: P2)

Agent 需要在文档中搜索关键词定位节点，并对段落样式、对齐方式、run 级格式（粗体、字号等）进行修改。

**Why this priority**: 搜索是 Agent 定位节点的重要手段；样式操作是文档编辑的常见需求，但不影响核心数据完整性。

**Independent Test**: 执行 `search` 返回命中节点列表，再对命中节点执行 `style-set`，文档样式变更可通过 `inspect` 验证。

**Acceptance Scenarios**:

1. **Given** 已打开的会话，**When** 执行 `docctl search <sid> "关键词" --json`，**Then** 返回所有包含该关键词的节点列表，含 `node_id`、`display`、`text` 片段
2. **Given** 已打开的会话，**When** 执行 `docctl style-set <sid> --target <node_id> --rev <rev> --style "Heading 2"`，**Then** 目标段落样式变更为 Heading 2
3. **Given** 已打开的会话，**When** 执行 `docctl format-paragraph <sid> --target <node_id> --rev <rev> --alignment center`，**Then** 段落对齐方式变更
4. **Given** 已打开的会话，**When** 执行 `docctl format-run <sid> --target <run_id> --rev <rev> --bold true --font-size 14`，**Then** 目标 run 的格式属性变更

---

### User Story 4 - 基础表格操作 (Priority: P2)

Agent 需要读取和修改文档中的简单表格，包括设置单元格内容和追加行。

**Why this priority**: 表格是 `.docx` 文档的常见结构，但操作复杂度高，第一版只做最安全的两个操作。

**Independent Test**: 对含表格的 `.docx` 执行 `table-set-cell`，通过 `inspect` 验证单元格内容变更。

**Acceptance Scenarios**:

1. **Given** 已打开的含表格会话，**When** 执行 `docctl table-set-cell <sid> --table <tbl_id> --rev <rev> --row 2 --col 3 --text "99.8%"`，**Then** 指定单元格内容被替换
2. **Given** 已打开的含表格会话，**When** 执行 `docctl table-add-row <sid> --table <tbl_id> --rev <rev> --after 2`，**Then** 在第 2 行后插入空行，`rev` 递增

---

### User Story 5 - 快照与恢复 (Priority: P2)

Agent 或用户在编辑前创建快照，编辑出错后可以恢复到任意历史快照，保障编辑安全。

**Why this priority**: 快照是 Agent 操作安全网。每次写操作前自动快照，确保任何错误都可回滚。

**Independent Test**: 执行写操作后执行 `snapshot-restore`，文档恢复到写操作前状态，`rev` 回退。

**Acceptance Scenarios**:

1. **Given** 已打开的会话，**When** 执行任意写操作，**Then** 系统自动在写操作前创建快照
2. **Given** 已打开的会话，**When** 执行 `docctl snapshot-create <sid> --label before-edit`，**Then** 创建命名快照，记录在 `manifest.json`
3. **Given** 已打开的会话，**When** 执行 `docctl snapshot-list <sid> --json`，**Then** 返回所有快照列表含 id、label、时间戳
4. **Given** 已打开的会话，**When** 执行 `docctl snapshot-restore <sid> <snapshot_id>`，**Then** `working.docx` 恢复到该快照状态，`rev` 更新

---

### User Story 6 - 保存与关闭会话 (Priority: P1)

编辑完成后，将 `working.docx` 输出到目标路径，或关闭会话释放资源。

**Why this priority**: 没有 save，所有编辑都无法持久化到用户文件。

**Independent Test**: 执行 `save-as` 后，目标路径生成有效的 `.docx` 文件，可用 Word 打开。

**Acceptance Scenarios**:

1. **Given** 已编辑的会话，**When** 执行 `docctl save <sid>`，**Then** `working.docx` 覆盖写回源文件路径
2. **Given** 已编辑的会话，**When** 执行 `docctl save-as <sid> output.docx`，**Then** 在指定路径生成新文件，会话继续存在
3. **Given** 任意会话，**When** 执行 `docctl close <sid>`，**Then** 会话目录被清理，`manifest.json` 删除

---

### Edge Cases

- 打开不存在或损坏的 `.docx` 文件时，返回明确错误信息，不创建会话
- 使用不存在的 `session_id` 执行命令时，返回 `session_not_found` 错误
- 使用过期 `rev` 执行写操作时，返回 `rev_mismatch` 错误，文档不被修改
- 同一会话并发写操作时，文件锁保证只有一个写操作执行，另一个返回 `session_locked` 错误
- `node_id` 不存在时，返回 `node_not_found` 错误
- 表格行列索引越界时，返回明确的边界错误
- 快照 id 不存在时，`snapshot-restore` 返回错误，不修改文档
- `save` 时目标路径无写权限，返回权限错误，`working.docx` 不受影响

## Requirements *(mandatory)*

### Functional Requirements

**会话管理**

- **FR-001**: 系统 MUST 支持 `open <file.docx>` 命令，创建磁盘持久化会话，返回 6 位字母数字格式的 `session_id`（如 `s1a2b3`）
- **FR-002**: 系统 MUST 在会话目录下维护 `working.docx`（工作副本）和 `manifest.json`（会话元数据）
- **FR-003**: 系统 MUST 支持 `close <session_id>` 命令，清理会话目录
- **FR-004**: 系统 MUST 支持 `save <session_id>` 将工作副本写回源路径
- **FR-005**: 系统 MUST 支持 `save-as <session_id> <output_path>` 另存为新路径
- **FR-006**: 系统 MUST 使用文件锁防止同一会话的并发写操作

**双地址模型**

- **FR-007**: 系统 MUST 为每个 block 节点分配稳定的 `node_id`（如 `blk_17`），在文档生命周期内不变
- **FR-008**: 系统 MUST 维护文档级 `rev` 计数器，每次写操作后递增
- **FR-009**: 所有写操作 MUST 要求调用方提供 `--rev <rev>`，与当前文档 `rev` 不匹配时拒绝操作
- **FR-010**: `display` 地址（如 `p:3`）MUST 仅用于展示，不作为写入句柄

**只读查询**

- **FR-011**: 系统 MUST 支持 `outline <session_id>` 返回文档 block 树；顶层段落节点含 `node_id`、`display`、`type`、`rev`、`text`、`style`；表格节点额外包含每个单元格的 `cell_id`、行列坐标、文本前 50 字符摘要；需深入单元格详情时使用 `inspect`
- **FR-012**: 系统 MUST 支持 `inspect <session_id> <node_id>` 返回节点完整详情
- **FR-013**: 系统 MUST 支持 `stats <session_id>` 返回段落数、表格数、字数统计
- **FR-014**: 系统 MUST 支持 `search <session_id> <keyword>` 返回包含关键词的节点列表

**段落编辑**

- **FR-015**: 系统 MUST 支持 `insert-paragraph` 在指定节点后插入新段落
- **FR-016**: 系统 MUST 支持 `replace-paragraph` 完全替换目标段落文本
- **FR-017**: 系统 MUST 支持 `append-text` 在目标段落末尾追加文本
- **FR-018**: 系统 MUST 支持 `prepend-text` 在目标段落开头前置文本
- **FR-019**: 系统 MUST 支持 `delete-paragraph` 删除目标段落

**样式与格式**

- **FR-020**: 系统 MUST 支持 `style-set` 设置段落样式名称
- **FR-021**: 系统 MUST 支持 `format-paragraph` 设置段落对齐方式
- **FR-022**: 系统 MUST 支持 `format-run` 设置 run 级格式（粗体、斜体、字号、字体颜色）

**表格操作**

- **FR-023**: 系统 MUST 支持 `table-set-cell` 设置指定单元格文本内容
- **FR-024**: 系统 MUST 支持 `table-add-row` 在指定行后追加空行

**快照**

- **FR-025**: 系统 MUST 在每次写操作前自动创建快照；自动快照最多保留 20 个，超出时自动删除最旧的自动快照；手动命名快照不受此限制
- **FR-026**: 系统 MUST 支持 `snapshot-create` 手动创建命名快照；自动快照 label 格式为 `auto-<rev>-<timestamp>`（如 `auto-12-20260318T143022`），手动快照 label 由用户指定
- **FR-027**: 系统 MUST 支持 `snapshot-list` 列出所有快照
- **FR-028**: 系统 MUST 支持 `snapshot-restore` 将工作副本恢复到指定快照

**输出格式**

- **FR-029**: 所有命令 MUST 默认输出 JSON，支持 `--text` 切换为人读友好格式
- **FR-030**: 错误响应 MUST 包含 `error` 字段（错误码）和 `message` 字段（描述）

### Key Entities

- **Session**: 一次文档编辑会话，含 `session_id`、源路径、工作副本路径、`rev`、快照列表
- **Node**: 文档中的一个 block 单元（段落或表格），含 `node_id`、`display`、`type`、`rev`、`text`、`path`
- **Snapshot**: 某一时刻的文档副本，含 `snapshot_id`、`label`、创建时间、文件路径
- **Manifest**: 会话元数据文件，记录会话状态、`rev`、快照索引

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Agent 能在 3 条命令内（open → outline → inspect）获取任意节点的完整信息，无需人工干预
- **SC-002**: 使用过期 `rev` 的写操作 100% 被拒绝，文档内容不被意外修改
- **SC-003**: 所有写操作在执行前自动创建快照，快照恢复成功率 100%
- **SC-004**: 并发写操作场景下，文件锁保证文档不出现损坏或半写状态
- **SC-005**: 所有命令的 JSON 输出格式稳定，Agent 可直接解析，无需额外处理
- **SC-006**: 对包含 100 个以上段落的文档，`outline` 命令在 2 秒内返回完整结构
- **SC-007**: MVP 的 8 个核心命令（open/outline/inspect/stats/insert-paragraph/replace-paragraph/delete-paragraph/save-as）全部通过集成测试

## Clarifications

### Session 2026-03-18

- Q: `node_id` 的生成策略？→ A: 基于段落/表格在 XML 中的内容哈希生成，跨会话稳定（内容不变则 id 不变）
- Q: `outline` 对表格内段落的覆盖深度？→ A: 顶层展开 + 表格包含单元格摘要（cell_id、行列坐标、文本前 50 字符），需深入时用 `inspect`
- Q: 自动快照保留策略？→ A: 自动快照保留最近 20 个（超出时自动清理最旧的），手动命名快照不受限制
- Q: `session_id` 格式？→ A: 短随机 ID，6位字母数字（如 `s1a2b3`）
- Q: 自动快照 label 命名规则？→ A: `auto-<rev>-<timestamp>`（如 `auto-12-20260318T143022`），与手动快照明确区分

## Assumptions

- 第一版只处理 `.docx` 格式，不支持 `.doc`、`.odt` 等其他格式
- 会话存储在当前工作目录的 `.docctl/sessions/` 下，不支持自定义路径（第一版）
- `node_id` 基于段落/表格在 XML 中的内容哈希生成，内容不变时跨会话稳定；内容变更后 `node_id` 随之变化
- 文件锁使用操作系统级文件锁（fcntl），不支持跨机器分布式锁
- 第一版不做 PDF、HTML 导出，不做目录生成、域字段、修订、批注
- `search` 只做文本精确匹配，不支持正则或模糊搜索（第一版）
- 表格操作只支持简单矩形表格，不支持合并单元格的复杂表格
- `format-run` 操作针对段落内所有 run，不支持精确选区（第一版）

# SQLite 快照差异工具 / SQLite Snapshot Diff

本项目是一个本地优先的 SQLite/CSV 快照与差异报告 CLI，适合数据工程师、后端开发者、QA 在数据库迁移、批量导入、回填脚本、CI 检查中快速识别 schema 漂移与数据变化。

它支持：

- 读取 SQLite 数据库文件
- 读取一个 CSV 文件夹并视作多张表
- 生成稳定 JSON 快照
- 比较两个快照并输出 JSON 或 Markdown 报告
- 基于主键进行行级差异识别
- 在 CI 中按阈值失败退出

## 为什么做这个工具

常见的数据变更检查往往落在脚本、SQL 或人工 spot-check 上，存在这些问题：

- 缺少统一快照格式，难以追溯
- 变更只看 schema，不看数据
- CSV 导入前后没有结构化差异报告
- CI 中很难做稳定的数据漂移门禁

`sqlite-snapshot-diff` 试图用尽量少的依赖解决这些问题。

## 特性

- 标准库优先，仅依赖 Python 标准库
- 快照内容稳定，可提交到仓库或作为 CI artifact 保存
- schema 摘要包含列名、类型、是否可空、主键顺序
- data 摘要包含行数、采样哈希、主键列、可选行级索引
- diff 报告包含表新增/删除、列变更、行新增/删除/修改
- Markdown 报告适合 PR 评论、审计记录、人工复核
- JSON 报告适合集成脚本、自动化质量门禁

## 安装

### 方式一：本地开发安装

```bash
python -m pip install -e .
```

### 方式二：直接运行模块

```bash
python -m sqlite_snapshot_diff --help
```

## CLI 概览

```bash
sqlite-snapshot-diff init-config
sqlite-snapshot-diff snapshot --source ./examples/demo_before.db --kind sqlite --output before.json
sqlite-snapshot-diff snapshot --source ./examples/csv_before --kind csv --output csv_before.json
sqlite-snapshot-diff inspect --snapshot before.json --format markdown
sqlite-snapshot-diff diff --before before.json --after after.json --format markdown --output report.md
sqlite-snapshot-diff diff --before before.json --after after.json --fail-on row_changes
```

## 命令说明

### `init-config`

生成一个默认配置文件：

```bash
sqlite-snapshot-diff init-config --output sqlite-snapshot-diff.json
```

默认配置包含：

- 哈希采样行数
- 行级 diff 最大行数
- CSV 编码
- CSV 方言参数

### `snapshot`

为 SQLite 数据库或 CSV 文件夹生成快照。

```bash
sqlite-snapshot-diff snapshot \
  --source ./examples/demo_before.db \
  --kind sqlite \
  --output snapshots/before.json
```

```bash
sqlite-snapshot-diff snapshot \
  --source ./examples/csv_before \
  --kind csv \
  --format markdown
```

关键参数：

- `--source`: SQLite 文件路径或 CSV 文件夹路径
- `--kind`: `sqlite` 或 `csv`
- `--output`: 输出文件；不传则打印到标准输出
- `--format`: `json` 或 `markdown`
- `--config`: 可选配置文件

### `inspect`

查看已有快照摘要。

```bash
sqlite-snapshot-diff inspect --snapshot snapshots/before.json --format markdown
```

### `diff`

比较两个快照。

```bash
sqlite-snapshot-diff diff \
  --before snapshots/before.json \
  --after snapshots/after.json \
  --format markdown \
  --output reports/diff.md
```

关键参数：

- `--before`: 旧快照
- `--after`: 新快照
- `--format`: `json` 或 `markdown`
- `--output`: 输出文件
- `--fail-on`: 门禁条件

`--fail-on` 支持：

- `none`
- `schema_changes`
- `row_changes`
- `table_changes`
- `any_changes`

退出码：

- `0`: 正常，无命中的失败条件
- `1`: 命中了 `--fail-on` 指定条件
- `2`: 参数错误或运行时错误

## 快照格式

快照为稳定 JSON，对象键排序输出，便于对比与缓存。

顶层结构示例：

```json
{
  "snapshot_version": 1,
  "source": {
    "kind": "sqlite",
    "path": "examples/demo_before.db"
  },
  "config": {
    "sample_rows": 50,
    "row_diff_limit": 5000
  },
  "tables": {
    "users": {
      "schema": {
        "columns": [
          {
            "name": "id",
            "type": "INTEGER",
            "nullable": true,
            "pk_position": 1
          }
        ]
      },
      "data": {
        "row_count": 3,
        "sample_hash": "..."
      }
    }
  }
}
```

## 差异规则

### Schema diff

会检测：

- 表新增/删除
- 列新增/删除
- 列顺序变化
- 类型变化
- 可空性变化
- 主键组成变化

### Row diff

当表具有主键时：

- 使用主键列构造稳定键
- 标记 `added`、`removed`、`changed`
- 对 `changed` 行列出变更列的前后值

当表没有主键时：

- 仍会比较行数
- 使用采样哈希反映内容变化
- 不执行精确的行级 added/removed/changed 分析

## 大表采样策略

为了在本地和 CI 中保持可用性，工具默认不会对无限大数据集做全量内容摘要。

默认策略：

- 始终统计全表行数
- 读取按主键或 `rowid` 排序后的前 N 行进行稳定采样
- 对采样行做 canonical JSON 序列化后计算 SHA256
- 若表有主键且行数不超过 `row_diff_limit`，才进行完整行级 diff

这意味着：

- 快照中的 `sample_hash` 是摘要信号，不是全量校验和
- 无主键大表更适合用来发现“疑似变化”，不适合做精确审计

## 隐私说明

本工具设计为本地运行，不会主动联网，也不会上传数据库内容。

但请注意：

- 快照可能包含采样行的实际值
- Markdown/JSON 报告可能暴露敏感字段
- 建议在生产数据上配合脱敏副本或受控目录使用

如果你的数据包含 PII、凭据、令牌、财务明细，请不要把原始快照或报告直接提交到公共仓库。

## 限制

- 仅支持 SQLite 文件，不支持 PostgreSQL/MySQL 直连
- CSV 输入按“每个文件是一张表”处理
- CSV schema 由表头和内容推断，类型推断是启发式的
- SQLite `NOT NULL` 与 `PRIMARY KEY` 在某些历史表定义中可能存在语义边界
- 无主键表无法得到可靠的精确行级 diff
- 超大表的行级 diff 会被 `row_diff_limit` 限制

## CI 用法

### GitHub Actions

仓库内已包含示例工作流：`.github/workflows/ci.yml`

典型使用：

```bash
python -m sqlite_snapshot_diff snapshot --source before.db --kind sqlite --output before.json
python -m sqlite_snapshot_diff snapshot --source after.db --kind sqlite --output after.json
python -m sqlite_snapshot_diff diff --before before.json --after after.json --fail-on any_changes
```

如果你只想在 schema 变更时失败：

```bash
python -m sqlite_snapshot_diff diff --before before.json --after after.json --fail-on schema_changes
```

## 示例

项目自带：

- `examples/demo_before.db`
- `examples/demo_after.db`
- `examples/csv_before/`
- `examples/csv_after/`

你可以直接运行：

```bash
python -m sqlite_snapshot_diff snapshot --source examples/demo_before.db --kind sqlite --output before.json
python -m sqlite_snapshot_diff snapshot --source examples/demo_after.db --kind sqlite --output after.json
python -m sqlite_snapshot_diff diff --before before.json --after after.json --format markdown
```

## 开发

```bash
python -m unittest discover -s tests -v
```

## 许可证

本项目使用 MIT License，见 [LICENSE](./LICENSE)。

---

## English

SQLite Snapshot Diff is a local-first CLI for creating stable snapshots from SQLite databases or CSV folders and producing JSON/Markdown drift reports.

### Highlights

- Snapshot SQLite files or CSV directories
- Stable JSON schema for repeatable automation
- Compare schema and row-level data changes
- Primary-key aware row diff
- CI-friendly exit codes via `--fail-on`
- Standard-library-first implementation

### Quick Start

```bash
python -m pip install -e .
sqlite-snapshot-diff snapshot --source ./examples/demo_before.db --kind sqlite --output before.json
sqlite-snapshot-diff snapshot --source ./examples/demo_after.db --kind sqlite --output after.json
sqlite-snapshot-diff diff --before before.json --after after.json --format markdown
```

### Commands

- `init-config`: write a default configuration file
- `snapshot`: build a snapshot from SQLite or CSV
- `inspect`: render a snapshot as JSON or Markdown
- `diff`: compare two snapshots and optionally fail CI

### Privacy

The tool runs locally and does not send data over the network, but snapshots and reports may still contain sampled row values. Avoid committing sensitive production data snapshots to public repositories.

### Large Table Strategy

The CLI always computes row counts, uses deterministic sampled hashes for content signals, and performs full primary-key row diffs only when row counts stay under `row_diff_limit`.

### Limits

- SQLite only
- CSV schema inference is heuristic
- Precise row diff requires a primary key
- Very large tables are summarized rather than exhaustively diffed

### Testing

```bash
python -m unittest discover -s tests -v
```

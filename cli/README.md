# Sky Cosmetic CLI 工具集

用于在光遇客户端更新后，自动扫描客户端资产（Steam / 网易国服）、计算装扮 ID、比对差量、推导本地化中文名，并安全同步合并至生产 JSON 的独立命令行工具。

---

## 快速使用

依赖由仓库根的 `pyproject.toml` + `uv.lock` 统一管理，先在根目录执行一次 `uv sync`，随后进入 `cli/` 目录运行：

```bash
cd cli
uv run python . --help
```

以下示例均在 `cli/` 目录内执行。在仓库根目录可改用等价写法 `uv run python -m cli <subcommand>`；`--json`、图标目录和独立候选文件等默认路径锚定仓库根，不受当前目录影响。

### 1. 扫描客户端资产 (`scan`)

自动识别 Steam 国际服或网易国服客户端，统计 `OutfitDefs`、`PlaceableDefs`、`NpcDefs` 及 `Localizable.strings` 数量：

```bash
# 扫描网易国服客户端
uv run python . scan -g "G:\GGames\FeverApps\sky"

# 扫描 Steam 国际服客户端
uv run python . scan -g "G:\GGames\Steam\steamapps\common\Sky Children of the Light"
```

### 2. 差量分析与中文名推导 (`diff`)

按部位和 FNV-1a ID 对比客户端与正式库。报告包含 `recovered`、`new_items` 和 `slot_conflicts`。如果已有 ID 仅在其他部位出现，保留原记录，把新候选列入冲突报告，留待人工核对。导出路径必须为新文件。

```bash
uv run python . diff -g "G:\GGames\FeverApps\sky" -o diff_report.json
```

### 3. 安全同步与合并 (`sync`)

0.3.0-beta.1 的 `diff` 和 `sync` 共用候选生成逻辑。补全内部名时保留手工中文名及非空元数据。新增条目保留原始 `season`，生成十字段记录。来源未定时留空。使用旧版正式库时请先阅读[一次性迁移说明](../scripts/20261218/README.md)。

- 默认只打印差异，无交互写入。加 `--preview-only` 会在仓库 `tmp/sync/` 下生成带时间戳的候选，指定 `-o` 时写到指定新文件。不会覆盖 GUI 草稿。
- `--confirm` 与预览或指定输出互斥。确认时会重新扫描客户端，扫描前后请保持输入不变。Agent 需先展示差异，获得明确许可后方可写入。
- 写入前按字节备份到 `assets/cosmetic/json/archive/cosmetic_data.bak.<时间戳>.json`，检查文件是否被其他程序改动，再原子替换。

```bash
# 只读检查
uv run python . sync -g "path/to/Sky"

# 单独导出预览
uv run python . sync -g "path/to/Sky" --preview-only

# 已审核且确认本次差量后执行
uv run python . sync -g "path/to/Sky" --confirm
```

---

### 4. 图标库清理 (`clean-icons`)

清理 `assets/cosmetic/image` 中同 ID 的冗余【待标】图片，并与生产 JSON 对齐命名：

```bash
# 演练：只统计待清理项，不删除任何文件
uv run python . clean-icons --dry-run

# 确认无误后再实际执行
uv run python . clean-icons
```

---

## 项目架构

- `cli/providers/`:
  - `base.py`: 抽象资产读取器
  - `steam.py`: Steam 国际服文件夹资产提供者
  - `netease.py`: 网易国服 `pak/*.pak`（zipfile 句柄透明读取）资产提供者
- `cli/commands/`:
  - `scan.py`: 资产探索与统计
  - `diff.py`: 差量对比、FNV-1a 计算、中文名推导
  - `sync.py`: 安全合并与自动备份
- `cli/utils.py`: 算法工具（32 位 FNV-1a、富文本清洗、Apple Strings 解析）与仓库根路径锚定 `repo_path()`

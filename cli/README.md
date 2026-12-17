# Sky Cosmetic CLI 工具集

用于在光遇客户端更新后，自动扫描客户端资产（Steam / 网易国服）、计算装扮 ID、比对差量、推导本地化中文名，并安全同步合并至生产 JSON 的独立命令行工具。

---

## 快速使用

依赖由仓库根的 `pyproject.toml` + `uv.lock` 统一管理，先在根目录执行一次 `uv sync`，随后进入 `cli/` 目录运行：

```bash
cd cli
uv run python . --help
```

以下示例均在 `cli/` 目录内执行。在仓库根目录可改用等价写法 `uv run python -m cli <subcommand>`；`--json`、图标目录和 UI 预览文件等默认路径锚定仓库根，不受当前目录影响。

### 1. 扫描客户端资产 (`scan`)

自动识别 Steam 国际服或网易国服客户端，统计 `OutfitDefs`、`PlaceableDefs`、`NpcDefs` 及 `Localizable.strings` 数量：

```bash
# 扫描网易国服客户端
uv run python . scan -g "G:\GGames\FeverApps\sky"

# 扫描 Steam 国际服客户端
uv run python . scan -g "G:\GGames\Steam\steamapps\common\Sky Children of the Light"
```

### 2. 差量分析与中文名推导 (`diff`)

对比客户端 1592 条装备与生产 `cosmetic_data.json`（1241 条）：
- 自动运用 32 位 FNV-1a 哈希算法匹配内部名称
- 查出可 100% 恢复内部名称的旧装扮条目（251 条）
- 查出全新未收录条目（422 条）并推导关联中文名
- 可选将结果导出为 JSON 报告

```bash
uv run python . diff -g "G:\GGames\FeverApps\sky" -o diff_report.json
```

### 3. 安全同步与合并 (`sync`)

将客户端全新装扮追加收录，并自动补全历史缺失的 `internal_name`。

> [!IMPORTANT]
> **安全保险设计**：
> 1. 默认情况下，写入生产 `cosmetic_data.json` 会弹出交互式 `y/n` 确认提示；
> 2. 供脚本/Agent 自动化调用时，需显式携带 `--confirm` 标志方可执行写入；
> 3. 每次写入前，会自动将当前生产文件备份至 `assets/cosmetic/json/archive/cosmetic_data.bak.<时间戳>.json`；
> 4. 支持 `--preview-only` 模式，仅更新 `ui/output/cosmetic_data.preview.json`，绝对不触碰生产文件。

```bash
# 预演模式（仅更新 UI 预览 JSON，安全零风险）
uv run python . sync -g "G:\GGames\FeverApps\sky" --preview-only

# 生产同步（带安全确认）
uv run python . sync -g "G:\GGames\FeverApps\sky"

# 生产同步（免交互直接确认，适合 Agent / CI）
uv run python . sync -g "G:\GGames\FeverApps\sky" --confirm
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

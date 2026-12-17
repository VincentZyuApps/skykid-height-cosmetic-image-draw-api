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

<a id="webui"></a>
### 本机装扮校对台 (`webui`)

在仓库根目录执行 `uv run python -m cli webui --open`。在 `cli/` 目录中使用以下命令。

```bash
uv run python . webui --open
uv run python . webui --port 0
```

- 默认仅监听 `127.0.0.1:60705`，不带 `--open` 时只打印地址。端口占用时可用 `--port 0` 自动选端口。无需配置出图服务或安装 GUI，不要把此开发工具对外转发。
- 校对台直接使用仓库中的霞鹜文楷等宽字体（LXGW WenKai Mono），无需安装或联网。浏览器可在本机缓存一天，加载期间或字体缺失时使用系统字体。公网出图服务不提供字体下载。
- 顶栏可切换跟随系统、白天、黑夜，默认跟随系统。输入名称、ID 或字段内容即可搜索。按部位、`source_type`、具体季节或活动以及客户端原始 `season` 组合筛选。已知别名按来源键表归组，显示前缀和原始字段始终可在详情中查看。
- 「具体来源」按季节、活动、常驻、独立联动、其他分组，组标题显示该类在全库的装扮数。选择「其他」下的「归属未定」即可筛出 `source_type=other`。要查客户端没有填 `season` 的记录，可另选「空 season」。
- 点选装扮查看缩略图和整条 JSON，填写建议整名和可选备注。按 `Ctrl+Enter` 保存，`↑`、`↓` 切换记录，`/` 聚焦搜索。可在「已建议」中修改或撤回。点击「复制给 Agent」可复制文件位置与核对说明，不会自动发送。
- 建议只保存在仓库的 `tmp/cosmetic-review/suggestions.json`，首次保存后生成，Git 忽略。以 `slot` 和 `id` 定位，记录 `old_name_cn`、`new_name_cn`、`internal_name`、`note`、`updated_at`。不要把建议文件当成正式库导入。多人或多标签页同时编辑时，若建议或正式库已变化，先复制输入，刷新后再核对。
- 右上角电源按钮或终端 `Ctrl+C` 结束本机校对服务。已保存建议可跨重启读取。该工具不会更改正式 JSON、图标、GUI 草稿或线上服务。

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

0.3.0-beta.2 的 `diff` 和 `sync` 共用候选生成逻辑。补全内部名时保留手工中文名及非空元数据。新增条目保留原始 `season`，生成十字段记录。来源未定使用 `other`，旧十字段记录中的空类别在候选中转为 `other`，报告的 `normalized_sources` 列出对应部位和 ID。使用旧版正式库时请先阅读[一次性迁移说明](../scripts/20261218/README.md)。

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

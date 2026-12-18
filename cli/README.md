# Sky Cosmetic CLI 工具集

用于在光遇客户端更新后，自动扫描客户端资产（Steam / 网易国服）、计算装扮 ID、比对差量、推导本地化中文名，并安全同步合并至生产 JSON 的独立命令行工具。

---

## 快速使用

依赖由仓库根的 `pyproject.toml` + `uv.lock` 统一管理，先在根目录执行一次 `uv sync`，随后进入 `cli/` 目录运行：

```bash
cd cli
uv run python . --help
```

六个命令为 `start-webui`、`scan-assets`、`diff-outfits`、`sync-outfits`、`audit-outfits` 和 `clean-icons`。旧脚本仍可用 `webui`、`scan`、`diff`、`sync` 四个兼容别名。

以下示例均在 `cli/` 目录内执行。在仓库根目录可改用等价写法 `uv run python -m cli <subcommand>`。`--json`、图标目录和独立候选文件等默认路径锚定仓库根，不受当前目录影响。

## 只读检查

```bash
uv run python . audit-outfits
uv run python . audit-outfits -g "游戏目录" -o ../tmp/audit.json
```

默认检查正式映射、跨部位重复、缺图、多图和无对应记录的图片。指定客户端后还会列出候选、同部位未匹配与元数据差异。报告只写入新文件，校对台「差量与来源」可直接查看相同的检查结果和来源分组。来源组放在 `assets/cosmetic/json/sources.json`，`type` 表示归属类别，`display_cn` 是统一显示名，`keywords_cn` 收录中文关键词，`keys` 列出精确的客户端原始键。

<a id="webui"></a>
### 本机装扮校对台 (`start-webui`)

在仓库根目录执行 `uv run python -m cli start-webui --open`。在 `cli/` 目录中使用以下命令。

```bash
uv run python . start-webui --open
uv run python . start-webui -g "path/to/Sky" --open
uv run python . start-webui --port 0
```

- 通过 `-g` 或环境变量 `SKY_GAME_DIR` 选择游戏目录。校对台在启动时读取一次 `OutfitDefs.json`。更新客户端后重启校对台即可刷新。未指定目录时仍可查看正式库、图标和改名建议。
- 用搜索框旁的「数据检查」筛选缺失内部名、可恢复、来源待确认、部位冲突、季节与归属不一致或客户端未匹配的记录。展开详情里的对照栏可查看字段差异。来源建议由本地规则推导，保留原始 `season`。分类不一致的结果供复核，包含已手动确认的例外。
- 默认仅监听 `127.0.0.1:60705`，不带 `--open` 时只打印地址。端口占用时可用 `--port 0` 自动选端口。无需配置出图服务或安装 GUI，不要把此开发工具对外转发。
- 校对台直接使用仓库中的霞鹜文楷等宽字体（LXGW WenKai Mono），无需安装或联网。浏览器可在本机缓存一天，加载期间或字体缺失时使用系统字体。公网出图服务不提供字体下载。
- 顶栏可切换跟随系统、白天、黑夜，默认跟随系统。输入名称、ID 或字段内容即可搜索。按部位、`source_type`、具体季节或活动以及客户端原始 `season` 组合筛选。已知别名按来源键表归组，显示前缀和原始字段始终可在详情中查看。
- 「具体来源」按季节、活动、常驻、独立联动、其他分组，组标题显示该类在全库的装扮数。选择「其他」下的「归属未定」即可筛出 `source_type=other`。要查客户端没有填 `season` 的记录，可另选「空 season」。
- 点选装扮查看缩略图和整条 JSON，填写建议整名和可选备注。按 `Ctrl+Enter` 保存，`↑`、`↓` 切换记录，`/` 聚焦搜索。可在「已建议」中修改或撤回。点击「复制给 Agent」可复制文件位置与核对说明，不会自动发送。
- 建议只保存在仓库的 `tmp/cosmetic-review/suggestions.json`，首次保存后生成，Git 忽略。以 `slot` 和 `id` 定位，记录 `old_name_cn`、`new_name_cn`、`internal_name`、`note`、`updated_at`。不要把建议文件当成正式库导入。多人或多标签页同时编辑时，若建议或正式库已变化，先复制输入，刷新后再核对。
- 右上角电源按钮或终端 `Ctrl+C` 结束本机校对服务。已保存建议可跨重启读取。该工具不会更改正式 JSON、图标、GUI 草稿或线上服务。

### 1. 扫描客户端资产 (`scan-assets`)

自动识别 Steam 国际服或网易国服客户端，统计 `OutfitDefs`、`PlaceableDefs`、`NpcDefs` 及 `Localizable.strings` 数量：

```bash
# 扫描网易国服客户端
uv run python . scan-assets -g "G:\GGames\FeverApps\sky"

# 扫描 Steam 国际服客户端
uv run python . scan-assets -g "G:\GGames\Steam\steamapps\common\Sky Children of the Light"
```

### 2. 差量分析与中文名推导 (`diff-outfits`)

按部位和 FNV-1a ID 对比客户端与正式库。报告包含 `recovered`、`new_items`、`slot_conflicts`、`source_suggestions`（归属建议）和 `source_changes`（实际候选变化）。如果已有 ID 仅在其他部位出现，保留原记录，把新候选列入冲突报告，留待人工核对。导出路径必须为新文件。

```bash
uv run python . diff-outfits -g "G:\GGames\FeverApps\sky" -o diff_report.json
```

### 3. 安全同步与合并 (`sync-outfits`)

`diff-outfits` 和 `sync-outfits` 共用候选生成逻辑。补全内部名时保留手工中文名及非空元数据。新增条目保留原始 `season`，生成十字段记录。来源未定使用 `other`，旧十字段记录中的空类别在候选中转为 `other`，报告的 `normalized_sources` 列出对应部位和 ID。使用旧版正式库时请先阅读[一次性迁移说明](../scripts/20261218/README.md)。

- 两个命令都支持 `--existing-only` 和 `--apply-sources`。前者排除新增装扮。后者采纳本次补回内部名时生成的显示前缀，并给同内部名、同季节且存在已核实原部位的历史重复项补归属。默认仅在恢复内部名时补充能确定的归属类别，保留现有整名。
- 默认只打印差异，无交互写入。加 `--preview-only` 会在仓库 `tmp/sync/` 下生成带时间戳的候选，指定 `-o` 时写到指定新文件。不会覆盖 GUI 草稿。
- `--confirm` 与预览或指定输出互斥。确认时会重新扫描客户端，扫描前后请保持输入不变。Agent 需先展示差异，获得明确许可后方可写入。
- 写入前按字节备份到 `assets/cosmetic/json/archive/cosmetic.bak.<时间戳>.json`，检查文件是否被其他程序改动，再原子替换。

```bash
# 只读检查
uv run python . sync-outfits -g "path/to/Sky"

# 单独导出预览
uv run python . sync-outfits -g "path/to/Sky" --preview-only

# 只修复现有条目，预览归属变化，不追加新装扮
uv run python . sync-outfits -g "path/to/Sky" --existing-only --apply-sources -o ../tmp/reviewed.json

# 人工核对后，使用完全相同的选项。与预览文件有任何字节差异则停止写入
uv run python . sync-outfits -g "path/to/Sky" --existing-only --apply-sources --expect-preview ../tmp/reviewed.json --confirm
```

---

### 4. 图标库清理 (`clean-icons`)

仅清理 `assets/cosmetic/image` 中同部位同 ID、有正式图且字节全部相同的冗余【待标】图片，并与生产 JSON 对齐命名：

```bash
# 演练：只统计待清理项，不删除任何文件
uv run python . clean-icons --dry-run

# 确认无误后再实际执行
uv run python . clean-icons
```

---

## 项目架构

- `core/providers/`:
  - `base.py`: 抽象资产读取器
  - `steam.py`: Steam 国际服文件夹资产提供者
  - `netease.py`: 网易国服 `pak/*.pak`（zipfile 句柄透明读取）资产提供者
- `cli/commands/`:
  - `scan.py`: 资产探索与统计
  - `diff.py`: 差量对比、FNV-1a 计算、中文名推导
  - `sync.py`: 安全合并与自动备份
- `core/client.py` 提供通用的 FNV-1a 与客户端装扮索引。
- `core/localization.py` 和 `core/paths.py` 提供富文本清洗、Apple Strings 解析和仓库路径定位。

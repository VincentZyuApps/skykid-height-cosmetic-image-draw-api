---
name: sky-netease-cbg-cosmetic-enricher
description: 主要用网易藏宝阁公开配置按 internal_name 核对光遇装扮中文名、别名、季节、分类和图标。也可检索配置已收录的游戏资料和图片线索。
---

# Sky NetEase CBG Cosmetic Enricher

通用调研可先用 `--search` 按中文词检索本地配置，核对季节、分类和图标线索。配置没有地图风景图库，需要实景图时转查 BWIKI 或 Fandom。内部图标文件名仍只供本地核对。

查询通用资料时列出来源、场景和待核实之处。下文的装扮命名和输出要求仅适用于装扮查证。

本 Skill 旨在协助 Agent 和开发者利用网易藏宝阁《光·遇》交易站的前端配置，为客户端解包中尚未确定中文译名（显示为 `【待标】` 或只有 `internal_name`）的装扮补充高置信度中文名、别名、季节、部位分类和图标文件名。

数据源为网易藏宝阁公开配置：
`https://cbg-sky.res.netease.com/js/game_auto_config.js`

为减少对网易服务器的重复请求，抓取到的配置已持久化在 Skill 目录内并随 Git 版本管理：
`skills/sky-netease-cbg-cosmetic-enricher/resources/game_auto_config.js`

日常查询直接读取本地文件，不发起网络请求；只有在明确需要同步最新配置时，才运行更新脚本覆盖该文件。

---

## 核心能力与工具链

位于 `skills/sky-netease-cbg-cosmetic-enricher/scripts/`：

- `cbg_crawler.py`：下载并解析 `game_auto_config.js`（`var CBG_GAME_CONFIG={...}`）。支持默认读取本地资源、`--update` 下载更新并写回 `resources/game_auto_config.js`，支持本机代理 `http://127.0.0.1:7890` 与直连回退。
- `cbg_matcher.py`：按 `internal_name` 精确查询或按关键词搜索，汇总中文名与别名，并关联季节、标签、IAP 时间与图标文件名。

### 常用命令

在仓库根目录执行：

```bash
# 按内部 ID 精确查询（默认读取本地 resources/game_auto_config.js）
uv run python skills/sky-netease-cbg-cosmetic-enricher/scripts/cbg_matcher.py CharSkyKid_Body_AP08BaggyPants_01

# 按中文名或 ID 片段搜索
uv run python skills/sky-netease-cbg-cosmetic-enricher/scripts/cbg_matcher.py --search 武士裤

# 输出 JSON，便于脚本或批量处理
uv run python skills/sky-netease-cbg-cosmetic-enricher/scripts/cbg_matcher.py --json CharSkyKid_Body_AP08BaggyPants_01

# 查看本地配置概览
uv run python skills/sky-netease-cbg-cosmetic-enricher/scripts/cbg_matcher.py --stats

# 仅当需要同步网易最新配置时更新本地持久化文件
uv run python skills/sky-netease-cbg-cosmetic-enricher/scripts/cbg_matcher.py --update
```

也可以单独使用爬虫脚本：

```bash
# 读取/解析本地配置并打印各字段数量
uv run python skills/sky-netease-cbg-cosmetic-enricher/scripts/cbg_crawler.py

# 从藏宝阁 URL 更新本地 resources/game_auto_config.js
uv run python skills/sky-netease-cbg-cosmetic-enricher/scripts/cbg_crawler.py --update
```

---

## 触发时机 (Trigger Scenarios)

当遇到以下场景时，主动唤醒并运用此 Skill：

1. 客户端更新后，在 `OutfitDefs.json` 发现全新的装扮条目，但 `Localizable.strings` 中未找到直接对应；
2. 用户或开发流程需要完善 `assets/cosmetic/json/cosmetic.json` 中标记为 `【待标】` 的装扮名称；
3. 需要核对某件装扮在国服交易站中的中文名、别名、所属季节、部位分类或图标文件名；
4. 需要批量检查缺失装扮名清单（如 `docs/dev/20261127.藏宝阁缺失装扮名清单/`）中哪些条目已被藏宝阁配置补充。

---

## 数据来源与命名规则

`game_auto_config.js` 中与装扮相关的主要字段：

- `outfit_from_cbg`：`id -> { names: [中文别名...] }`，最主要的别名来源，可能包含多个按习惯叫法排列的名称。
- `outfit_config` / `outfits`：提供 `tag`、`sub_tag`、`season`。
- `seasons`：`season_xx -> 中文季节名`，用于补充季节显示。
- `filters`：提供 `name_str` 中文名（可能带季节前缀，如 `音韵季白鸟发型`）以及 `highlight_group`。
- `valuable_appearance_from_cbg`：提供高价值/热门装扮中文名。
- `hot_appearance_from_cbg`：提供热门装扮中文名。
- `display_content`：`id -> PNG 文件名`，仅提供图标文件名，不提供中文名。
- `iaps`：`id -> time`，提供 IAP 上架时间信息。
- `highlight_group_list`：活动分组及成员 ID，可作低优先级分组线索。

建议的命名优先级：

1. 国服客户端 `Localizable.strings` 明确存在的官方定名；
2. 藏宝阁配置中的直接中文名（`outfit_from_cbg.names`、`valuable_appearance_from_cbg`、`hot_appearance_from_cbg`、`filters.name_str`）；
3. 多个英文/中文别名并存时，优先选择与国服客户端文案风格一致、玩家通用的短名，同时保留其余别名备查；
4. 藏宝阁配置没有任何名称来源时，再使用 `skills/sky-fandom-wiki-cosmetic-enricher` 依据赛季、先祖与视觉特征推导。

注意事项：

- 藏宝阁并非全覆盖：部分 ID 只有 `display_content` 图标或分类信息，没有任何中文名来源；此时应明确标记“藏宝阁无中文名”，不要凭空补名。
- `filters.name_str` 与 `outfit_from_cbg.names` 可能互相冲突或互为别名，输出时要保留来源字段与全部候选名。
- `display_content` 的图标文件名属于内部映射线索，不要写入公开文档、公开 API 或截图。

---

## 输出要求与安全约束

- 每次推荐名称必须附带：推荐中文名、全部候选别名、置信度（如 95%）、来源字段（如 `outfit_from_cbg.names`）、所属季节、`tag` / `sub_tag` 以及图标文件名。
- 无法匹配或藏宝阁无中文名时，明确输出“未找到”或“无名称来源”，并说明还可以继续用 Fandom Wiki 数据推导。
- **不得自动写入生产映射**：本 Skill 只负责查询与生成建议。修改 `assets/cosmetic/json/cosmetic.json` 前必须遵守仓库 `AGENTS.md`，先展示 diff 并等待用户明确同意，且通过带自动备份的 `cli sync --confirm` 流程写入。

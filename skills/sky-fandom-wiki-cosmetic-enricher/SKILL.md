---
name: sky-fandom-wiki-cosmetic-enricher
description: 爬取光遇 Fandom Wiki 资讯与攻略，提取先祖背景、物品英文名、兑换树及国服官方定名，辅助确定待标装扮的中文名称
---

# Sky Fandom Wiki Cosmetic Enricher

本 Skill 旨在协助 Agent 和开发者处理光遇游戏新客户端解包中尚未确定中文译名（显示为 `【待标】` 或只有 `internal_name`）的装扮。
通过抓取全球权威资料库 **Sky: Children of the Light Fandom Wiki**，提取物品背景、所属先祖（Spirit）、活动归属与实机描述，推导符合光遇国服官方命名规约的中文名称。

---

## 核心能力与工具链

位于 `skills/sky-fandom-wiki-cosmetic-enricher/scripts/`：
- `wiki_crawler.py`: 通过 Fandom MediaWiki API (`api.php`) 抓取分类或页面数据，支持 HTTP 代理与本地 JSON 缓存。
- `wiki_matcher.py`: 根据装备 `internal_name` 中的代码（如 `AP31`、`Sunlight`、`Mischief`）自动对齐所属赛季/节日与对应 Wiki 链接。

---

## 触发时机 (Trigger Scenarios)

当遇到以下场景时，主动唤醒并运用此 Skill：
1. 客户端更新后，在 `OutfitDefs.json` 发现全新的装扮条目，但 `Localizable.strings` 本地化文件中未找到直接对应；
2. 用户或开发流程需要完善 `assets/cosmetic/json/cosmetic_data.json` 中标记为 `【待标】` 的装扮名称；
3. 需要查证某件装扮的英文原名、所属先祖兑换树节点或国际服礼包定价。

---

## 命名推导规则与 Prompt 指引

在推导推荐中文名时，必须遵循以下标准：

1. **命名层级规范**：
   - **最高优先级**：国服客户端 `Localizable.strings` 明确存在的官方定名。
   - **次优先级**：【所属赛季/节日】+【先祖特征/视觉核心】+【部位标准词】。
     - 例：`CharSkyKid_Wing_AP31Starry` 属于梵高联名画境季，视觉为星夜星空，部位为斗篷 -> **画境季星夜斗篷**。
     - 例：`CharSkyKid_Hair_SunlightSurfer` 属于夏之日冲浪主题，部位为发型 -> **夏之日冲浪短发**。
2. **部位标准词对照**：
   - `wing` -> 斗篷
   - `hair` -> 发型
   - `hat` -> 帽子/发饰
   - `horn` -> 头饰/角
   - `mask` -> 面具
   - `neck` -> 项链/领结/围巾/尾巴
   - `prop` -> 道具/雨伞/乐器/桌子/背饰
   - `body` -> 长袍/连体裤/礼裙/套装
   - `feet` -> 鞋子/木鞋/脚蹼
   - `face` -> 面饰/眼镜/护目镜
3. **输出要求**：
   - 每次推荐名称必须附带：推荐中文名、置信度（如 90%）、所属赛季/活动、推荐依据（Wiki 页面链接与先祖）。

---
name: sky-biligame-wiki-cosmetic-enricher
description: 主要用光遇中文 BWIKI 的图鉴、先祖、兑换树和公告核对装扮名称、别名和归属。也适合检索地图地标、场景、生物、活动和图片参考。
---

# 光遇 BWIKI 装扮查证

从仓库根目录运行 `scripts/lookup.py`（下例给出完整相对路径）。各模式只读，输出 JSON，不更新正式库或本地缓存。网络模式仅向光遇 BWIKI 发送查询词或页名。不要上传客户端文件。

通用调研可以先用 `--search` 定位地标，再用 `--page 云野 雨林 --match 钟塔 水母` 查页面和重定向。需要图片时打开返回的页面核对图注、拍摄区域和版本。`--gallery` 专查装扮模板。

查询通用资料时列出来源、场景和待核实之处。下文的装扮命名和输出要求仅适用于装扮查证。

## 先核对装扮身份

```bash
uv run python skills/sky-biligame-wiki-cosmetic-enricher/scripts/lookup.py --item mask:3332990455 wing:3789929787
uv run python skills/sky-biligame-wiki-cosmetic-enricher/scripts/lookup.py --item hair:1794435961 hat:2392703269 --game-dir "游戏目录" --match nintendo_pack sony_flowerflow
```

- 用完整的 `slot:id` 批量核对。加 `--game-dir` 后按客户端 `OutfitDefs.type` 判断主部位，查看 `client_slots` 和 `client_match`。内部名中的 Mask、Horn 未必分别对应 mask、horn。若不匹配，列出同 ID 的正确部位，单列为冲突。
- `npc_matches` 表示实际引用该部位和 ID 的 NPC。即使穿戴栏中真的存在跨部位 ID，也不能证明有第二件可兑换的装扮。用同一 NPC 穿着的其他物件辅助核对礼包。员工 NPC、衣柜标记和图标均不能证明上架。
- 用 `source_hint` 对照原始 season 和年份。空值时从礼包、NPC、模型寻找关键词。用 `--match` 查本地化键或正文，留意礼包描述里多个不同物品。高重名时结合 `traits` 中的护盾属性或 `placeable` 的摆件类别区分款式。

## 找中文证据

```bash
uv run python skills/sky-biligame-wiki-cosmetic-enricher/scripts/lookup.py --search 冬日邮差 --limit 5
uv run python skills/sky-biligame-wiki-cosmetic-enricher/scripts/lookup.py --page 2026年宴会节 "在光遇，把冬天过成童话 宴会节更新内容公告" --match 盛装 花环颈饰
uv run python skills/sky-biligame-wiki-cosmetic-enricher/scripts/lookup.py --page 珍珠季 角力水手 炫耀商人 文雀装扮礼包
uv run python skills/sky-biligame-wiki-cosmetic-enricher/scripts/lookup.py --gallery 文雀 林克 霞谷长老 大耳狗
```

- 搜索先用中文短词。活动总页可能还停在上一年，优先查具体年份及其「详细公告」。`--page` 一次读 1–20 个标题，按返回的 title、revision 和 redirects 对照。字段来自源码中的常见模板，`exchanges` 仅提取明确写出物品和价格的节点。用 `--match` 查看匹配行。遇到「原文地址」时打开原始公告核实出处和措辞。
- 图鉴总页引用五个模板。用 `--gallery` 一次搜服装、面具、发型、斗篷、背饰。查看部位、标签、关联页和 CN / INT 标记。空地区仅表示未标注。标签有时只写先祖名或礼包名。图鉴的面饰、颈饰归在面具模板，发饰和耳饰在发型模板。
- `hidden_notes_only` 是隐藏的编辑注释，可能含占位、疑问或废案，只用于下一步检索。搜索摘要、空结果、未展开模板和缺页都不能证明物品未实装。遇到 HTTP 567、非 JSON 或限流先暂停，稍后再查或直接阅读页面。连接异常时可临时指定 HTTPS_PROXY。
- 如有需要，用相邻的 `sky-netease-cbg-cosmetic-enricher` 按完整内部名核对中文别名，用 `sky-fandom-wiki-cosmetic-enricher` 交叉验证英文款式、来源和兑换方式。以客户端原始季节键校正旧 AP 编号推断，区分套装部件、独立物品和限时变身。

## 给出可复核的结论

每条列出部位与 ID、建议中文名或保留待标、别名、归属、置信度、证据链接和待确认点。将公告或客户端直接点名、跨资料推定、外观拟名分开。礼包名不能冒充单品原名，Wiki 用语不能直接标成官方名。建议显示名时拆开来源前缀与本体，避免重复。遇到用户手写名时保留原文并另列建议。正式写入另按仓库 AGENTS.md 的确认和备份流程处理。

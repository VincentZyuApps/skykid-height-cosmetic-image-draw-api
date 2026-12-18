# 装扮映射迁移

## 0.3.0-beta.9

普通部署直接更新代码与资源，并重启服务。正式文件改为 `assets/cosmetic/json/cosmetic.json`，公开 URL 不变。来源分组位于 [sources.json](../../assets/cosmetic/json/sources.json)。这版不再加载旧名和选图例外文件。

本批在 beta.3 的基础上按部位、ID 和内部名交叉核对两个客户端。只纳入双方关键字段一致、可穿戴且已从图集提取出 PNG 的 50 件，中文名暂用「【待标】」。删除 369 组同部位同 ID 中字节相同的 673 份副本，保留 39 组不同图。

在包含 `6418395` 历史的 beta.9 副本中，运行以下命令可复核原有记录、34 个指定名称、50 个新增项及去重后的图标。脚本从已审核的版本提取差异，在内存重放并验证结果。不传 `--output` 时完全只读，传入时仅允许新建输出目录。

```bash
uv run python scripts/20261218/migrate_beta9.py --output tmp/replay-beta9
```

输出包含 `cosmetic.json` 和 `diff.json`。自建库有修改时先比较差异，不要直接覆盖。回退需一起恢复代码、JSON 和图片，保留自有配置与草稿后重启。原迁移的字节备份和去重压缩包只保留在执行机器的忽略目录。

## 0.3.0-beta.1 至 beta.3（历史记录）

以下命令和规则均以 [6418395 版本](https://github.com/VincentZyuApps/skykid-height-cosmetic-image-draw-api/tree/6418395/scripts/20261218) 的独立副本为准，[旧脚本](https://github.com/VincentZyuApps/skykid-height-cosmetic-image-draw-api/blob/6418395/scripts/20261218/migrate_cosmetic_030.py) 依赖当时的运行时和图片，仅保留在对应的 Git 历史中。


> 此文记录历史迁移。0.3.0-beta.3 在 `359925b` 基础上用 [sync-outfits](../../cli/README.md) 的 `--existing-only --apply-sources` 校对了 304 条现有记录。251 条补全元数据，137 条更新显示前缀，20 条跨部位重复项仅继承归属，统计存在重叠。34 条指定名称按当时的正式库保留，其中柔软爱心抱枕已在 e13398b 增加「爱之日」来源。目前有 290 条 `other`。七字段重放仍对应历史版本，不能用其结果覆盖当前正式库。

仓库已经包含本批迁移结果。正常部署只需更新完整仓库并重启服务，沿用现有配置和启动命令。服务进程缓存名称、选图和缩略图，重启前可能同时看到新 JSON 和旧查询结果。单文件 JSON 的 HTTP 缓存时间为 300 秒。

![分色来源、空槽和同名奖杯的实际出图](../../docs/images/preview/server/0.3.0-sources.jpg)

## 字段和数据

仍按部位分组，唯一键为 `(部位, id)`。本批保留原顺序、10 个部位、1,624 条记录、1,604 个不同 ID。832 条整名变更，792 条整名不变。保留 179 条待标和 134 条原有缺图。414 条来源归属未定，和待标、缺图有重叠。

| 字段 | 写入规则 |
| --- | --- |
| `id` | 保留部位内的原数值。同一 ID 可能用于多个部位。 |
| `name_cn` | 只读，由来源前缀和本体直接拼接。Koishi 继续读取这个完整名称。 |
| `name_cn_source` | 可编辑的显示前缀。无前缀时留空。 |
| `name_cn_self` | 可编辑的本体。无可靠名称时填 `【待标】` 并清空前缀。 |
| `name_en_camel` | 取代 `name_en`。从 `internal_name` 删除所有下划线，保留大小写和数字。无内部名时留空。 |
| `internal_name`、`icon`、`mesh`、`season` | 保留客户端原值，包括空串和 `test`。 |
| `source_type` | `season` 季节、`event` 活动、`permanent` 常驻、`collab` 独立联动、`other` 其他（归属未定）。未定时前缀为空，归属已知时也可以隐藏前缀。 |

例如 `body/3114889986` 的原名为「紧身棉裤」，本批前缀为「音韵季」，本体为「紧身棉裤」，整名为「音韵季紧身棉裤」。旧库的 1,325 个非空英文标识全部可重建，另补全 46 个，剩余 253 个为空。新库不写 `name_en`。兼容旧数据的 Python 读取方式为 `row.get("name_en_camel", row.get("name_en", ""))`。

- [来源键表](https://github.com/VincentZyuApps/skykid-height-cosmetic-image-draw-api/blob/6418395/cosmetic_core/sources.json) 按精确键提议来源。[单条决定](./reviewed_changes.json) 用 `部位:ID` 定位，依次保存原名、类别、前缀和本体。单条决定优先于通用规则。
- [指定名称](./pinned_names.json) 核验原表指纹对应的 34 条原文、原名与内部名，含 23 件奖杯。相同后缀原样保留。[复核理由](./review_notes.json) 会写入审计报告。
- [旧查询例外](https://github.com/VincentZyuApps/skykid-height-cosmetic-image-draw-api/blob/6418395/cosmetic_core/legacy_lookup.json) 和[选图偏好](https://github.com/VincentZyuApps/skykid-height-cosmetic-image-draw-api/blob/6418395/cosmetic_core/icon_preferences.json) 保留历史命中。旧钢琴标识 `CharSkyKidPropAP23PlaceablePianoUpright` 仍指向 `2374525542`。奥利奥背包旧名仍指向 `2013620199`，另一件请传 `1196366474`。
- 新本体名仅在部位内唯一且无冲突时参与查找。11 组同名奖杯有相同的图片字节和文字分段，允许按整名绘制，不据此选择某个 ID。对同名不同图的款式请传 ID。

## 在独立副本上重放

七字段基线重放保留 beta.1 当时的名称，使用当前的五种来源类别。后续校对给「柔软爱心抱枕」加了「爱之日」前缀，并把 7 件「大耳狗」装扮的前缀改为「三丽鸥大耳狗」。这些修改保存在正式映射中。

七字段旧库只接受 `8e19d92` 的指定基线。对十字段库重跑时只将空串 `source_type` 转为 `other`，保留名称、原始季节、其他手工校对和扩展字段。正式库已有 414 条这样更新过的记录，无需重复执行。混用新旧字段、重复 ID、自定义英文值或偏离基线的七字段数据需要先核对。不要用日常 `cli sync` 代替这次迁移。

在仓库根目录用下列命令准备一个新的副本。需要本地已有旧提交。若要改用指定文件，各步骤须传入同一个 `--json`。省略该参数会指向正式库。

```bash
uv run python -c "import pathlib,subprocess; d=pathlib.Path('tmp/replay-030'); d.mkdir(parents=True); (d/'map.json').write_bytes(subprocess.check_output(['git','show','8e19d92:assets/cosmetic/json/cosmetic_data.json']))"
uv run python scripts/20261218/migrate_cosmetic_030.py preview --json tmp/replay-030/map.json --manifest tmp/replay-030/check/manifest.json
uv run python scripts/20261218/migrate_cosmetic_030.py verify --json tmp/replay-030/map.json --manifest tmp/replay-030/check/manifest.json
```

`preview` 要求新的输出文件。它生成 `candidate.json`、`audit.json` 和 `manifest.json`。检查报告的整名差异、复核理由、重名、扩展字段、缺图和旧查询映射。迁移会比对旧服务的 5,588 个查询和 1,624 条选图快照。候选、报告、输入、规则或图标变化都会阻止应用。

确认预览后再在同一副本上执行写入。正式库写入前需要报告差异、获得明确许可并暂停其他写入。

```bash
uv run python scripts/20261218/migrate_cosmetic_030.py apply --json tmp/replay-030/map.json --manifest tmp/replay-030/check/manifest.json --confirm
```

脚本先在目标同级 `archive/` 写入字节备份并校验，再写入回滚清单，最后回读临时文件并原子替换目标。正式库的备份名为 `assets/cosmetic/json/archive/cosmetic_data.bak.<时间戳>.json`。从七字段基线重放得到的规范化十字段 SHA-256 为 `8ad44d577175abed8eaec8691e4f13b8f33bc359d6fdb9505a0733baf26ec2a7`，后续校对会改变正式库的指纹。

## 回滚

将下方清单路径换成 `apply` 输出的实际回滚清单。该清单位于备份旁边，与预览清单用途不同。

```bash
uv run python scripts/20261218/migrate_cosmetic_030.py rollback --json tmp/replay-030/map.json --manifest tmp/replay-030/archive/map.bak.TIMESTAMP.manifest.json --confirm
```

回滚前再次备份现状。若迁移之后又有编辑、备份受损或反向核对失败，脚本会中止。脚本只恢复指定 JSON。部署机如果通过 Git 获取整批更新，回退时应一起恢复对应的代码、索引和映射，保留本地配置，重启服务并复查出图、缩略图和批量解析。不要用旧 GUI 保存新版 JSON。

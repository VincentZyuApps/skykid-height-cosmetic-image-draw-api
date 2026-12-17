# 0.3.0-beta.1 装扮映射迁移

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
| `source_type` | `season` 季节、`event` 活动、`permanent` 常驻、`collab` 独立联动。未确定用空串。归属已知时也可以隐藏前缀。 |

例如 `body/3114889986` 的原名为「紧身棉裤」，本批前缀为「音韵季」，本体为「紧身棉裤」，整名为「音韵季紧身棉裤」。旧库的 1,325 个非空英文标识全部可重建，另补全 46 个，剩余 253 个为空。新库不写 `name_en`。兼容旧数据的 Python 读取方式为 `row.get("name_en_camel", row.get("name_en", ""))`。

- [来源键表](../../cosmetic_core/sources.json) 按精确键提议来源。[单条决定](./reviewed_changes.json) 用 `部位:ID` 定位，依次保存原名、类别、前缀和本体。单条决定优先于通用规则。
- [指定名称](./pinned_names.json) 核验原表指纹对应的 34 条原文、原名与内部名，含 23 件奖杯。相同后缀原样保留。[复核理由](./review_notes.json) 会写入审计报告。
- [旧查询例外](../../cosmetic_core/legacy_lookup.json) 和[选图偏好](../../cosmetic_core/icon_preferences.json) 保留历史命中。旧钢琴标识 `CharSkyKidPropAP23PlaceablePianoUpright` 仍指向 `2374525542`。奥利奥背包旧名仍指向 `2013620199`，另一件请传 `1196366474`。
- 新本体名仅在部位内唯一且无冲突时参与查找。11 组同名奖杯有相同的图片字节和文字分段，允许按整名绘制，不据此选择某个 ID。对同名不同图的款式请传 ID。

## 在独立副本上重放

这里重放的是 beta.1 的历史快照。后续校对给「柔软爱心抱枕」加了「爱之日」前缀，并把 7 件「大耳狗」装扮的前缀改为「三丽鸥大耳狗」。这些修改保存在正式映射中。对新版映射重跑校验会保留这些修改，从旧基线重放则会得到当时的名称。

脚本只处理 `8e19d92` 的指定基线。已迁移的数据仅校验，重新预览应为零改名。其他旧库、混用新旧字段、重复 ID、自定义英文值或偏离基线的数据需要先核对。扩展字段会保留并列入报告。不要用日常 `cli sync` 代替这次迁移。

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

脚本先在目标同级 `archive/` 写入字节备份并校验，再写入回滚清单，最后回读临时文件并原子替换目标。正式库的备份名为 `assets/cosmetic/json/archive/cosmetic_data.bak.<时间戳>.json`。新库规范化十字段 SHA-256 为 `f5ccf76a68dd88353f9df220fb715d72a9c0769a5ce59625c86fba77dfebe18c`。

## 回滚

将下方清单路径换成 `apply` 输出的实际回滚清单。该清单位于备份旁边，与预览清单用途不同。

```bash
uv run python scripts/20261218/migrate_cosmetic_030.py rollback --json tmp/replay-030/map.json --manifest tmp/replay-030/archive/map.bak.TIMESTAMP.manifest.json --confirm
```

回滚前再次备份现状。若迁移之后又有编辑、备份受损或反向核对失败，脚本会中止。脚本只恢复指定 JSON。部署机如果通过 Git 获取整批更新，回退时应一起恢复对应的代码、索引和映射，保留本地配置，重启服务并复查出图、缩略图和批量解析。不要用旧 GUI 保存新版 JSON。

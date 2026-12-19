---
name: sky-cosmetic-review-report
description: 整理光遇装扮中文名、待标物品、跨部位引用或提交差异，按部位和 ID 生成带霞鹜文楷的单文件离线 HTML 及带固定版本图标的 GitHub Release Markdown。用于在 Codex Desktop、浏览器或 GitHub 复核和分享装扮报告。
---

# 光遇装扮校对报告

从出图后端仓库根目录运行。脚本只读 Git 快照，默认取 HEAD，未提交的改名不会自动出现。要展示尚未写入的名称，用校对清单的 `proposal`。生成报告无需修改正式库、启动 Web 服务或创建 Release。

## 选择数据

用 `uv run --no-project` 运行脚本。字体裁剪和缩图依赖写在脚本头部，不进入 FastAPI 环境。以下示例为 PowerShell，输出父目录可换成当前任务的交付目录。

```powershell
$report = 'skills/sky-cosmetic-review-report/scripts/report.py'
$out = Join-Path (Split-Path $env:TEMP -Parent) 'codex/skykid-height-cosmetic-image-draw-api'
uv run --no-project $report --pending --with-icons --out $out
uv run --no-project $report --since 8ce2e6d --out $out
uv run --no-project $report --review scripts/20261219/beta11-review.json --out $out
uv run --no-project $report --review scripts/20261219/history/beta3-review.json --ref 6418395 --fields --snapshot-time --verify-body --out $out
```

- `--pending` 取所有待标，`--with-icons` 仅保留有图标文件的条目。WIP 和空集图也可能有文件。用户要排除它们时，先核对缩略图再组织清单。
- `--since` 默认比较新增与显示名变化。加 `--fields` 可包含仅有字段变化的记录，展开查看新旧值。缺字段和空字符串分别显示为「无此字段」和 `""`。已删除的记录需在说明中单列。
- `--review` 读取分组 JSON。用 `--ref` 选择版本、图片和数据所在的提交。若要复现 beta.11 示例，把 `--ref` 指向该版本提交或报告标签。GitHub 源默认从 origin 读取，也可显式传 `--repo OWNER/REPO`。

校对清单的最小示例

```json
{
  "title": "光遇装扮中文名复核",
  "summary": "核对一个跨部位引用，保留原始记录。",
  "groups": [{
    "name": "跨部位引用",
    "note": "标题显示当前槽位的实际名称。",
    "items": [{
      "key": "neck:1609195382",
      "primary": "body",
      "reason": "客户端主部位为身体。NPC 也在颈部引用该 ID。"
    }]
  }]
}
```

顶层可加 `base` 提交号，自动对照原名。每个 `key` 只出现一次。可选字段 `name` 校验预期现名，`hint` 提供检索线索，`proposal` 给出建议名，`links` 是由「标题、公开 HTTPS 链接」组成的二元数组列表。`primary` 填经客户端核实的主部位，脚本另查同 ID 和内部名。区分公告原名、推定名称、部件和暂定描述，保留证据空缺。不要把 NPC 引用直接认作可删除的记录。

## 重建历史报告

1. 先根据 Git 日志定位版本最后一次提交和比较基线。用 `--ref` 指向完整的目标提交，校对清单内也可填 `ref` 锁定快照。校对旧 HTML 时只摘录已核实的公开理由和证据，逐项匹配当时的部位、ID 和名称。未入库的候选只算线索。
2. 使用 `--snapshot-time` 按 Git 提交者时间生成标签，正文单列生成时间。GitHub 的发布时间保留实际时间。脚本自动选择历史 `cosmetic_data.json` 或新版 `cosmetic.json`，沿用当时的选图偏好。空来源或缺失来源显示「未定」。旧提交缺少校对台 Logo 时使用当前仓库的 Logo。
3. 清单含 `base` 时可同时加 `--fields`，逐条对比保留的字段、移除的旧字段和新字段。核对分组总数、指定名称、实际新增和剩余待标。参见[六版校对档案](../../docs/reports/README.md)和[历史分组清单](../../scripts/20261219/history/)。

## 交付和预览

脚本最后一行输出 JSON，包含 `folder`、`tag`、完整 `sha`、图标和记录数量。每次生成独立目录，不覆盖以前的报告。标签格式是 `report-v<版本>-YYYYMMDD-HHmmss-UTC8`，采用北京时间，精确到秒。

- HTML 直接内嵌仓库图标、Logo 和霞鹜文楷等宽字体子集，附 SIL OFL 授权。无需联网，禁用脚本仍有完整正文。预览时优先使用可用的内置浏览器打开本地文件，给用户两个绝对路径链接。检查窄窗、深浅模式、搜索、分组及展开字段。若内置浏览器限制本地文件，保留独立文件，按用户选择使用系统浏览器。
- 完整 Markdown 使用表格和固定宽度的图片。图标 URL 含完整提交号和编码后的真实文件名。按部位和 ID 查图。检查图片、分组总数及名称与 HTML 一致，确认没有本机路径、账号数据、私有证据或访问凭据。
- Markdown 超过 60,000 字节或图标超过 60 张时，另生成 `.release.md`，每组展示一条例子。JSON 的 `release_notes` 始终指向适合发布的正文，两份完整附件维持原名。

## 用户要求发布时

确认目标 GitHub 仓库与提交已公开可读。生成时加 `--verify-raw`，逐个比对 raw 图标与快照字节。大型报告可用 `--verify-body` 逐张比对正文图标，并用 GitHub Git Trees API 核对附件中全部文件路径与 Git 对象 ID。检查 `verified_icons`。将命令输出赋给 `$r`，例如 `$r = uv run --no-project $report --review <清单路径> --out $out --verify-raw | ConvertFrom-Json`。检查文件、同名标签和草稿后再发布。

```powershell
$md = Join-Path $r.folder ($r.tag + '.md')
$html = Join-Path $r.folder ($r.tag + '.html')
gh release create $r.tag --repo $r.repo --target $r.sha --prerelease --latest=false --title "光遇装扮校对 · $($r.tag)" --notes-file $r.release_notes $html $md
gh release view $r.tag --repo $r.repo --json url,tagName,isPrerelease,isDraft,assets
```

核对标签指向、两份附件、网页实际显示的图片与正文。报告使用独立预发布标签，保留软件正式版的 Latest。遇到超时先查询同名标签、草稿和附件状态；已创建时只补缺失部分，避免重复发布或覆盖历史报告。

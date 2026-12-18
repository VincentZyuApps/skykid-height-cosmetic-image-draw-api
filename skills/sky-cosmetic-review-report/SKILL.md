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
```

- `--pending` 取所有待标，`--with-icons` 仅保留有图标文件的条目。WIP 和空集图也可能有文件。用户要排除它们时，先核对缩略图再组织清单。
- `--since` 只比较新增与显示名变化。需要展示删除、归属调整或部位冲突时，在校对结论中单独交代覆盖范围。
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

## 交付和预览

脚本最后一行输出 JSON，包含 `folder`、`tag`、完整 `sha`、图标和记录数量。每次生成独立目录，不覆盖以前的报告。标签格式是 `report-v<版本>-YYYYMMDD-HHmmss-UTC8`，采用北京时间，精确到秒。

- HTML 直接内嵌仓库图标、Logo 和霞鹜文楷等宽字体子集，附 SIL OFL 授权。无需联网，禁用脚本仍有完整正文。预览时优先使用可用的内置浏览器打开本地文件，给用户两个绝对路径链接。检查窄窗、深浅模式、搜索、分组及展开字段。若内置浏览器限制本地文件，保留独立文件，按用户选择使用系统浏览器。
- Markdown 适合作为 GitHub Release 正文，使用表格和固定宽度的图片。图标 URL 含完整提交号和编码后的真实文件名。中文名不是查图键。检查图片、分组总数及名称与 HTML 一致，确认没有本机路径、账号数据、私有证据或访问凭据。

## 用户要求发布时

确认目标 GitHub 仓库与提交已公开可读。生成时加 `--verify-raw`，逐个比对 raw 图标与快照字节。将最终一次命令的 JSON 结果赋给 `$r`，例如 `$r = uv run --no-project $report --review <清单路径> --out $out --verify-raw | ConvertFrom-Json`。检查实际文件后再发布。若正文过长，保留完整附件，改用分组摘要和代表图作为正文。

```powershell
$md = Join-Path $r.folder ($r.tag + '.md')
$html = Join-Path $r.folder ($r.tag + '.html')
gh release create $r.tag --repo $r.repo --target $r.sha --prerelease --latest=false --title "光遇装扮校对 · $($r.tag)" --notes-file $md $html $md
gh release view $r.tag --repo $r.repo --json url,tagName,isPrerelease,isDraft,assets
```

核对标签指向、两份附件、网页实际显示的图片与正文。报告使用独立预发布标签，保留软件正式版的 Latest。遇到超时先查询同名标签、草稿和附件状态；已创建时只补缺失部分，避免重复发布或覆盖历史报告。

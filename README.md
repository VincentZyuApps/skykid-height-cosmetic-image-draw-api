<p align="center">
  <img src="./assets/logo/project/logo.png" width="224" height="224" alt="光遇身高与装扮">
</p>
<h1 align="center">skykid-height-cosmetic-image-draw-api</h1>

[![GitHub - FastAPI项目](https://img.shields.io/badge/GitHub-FastAPI%E9%A1%B9%E7%9B%AE-3776AB?logo=github&style=for-the-badge&labelColor=181717)](https://github.com/VincentZyuApps/skykid-height-cosmetic-image-draw-api) [![Gitee - FastAPI项目](https://img.shields.io/badge/Gitee-FastAPI%E9%A1%B9%E7%9B%AE-3776AB?logo=gitee&style=for-the-badge&labelColor=C71D23)](https://gitee.com/vincent-zyu/skykid-height-cosmetic-image-draw-api)<br>
[![GitHub - WinUI & WebUI项目](https://img.shields.io/badge/GitHub-WinUI%20%26%20WebUI%E9%A1%B9%E7%9B%AE-F7DF1E?logo=github&style=for-the-badge&labelColor=181717)](https://github.com/VincentZyuApps/SkyModelViewerWinuiAndWebui) [![Gitee - WinUI & WebUI项目](https://img.shields.io/badge/Gitee-WinUI%20%26%20WebUI%E9%A1%B9%E7%9B%AE-F7DF1E?logo=gitee&style=for-the-badge&labelColor=C71D23)](https://gitee.com/vincent-zyu/SkyModelViewerWinuiAndWebui)<br>
[![GitHub - Koishi插件](https://img.shields.io/badge/GitHub-Koishi%E6%8F%92%E4%BB%B6-5546A3?logo=github&style=for-the-badge&labelColor=181717)](https://github.com/VincentZyuApps/koishi-plugin-skykid-height-cosmetic-query) [![Gitee - Koishi插件](https://img.shields.io/badge/Gitee-Koishi%E6%8F%92%E4%BB%B6-5546A3?logo=gitee&style=for-the-badge&labelColor=C71D23)](https://gitee.com/vincent-zyu/koishi-plugin-skykid-height-cosmetic-query)<br>
[![GitHub - VitePress文档页](https://img.shields.io/badge/GitHub-VitePress%E6%96%87%E6%A1%A3%E9%A1%B5-646CFF?logo=github&style=for-the-badge&labelColor=181717)](https://github.com/VincentZyuApps/skykid-height-cosmetic-image-query-vitepress-doc-page) [![Gitee - VitePress文档页](https://img.shields.io/badge/Gitee-VitePress%E6%96%87%E6%A1%A3%E9%A1%B5-646CFF?logo=gitee&style=for-the-badge&labelColor=C71D23)](https://gitee.com/vincent-zyu/skykid-height-cosmetic-image-query-vitepress-doc-page)

![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)
![uv](https://img.shields.io/badge/uv-managed-DE5FE9?logo=uv&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115%2B-009688?logo=fastapi&logoColor=white)
![PyQt6](https://img.shields.io/badge/PyQt6-6.7%2B-41CD52?logo=qt&logoColor=white)
![Pillow](https://img.shields.io/badge/Pillow-10.4%2B-3776AB?logo=python&logoColor=white)

光遇身高和装扮查询出图 API。项目已整理为 FastAPI + Uvicorn 结构，服务端代码在 `server/`，资源目录在 `assets/`，运行配置示例在 `server/config/config.example.yaml`。

> 💡 图方便可以直接调用作者的公开 API，建议走 CF 线路（有缓存）；有能力的话更建议自行部署 API 自用。
> 📖 接口参数与调用示例见 [光遇身高与装扮出图 API 文档](https://vincentzyuapps.github.io/skykid-height-cosmetic-image-query-vitepress-doc-page/docs/api)，更多生态项目见 [生态项目介绍](https://vincentzyuapps.github.io/skykid-height-cosmetic-image-query-vitepress-doc-page/docs/ecosystem)。

[更新记录与升级说明](./CHANGELOG.md) · [本机装扮校对台](./cli/README.md#webui) · [装扮数据迁移](./scripts/20261218/README.md) · [生成校对报告](./skills/sky-cosmetic-review-report/SKILL.md) · [装扮校对档案与下载](./docs/reports/README.md) · [全部发布](https://github.com/VincentZyuApps/skykid-height-cosmetic-image-draw-api/releases)

## 🖼️ 效果预览

### 🖥️ Server 服务端

<p align="center">
  <img src="docs/images/preview/server/render.0.测试假数据.jpg" width="720" alt="render 0 测试假数据">
  <br>
  <sub>render 0 · 测试假数据 · 1280×720 · 云野花海背景 · 模拟身高与十个真实装扮槽位</sub>
</p>

<p align="center">
  <img src="docs/images/preview/server/render.1.国服白鸟斗.jpg" width="720" alt="render 1 国服白鸟斗">
  <br>
  <sub>render 1 · 国服白鸟斗 · 1920×1080 · 深蓝光柱背景 · 顶部【分类】、底部强调名称</sub>
</p>

<p align="center">
  <img src="docs/images/preview/server/render.2.国服猫猫头.jpg" width="720" alt="render 2 国服猫猫头">
  <br>
  <sub>render 2 · 国服猫猫头 · 1920×1080 · 红色暴风眼背景 · 顶部【分类】样式</sub>
</p>

<p align="center">
  <img src="docs/images/preview/server/render.3.国服美西螈.jpg" width="720" alt="render 3 国服美西螈">
  <br>
  <sub>render 3 · 国服美西螈 · 1920×1080 · 金色圣光背景 · 顶部【分类】样式</sub>
</p>

## 🐍 Python 版本

`Python >= 3.11`，推荐 `3.13.x`。

从 beta.14 开始，Pillow 13 需要 Python 3.11 或更高版本。更新代码后执行 `uv sync --locked` 并重启服务。使用 `uv run` 启动时会自动同步依赖。

```bash
git clone https://github.com/VincentZyuApps/skykid-height-cosmetic-image-draw-api.git
# Gitee 镜像：git clone https://gitee.com/vincent-zyu/skykid-height-cosmetic-image-draw-api.git
```

## 🚀 Server 服务端使用步骤

![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)
![uv](https://img.shields.io/badge/uv-managed-DE5FE9?logo=uv&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115%2B-009688?logo=fastapi&logoColor=white)
![Uvicorn](https://img.shields.io/badge/Uvicorn-0.30%2B-4B5563?logo=python&logoColor=white)
![Jinja2](https://img.shields.io/badge/Jinja2-3.1%2B-B41717?logo=jinja&logoColor=white)
![Pillow](https://img.shields.io/badge/Pillow-10.4%2B-3776AB?logo=python&logoColor=white)
![PyYAML](https://img.shields.io/badge/PyYAML-6.0%2B-CB171E?logo=yaml&logoColor=white)
![Requests](https://img.shields.io/badge/Requests-2.32%2B-2B5B84?logo=python&logoColor=white)
![HTTPX](https://img.shields.io/badge/HTTPX-0.27%2B-2B5B84?logo=python&logoColor=white)
![Rich](https://img.shields.io/badge/Rich-13.7%2B-6B46C1?logo=rich&logoColor=white)

> 📡 公网部署与反代配置（FRP + Nginx + Cloudflare）见 [FRP / Nginx / Cloudflare 配置文档](./docs/prod/20261216.配置frp公网转发和nginx还有cf反代/README.md)。

依赖由仓库根的 `pyproject.toml` 与 `uv.lock` 统一管理，服务端、GUI 和 CLI 共用根目录的 `.venv`；渲染相关命令仍在 `server/` 目录下执行。

步骤一：安装依赖

推荐使用 `uv`，在仓库根目录按锁文件安装，`uv` 会自动创建 `.venv`：

```bash
uv sync
# 需要固定 Python 版本时：uv venv --python 3.13 && uv sync
```

主依赖为 `fastapi`、`uvicorn[standard]`、`jinja2`、`pillow`、`requests`、`PyYAML`、`httpx`、`rich`；仓库已不再使用 `requirements.txt`。

步骤二：复制配置文件

默认不提交本地运行配置。服务端启动时会强制检查 `server/config/config.yaml`，文件名必须完全匹配；缺少这个文件会直接拒绝启动。先在 `server/` 目录下复制示例配置：

```bash
cd server
cp ./config/config.example.yaml ./config/config.yaml
```

`server/config/config.yaml` 已写入 `.gitignore`，可以按本机环境自由修改。

配置项和资源相对路径说明见 [server/config/config.example.yaml](./server/config/config.example.yaml) 内注释。

步骤三：启动服务

仍在 `server/` 目录下启动，默认端口是 `60704`：

```bash
uv run python -m uvicorn src.main:app --host 0.0.0.0 --port 60704
# 如果需要 watch 文件自动重启：
uv run python -m uvicorn src.main:app --host 0.0.0.0 --port 60704 --reload --reload-dir ./src
```

启动后访问：

```bash
http://127.0.0.1:60704/
```

## 🔌 API

文档入口：

```bash
GET /
```

完整 API 参数索引：

```bash
GET /params-doc
```

Koishi 插件 `imageApiExtraQueryParams` 填写手册：

```bash
GET /koishi-query-doc
```

HTML 预览页：

```bash
GET /preview-html
```

直接返回 JPEG 图片，推荐给机器人调用：

```bash
GET /img/render
```

**图片来源**　`bg`、`logo`、`lastimage1`、`lastimage2` 默认只读取各自素材目录中的图片。需要远程图时，在 `server/config/config.yaml` 将 `remote_images.enabled` 设为 `true`，并在 `remote_images.allowed_hosts` 填写可信域名列表，示例见 [config.example.yaml](server/config/config.example.yaml)。仅允许公网 HTTPS 443 和精确匹配的域名，不跟随重定向，不读取系统代理。单张图片限 8 MiB、1600 万像素，支持静态 JPEG、PNG 和 WebP。拒绝或下载失败时使用随机本地背景，无法读取的 Logo 或装饰图会省略。项目徽标接口和装扮 ID 查图不受此开关影响。

**选择出图背景**　`/img/render` 和 `/preview-html` 共用下列参数，按表格从上到下选择第一种已指定的方式。

| 参数 | 用法 |
| --- | --- |
| `bg_index=37` | 固定背景编号，从 1 开始，也可用 `bg_id`。同时指定颜色时只看编号。 |
| `bg_color=蓝色` 或 `bg_color=blue` | 从任一主色匹配的图片中随机选一张，每张只参与一次。 |
| `bg` | 使用指定文件名或受信任的 HTTPS 地址。 |
| 均省略 | 随机选择本地背景。 |

无效编号、颜色无匹配时返回 HTTP 422。需要在直连和重发时使用同一张图，可先请求 `GET /api/v1/resolve-background?bg_color=blue`，将返回的 `bg_index` 用于本次渲染。该接口只返回单个编号。

维护背景时运行 `uv run python scripts/generate_bg_metadata.py`。新图追加编号，移除的图片保留编号并标为 `retired`，同名文件恢复后沿用原编号。`--force` 重提主色并保留标签和编号。更新清单后重启服务。测试脚本的 `--bg-index` 也使用从 1 开始的服务端编号，`--bg-color` 可按主色选择。

运行 `uv run python scripts/generate_asset_metadata.py` 更新 Logo 和字体清单，加 `--check` 只检查。清单记录图片真实格式、尺寸、透明度、重复文件和字体族等信息。三个清单均仅供仓库内部维护。

**标题徽标默认开启。** `/img/render` 和 `/preview-html` 在「光崽档案」左侧显示透明底的金色光崽。单次隐藏可传 `show_project_logo=false`，Koishi 的附加查询参数也可直接填写这一项。要修改全局默认值，在 `server/config/config.yaml` 的 `brand` 下设置 `show_project_logo: false` 并重启服务。单次请求传 `true` 可重新显示。

**左上角默认留空。** 从 beta.16 起，服务端不再读取 `brand.logo`。需要角标时可在请求中通过 `logo` 指定图片。标题徽标和底部题字独立显示。

**用部位和完整数字 ID 查装扮。** 例如 `/img/render?body_id=956064331&body-txt_name=true`。旧整图参数 `body_name` 仍能匹配唯一现名，同部位同时提供时以 `body_id` 为准。单品图标和批量查名均不接受中文检索或数字模糊匹配。支持有符号和无符号 32 位数字。合法 ID 缺图时返回问号和 `X-Outfit-Status: missing`，禁止缓存。单品部位、尺寸或 ID 格式错误返回 422。

批量查名使用 `POST /api/v1/resolve-outfits`，请求和响应沿用原结构。

```json
{"items":{"body":3114889986,"mask":2954671753,"wing":null}}
```

```json
{"code":200,"message":"ok","data":{"body":"音韵季紧身棉裤","mask":"常驻矮人面具","wing":null}}
```

`GET /img/cosmetic/body/3114889986?size=medium` 返回透明 PNG 缩略图。精确区分同名款时请传部位和 ID。

`GET /img/logo.png` 返回 192×192 透明 PNG 项目徽标，缓存 5 分钟。该接口不接受文件路径，和整图的 `logo` 参数相互独立。自建反向代理若按路径放行，请一并放行此接口。Logo 可见只说明近期能取到图片，验证实际绘图请请求 `/img/render`。

整图在图标上方显示【身体】等分类，底部显示装扮名。`{item}-txt_name=true` 可强调底部名称。来源前缀按季节蓝、活动粉、常驻金、联动紫分色，其他来源和名称本体为白色。右下角的图例与时间戳对齐，未穿戴用淡色 ∅ 表示。

`{item}_bg_op` 控制单张卡片的底色，外框默认 20% 不透明度，内框为其两倍，最高 100%。例如 `wing_bg_op=0` 可隐藏翅膀卡片的两层底色，图标和文字仍会显示。

获取装扮映射 JSON（公开只读）：

```bash
GET /assets/cosmetic/json/cosmetic_data.json
```

公开 URL 保持不变，磁盘读取 `assets/cosmetic/json/cosmetic.json`。同目录 `sources.json` 按来源分组维护原始键和中文关键词，仅在后端与工具内部使用。

`source_type` 固定为 `season`（季节）、`event`（活动）、`permanent`（常驻）、`collab`（独立联动）或 `other`（其他，归属未定）。原来用空串判断未定来源的消费端请改为判断 `other`。客户端原始字段 `season` 仍可为空，和来源类别分开使用。

示例：

```bash
http://127.0.0.1:60704/img/render?bg_x=640&bg_y=360&body_id=956064331&body-txt_name=true
```

## 🛠️ CLI 工具

![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)
![uv](https://img.shields.io/badge/uv-managed-DE5FE9?logo=uv&logoColor=white)
![CLI](https://img.shields.io/badge/CLI-sky--cli-4B5563?logo=gnubash&logoColor=white)

仓库还提供了一套用于客户端更新后维护装扮映射的命令行工具，支持 Steam 国际服与网易国服客户端。进入 `cli/` 目录执行：

```bash
cd cli
uv run python . --help
```

在仓库根目录可改用等价写法 `uv run python -m cli --help`。

子命令统一采用 `动词-名词` 格式，旧命令仍可作为别名使用。

| 命令 | 用途 |
| --- | --- |
| `start-webui` | 仅在本机启动装扮校对台，`--open` 打开默认浏览器 |
| `scan-assets` | 扫描客户端资产，统计 `OutfitDefs`、`PlaceableDefs`、`NpcDefs`、`Localizable.strings` 等数量 |
| `diff-outfits` | 对比客户端定义与生产 `cosmetic.json` 差量，辅助推导中文名，可导出 JSON 报告 |
| `sync-outfits` | 将客户端新装扮安全合并到生产 `cosmetic.json`，并补全历史 `internal_name` |
| `audit-outfits` | 只读检查缺图、多图、跨部位重复、来源与客户端差异 |
| `clean-icons` | 清理图标库中同 ID 的冗余【待标】图片，并与生产 JSON 对齐 |

下面的示例在 `cli/` 目录内执行。

```bash
# 打开校对台并对照本机客户端
uv run python . start-webui -g "path/to/Sky Children of the Light" --open

# 扫描客户端
uv run python . scan-assets -g "path/to/Sky Children of the Light"

# 查看差量并导出报告
uv run python . diff-outfits -g "path/to/Sky Children of the Light" -o diff_report.json

# 生成独立候选，默认写入仓库 tmp/sync/，不覆盖 GUI 草稿
uv run python . sync-outfits -g "path/to/Sky Children of the Light" --preview-only

# 默认仅在终端显示差异
uv run python . sync-outfits -g "path/to/Sky Children of the Light"

# 核对候选并确认后才备份、写入正式库
uv run python . sync-outfits -g "path/to/Sky Children of the Light" --confirm

# 清理冗余【待标】图标（先演练，确认后再实际删除）
uv run python . clean-icons --dry-run
```

> [!IMPORTANT]
> 写入生产 `assets/cosmetic/json/cosmetic.json` 前会自动备份到 `assets/cosmetic/json/archive/cosmetic.bak.<时间戳>.json`。Agent 或自动化脚本使用 `--confirm` 前必须展示差异并等待用户明确同意。日常检查优先使用 `diff-outfits` 或 `sync-outfits --preview-only`。

更详细的 CLI 说明见 [cli/README.md](./cli/README.md)。

## 🧰 PyQt 图形工具

![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)
![uv](https://img.shields.io/badge/uv-managed-DE5FE9?logo=uv&logoColor=white)
![PyQt6](https://img.shields.io/badge/PyQt6-6.7%2B-41CD52?logo=qt&logoColor=white)
![Pillow](https://img.shields.io/badge/Pillow-10.4%2B-3776AB?logo=python&logoColor=white)
![Rich](https://img.shields.io/badge/Rich-13.7%2B-6B46C1?logo=rich&logoColor=white)

`ui/` 里是一个 PyQt 图形工具，用来扫描 Steam 版《光·遇》国际服客户端资源，对比本项目的 `assets/cosmetic/json/cosmetic.json`，编辑缺失装扮名称，预览 `assets/cosmetic/image` 中的装扮图片，导出预览 JSON，并把确认后的差量追加写入正式 JSON。

GUI 与服务端共用根目录的 `.venv`，运行命令在 `ui/` 目录下执行。

步骤一：安装依赖

在仓库根目录连同 `ui` 分组一起安装：

```bash
uv sync --group ui
```

`ui` 分组只额外引入 `PyQt6`，`rich`、`pillow` 等仍来自主依赖；仓库已不再使用 `requirements.txt`。

UI 日志配置在 `ui/config/gui.config.toml` 的 `[log]` 块里，只通过配置文件修改，不在界面中提供控件。`level` 可选项为 `silent`、`error`、`warn`、`info`、`debug`；默认 `info`。`realtime_dump = false` 时不会创建磁盘日志文件。

步骤二：复制配置文件

默认不提交本地运行配置。UI 启动时会强制检查 `ui/config/gui.config.toml`，文件名必须完全匹配；缺少这个文件会直接拒绝启动。先在 `ui/` 目录下复制示例配置：

```bash
cd ui
cp ./config/gui.example.config.toml ./config/gui.config.toml
```

步骤三：启动 UI

仍在 `ui/` 目录下执行：

```bash
uv run python ./src/main.py
```

`ui/config/gui.config.toml` 已写入 `.gitignore`，可以按本机环境自由修改。也可以在图形界面里填写 Steam 光遇路径，然后点击“保存配置”，程序会更新 `config/gui.config.toml`。

界面顶部菜单：

| 菜单 | 主要用途 |
| --- | --- |
| 文件 | 保存配置，使用 VS Code 或 Notepad 打开配置文件，打开 UI 目录，退出。 |
| 分析 | 部分分析或全量分析 Steam 客户端资源；完成后会显示耗时。 |
| JSON | 打开、备份、导出预览和写入正式 JSON。 |
| 图片 | 打开预览图片目录和正式图片目录；图片导出功能暂时是占位。 |

使用流程：

1. 选择 Steam 版《光·遇》客户端目录，例如 `G:/GGames/Steam/steamapps/common/Sky Children of the Light`。
2. 点击“部分分析”或“全量分析”。
3. 使用分页标签查看“全部装扮”“差量待处理”“预览变更”。
4. 在表格中选择 `source_type` 并编辑本体 `name_cn_self` 和来源前缀 `name_cn_source`。归属未定时先清空前缀，再选 `other`。整名 `name_cn` 和紧凑标识 `name_en_camel` 自动合成，只读。
5. 选中任意一行后，左下角会优先按 `assets/cosmetic/image/{type}/{id}_*.png` 显示图片预览，找不到时再查 `ui/output/images/{type}/{id}_*.png`。
6. 点击“导出预览 JSON”，默认写出 `ui/output/cosmetic_data.preview.json`。已有草稿先备份到同级 `archive/`。旧结构草稿只报告差异，不会自动套用。
7. 点击“写入差量到正式 JSON”并确认。程序检查正式文件是否被改动，备份后保存已有条目的修正并在原顺序后追加差量。

桌面端与 CLI 共用 `OutfitDefs.json` 索引，用内部名计算 FNV-1a 数字 ID，再与部位一起核对。`NpcDefs.json` 补充 NPC 穿戴线索。`Localizable.strings` 中提取到的名称候选只作为参考显示，不会自动写入。

## ✅ 开发验证

在仓库根目录完成服务端配置和 UI 依赖安装后，可以运行迁移、接口、文字排版和 GUI 测试。

```bash
uv run --group ui python -m unittest discover -s server/test -p "test_*.py" -v
uv run --group ui python -m unittest discover -s cli/tests -v
uv run --group ui python -c "import sys,unittest; sys.path.insert(0,'ui/src'); unittest.main(module=None,argv=['unittest','discover','-s','ui/tests','-p','*_test.py'])"
```

检查 Python 文件是否存在语法错误：

```bash
cd server
uv run python -m compileall ./src

cd ../ui
uv run python -m compileall ./src

cd ../cli
uv run python -m compileall .
```

`compileall` 是 Python 标准库命令，只做编译检查，不等同于接口测试。

出图回归可用 `server/test/test_render.py` 复现四个预设：

```bash
cd server
uv run python ./test/test_render.py --test all
```

检查 UI 入口模块是否可以正常导入：

```bash
cd ui
uv run python -c "import sys; sys.path.insert(0, 'src'); import main; print('ui import ok')"
```

## 📁 目录结构

```bash
.
├── pyproject.toml           # 根 uv 项目：统一依赖、版本源与 ui 分组
├── uv.lock                  # 依赖锁文件
├── assets/
│   ├── background/          # 背景图
│   │   └── json/background.json
│   ├── cosmetic/            # 装扮资源，原 image
│   │   ├── image/           # 合并后的装扮图片，按 type 分目录
│   │   └── json/
│   │       ├── cosmetic.json
│   │       └── sources.json
│   ├── font/
│   │   ├── font.json
│   │   └── LXGWWenKaiMono-Regular.ttf
│   └── logo/
│       ├── json/logo.json
│       ├── project/
│       └── selected/        # 原 lastimage，现在叫 selected
├── core/                    # 共享字段规则、检索、审计和安全写入
│   └── providers/           # Steam 国际服与网易国服客户端读取器
├── cli/
│   ├── commands/            # start-webui / scan-assets / diff-outfits / sync-outfits / audit-outfits / clean-icons
│   ├── README.md
│   ├── __main__.py
│   └── utils.py
├── server/
│   ├── config/
│   │   ├── config.example.yaml  # 示例配置，提交到 git
│   │   └── config.yaml          # 本地配置，不提交
│   ├── logs/                    # 服务端运行日志，不提交
│   ├── static/                  # FastAPI 公开 JS/CSS 静态文件
│   ├── templates/               # FastAPI HTML 模板
│   │   ├── index.html
│   │   ├── koishi_query_doc.html
│   │   ├── params_doc.html
│   │   └── preview.html
│   └── src/
│       ├── asset_store.py
│       ├── app_config.py
│       ├── api_docs.py
│       ├── draw_utils.py
│       ├── image_utils.py
│       ├── app_logging.py
│       ├── main.py
│       ├── render_params.py
│       ├── image_renderer.py
│       ├── render_schema.py
│       └── text_utils.py
│   └── test/
│       ├── test_render.py         # 四个预设的出图复现脚本
│       └── output/                # 出图验证结果，不提交
└── ui/
    ├── config/
    ├── output/
    └── src/
        ├── assets/          # 客户端图标和图片资源提取
        │   └── client_icon.py
        ├── config/          # GUI 配置读取和保存
        │   └── app_settings.py
        ├── models/          # 装扮数据模型和客户端元数据解析
        │   └── cosmetic_model.py
        ├── services/        # 后台分析、3D mesh 和异步任务
        │   ├── analysis_runner.py
        │   ├── mesh_export.py
        │   └── mesh_worker.py
        ├── store/           # JSON 持久化和分析缓存
        │   ├── cache_actions.py
        │   └── json_store.py
        └── main.py          # PyQt GUI 入口
```

## 💬 问题反馈与贡献

如果发现装扮中文翻译、Logo / 装扮图标显示不准确或错误，或新物品还没来得及更新，以及其他使用问题，欢迎提交 [Issue](https://github.com/VincentZyuApps/skykid-height-cosmetic-image-draw-api/issues) 或 [Pull Request](https://github.com/VincentZyuApps/skykid-height-cosmetic-image-draw-api/pulls)。

## ⚠️ 使用风险提示

> [!WARNING]
> 本项目采用 MIT 许可证，软件按“现状”提供，不附带任何明示或暗示的担保。
>
> **不建议将本项目用于任何盈利目的。** 使用本项目产生的风险与后果由使用者自行承担，出问题作者不承担责任、不负责处理。
>
> 正如 [MIT 许可证](LICENSE) 所述，作者不对使用或无法使用本软件造成的任何索赔、损害或其他责任负责。

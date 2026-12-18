# 项目维护规则

## 本机部署信息

- 部署主机、项目路径与运维方式放在根目录 `AGENTS.LOCAL.md`；该文件已被 `.gitignore` 忽略，用于保存真实 IP、路径和运维信息，禁止提交到 Git。
- 新机器或新环境可复制 `AGENTS.LOCAL.example.md` 为 `AGENTS.LOCAL.md`，并按实际填写 MCSManager、systemd、screen、tmux、pm2、Docker 等运维方式。
- 更新远端代码时先查看 `AGENTS.LOCAL.md` 中的主机与路径约定；除非用户明确要求，Agent 只更新代码，不自动重启线上服务。

## 核心原则

经上游作者允许，本仓库已从私有调整为公开仓库；原本出于保密要求限制公开的整理素材，现在可以随仓库公开。但 FastAPI 出图及查询后端可能通过 FRP 等方式部署到公网，仍需保留公开范围与挂载限制，避免服务端被家宽运营商或云服务器厂商判定为异常流量或资源分发服务而限流、风控。

因此，服务端遵循“按需、最小暴露、只公开小体量必要资源”的原则：

- 服务端仅挂载或公开渲染结果、装扮缩略图、名称查询以及明确列出的少量公开数据文件接口；
- 不将大体积图片、字体等素材目录挂载为静态目录，不提供整目录枚举或批量下载入口；
- 原始素材如需查阅或二次开发，可从公开仓库获取；
- 客户端 API 调用者（例如开源 Koishi 插件）应调用公开渲染与查询接口，不应依赖服务端提供其他 `/assets/...` 静态路径。

公开仓库不等于允许任意修改生产映射；生产数据写入仍必须遵守后文的备份与确认流程。

## 素材目录与静态挂载约束

以下目录由服务端内部读取，不得挂载为 FastAPI 静态目录：

- `assets/background`
- `assets/cosmetic/image`
- `assets/fonts`
- `assets/logo`

禁止：

- 把整个 `assets/`、`assets/cosmetic/` 或任一上述目录挂载为静态目录；
- 新增 `/assets/background/...`、`/assets/cosmetic/image/...`、`/assets/fonts/...`、`/assets/logo/...` 静态访问路由；
- 把 `server/templates/` 直接作为静态目录公开。

允许公开访问：

- `/static/...`（仅 `server/static` 下的 JS/CSS 等前端静态文件）；
- `/assets/cosmetic/json/cosmetic_data.json`（仅此单个 JSON 文件，通过 FastAPI 文档中注册的只读接口返回，并设置缓存头）。

公开地址沿用 `cosmetic_data.json`，磁盘文件为 `assets/cosmetic/json/cosmetic.json`。只允许通过单文件接口读取，不能因此放开整个 `assets/cosmetic/json/` 目录挂载。

## 文档和前端规则

运行中的文档页、参数生成器和前端界面应避免变成素材目录索引或批量下载入口，减少服务端带宽压力和热链风险；即使仓库公开，也不提供素材文件名枚举列表。

允许做参数生成器，但只能提供文本框、复选框、自定义 key/value 等不枚举资源的控件。

禁止做：

- 背景图片下拉框
- Logo 图片下拉框
- selected 图片下拉框
- 装扮图片下拉框
- cosmetic JSON 搜索
- 资源文件名自动补全
- 服务端素材目录浏览或批量下载入口

## API 对接规则

客户端 API 调用者（例如开源 Koishi 插件）应调用公开渲染与查询接口，例如：

- `/img/render`
- `/img/cosmetic/{item}/{outfit_id}`
- `/api/v1/resolve-outfits`
- `/assets/cosmetic/json/cosmetic_data.json`

服务端在内部读取 `assets/background`、`assets/cosmetic`、`assets/logo`、`assets/fonts` 来生成结果或响应查询；调用方不应依赖其他 `/assets/...` 路径。

## 调试接口规则

返回随机背景原图的调试接口仅允许本机访问，且不能出现在首页、公开文档或 OpenAPI schema 中：

- `/img/background`

## 修改后检查

涉及静态文件、文档、前端 UI、API 路由时，必须确认：

- `/static/...` 可以访问
- `/assets/cosmetic/json/cosmetic_data.json` 可以访问，并出现在 FastAPI 文档/OpenAPI 中
- `/assets/fonts/...` 不能访问
- `/assets/background/...` 不能访问
- `/assets/cosmetic/image/...` 不能访问
- `/assets/logo/...` 不能访问
- `/img/render` 仍然能正常给 Koishi 返回图片
- `/img/cosmetic/{item}/{outfit_id}` 与 `/api/v1/resolve-outfits` 正常工作
- `/img/background` 仅允许本机访问

## 装扮映射更新规则 (CLI 与 Agent 协作安全规范)

当使用 `cli/` 工具（如 `uv run python -m cli sync-outfits`）扫描客户端并尝试更新生产装扮映射 `assets/cosmetic/json/cosmetic.json` 时，必须遵守以下保险设计：

1. **默认只读与预览 Diff**：
   - 默认模式或使用 `--preview-only` 时，工具仅输出变更统计和 Diff 抽样（或生成到 `ui/output/cosmetic_data.preview.json`），绝不能擅自修改生产文件。
2. **严禁 Agent 自行静默写入生产**：
   - 生产文件涉及服务端绘图与游戏 ID 映射，写入属于高危操作。
   - **Agent 在执行带 `--confirm` 的真实写入前，必须向用户汇报 diff 预览结果，明确询问并等待获得用户明确同意后方可执行！**
   - 严禁在未经用户许可的情况下，直接使用 `--confirm` 静默篡改 `assets/cosmetic/json/cosmetic.json`。
3. **强制自动备份机制**：
   - 获得授权后执行写入时，工具必须自动将原生产文件完整备份到 `assets/cosmetic/json/archive/cosmetic_data.bak.<时间戳>.json`，保证任何误操作可无损回滚。

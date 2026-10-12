# 项目维护规则

## 核心原则

本仓库是 private 仓库，但 FastAPI 出图后端可能部署到公网，供开源 Koishi 插件调用。

公网客户端只能通过 API 获取最终渲染结果，不能直接获取、枚举、下载上游作者整理的原始资源。

## 受保护资源

`assets` 目录中，除了 `assets/fonts` 以外，其他目录都视为上游作者私有整理资源：

- `assets/background`
- `assets/cosmetic`
- `assets/logo`

这些目录中的文件名、JSON 内容、图片原图和可枚举路径都不能公开泄露。

`assets/fonts` 可以公开访问，因为当前字体资源是开放字体。

## 静态文件规则

禁止把整个 `assets` 目录挂载为静态目录。

允许公开：

- `/assets/fonts/...`
- `/static/...`

禁止公开：

- `/assets/background/...`
- `/assets/cosmetic/...`
- `/assets/logo/...`
- `/assets/cosmetic/json/cosmetic_data.json`

如果前端需要公开 JS/CSS 文件，应放在 `server/static/` 目录，不要放进 `assets/`，也不要公开 `server/templates/`。

## 文档和前端规则

文档页、参数生成器、README、日志、示例和截图中，不能展示受保护资源的文件名列表、JSON 内容、图片列表或可枚举路径。

允许做参数生成器，但只能提供文本框、复选框、自定义 key/value 等不枚举资源的控件。

禁止做：

- 背景图片下拉框
- Logo 图片下拉框
- selected 图片下拉框
- 装扮图片下拉框
- cosmetic JSON 搜索
- 资源文件名自动补全

## API 对接规则

开源 Koishi 插件应只调用公开渲染接口，例如：

- `/img/render`

服务端可以在内部读取 `assets/background`、`assets/cosmetic`、`assets/logo` 来生成最终图片。

公网客户端只能拿到最终图片，不能拿到原始素材。

## 调试接口规则

返回原始资源的调试接口必须谨慎处理。

例如 `/img/background` 如果保留，只能允许本机调试访问，不能出现在首页、公开文档或 OpenAPI schema 中。

## 修改后检查

涉及静态文件、文档、前端 UI、API 路由时，必须确认：

- `/assets/fonts/...` 可以访问
- `/static/...` 可以访问
- `/assets/cosmetic/json/cosmetic_data.json` 不能访问
- `/assets/background/...` 不能访问
- `/assets/logo/...` 不能访问
- `/img/render` 仍然能正常给 Koishi 返回图片

## 装扮映射更新规则 (CLI 与 Agent 协作安全规范)

当使用 `cli/` 工具（如 `uv run python -m cli sync`）扫描客户端并尝试更新生产装扮映射 `assets/cosmetic/json/cosmetic_data.json` 时，必须遵守以下保险设计：

1. **默认只读与预览 Diff**：
   - 默认模式或使用 `--preview-only` 时，工具仅输出变更统计和 Diff 抽样（或生成到 `ui/output/cosmetic_data.preview.json`），绝不能擅自修改生产文件。
2. **严禁 Agent 自行静默写入生产**：
   - 生产文件涉及服务端绘图与游戏 ID 映射，写入属于高危操作。
   - **Agent 在执行带 `--confirm` 的真实写入前，必须向用户汇报 diff 预览结果，明确询问并等待获得用户明确同意后方可执行！**
   - 严禁在未经用户许可的情况下，直接使用 `--confirm` 静默篡改 `assets/cosmetic/json/cosmetic_data.json`。
3. **强制自动备份机制**：
   - 获得授权后执行写入时，工具必须自动将原生产文件完整备份到 `assets/cosmetic/json/archive/cosmetic_data.bak.<时间戳>.json`，保证任何误操作可无损回滚。


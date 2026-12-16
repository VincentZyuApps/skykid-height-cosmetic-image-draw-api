# 本机部署信息模板（请复制为 AGENTS.LOCAL.md 后填写）

> `AGENTS.LOCAL.md` 已写入 `.gitignore`，用于保存每台机器的真实部署信息，**不要提交到 Git**。
> 本示例中的 IP、路径、会话名和命令均为占位内容，请替换为本机真实值。

## 主机

- IP / SSH 别名: `127.0.0.1` / `example-host`

## 部署路径

- 项目路径: `/path/to/skykid-height-cosmetic-image-draw-api`
- 运行配置: `server/config/config.yaml` 等本地配置不提交，更新代码时不要覆盖。

## 运维方式（按实际保留一种）

### MCSManager (mcsm)

- 实例 / 面板信息: `example-instance`
- 启动目录 / 命令: `/path/to/project` / `uv run python -m uvicorn src.main:app --app-dir ./server --host 0.0.0.0 --port 60704`
- 重启约定: 代码更新后由用户在 MCSManager 面板手动重启实例，Agent 不自动重启。

### systemd

- 服务名: `example.service`
- 重启命令: `systemctl restart example.service`

### screen

- 会话名: `skykid`
- 启动 / 重启约定: 例如在 screen 会话中运行服务；由用户确认后再重启。

### tmux

- 会话名: `skykid`
- 启动 / 重启约定: 例如在 tmux 会话中运行服务；由用户确认后再重启。

### pm2

- 进程名: `skykid`
- 重启命令: `pm2 restart skykid`

### Docker / Docker Compose

- 容器 / 服务名: `example`
- 重启命令: `docker compose restart example`

## 更新约定

```bash
cd /path/to/skykid-height-cosmetic-image-draw-api
git status --short
git pull --ff-only origin main
```

- 更新前先检查工作区，避免覆盖本机配置或未提交改动。
- 除非用户明确要求，Agent 不自动重启线上服务。

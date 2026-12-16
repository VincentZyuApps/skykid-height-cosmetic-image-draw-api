# 2026-12-16 配置 FRP 公网转发、Nginx 与 Cloudflare 反代

> **适用服务**：`skykid-height-cosmetic-image-draw-api`（光遇身高与装扮出图 API）
> **公网入口（以下两个域名均为作者搭建并对外提供的 Server，可直接使用）**：
> - Cloudflare 保护主线（推荐）：`https://cf-skykid-height-cosmetic-image.vincentzyu233.cn`
> - 国内直连备用线：`https://skykid-height-cosmetic-image.vincentzyu233.cn`
>
> **域名示例说明**：自行部署时可替换成自己的域名；下文配置、命令与验收统一使用含 `example` 的示范域名 `cf-skykid-height-cosmetic-image.example.com`、`skykid-height-cosmetic-image.example.com`（主域 `example.com`）。
>
> **线路可选说明**：直连 HTTPS 与 Cloudflare 反代都是可选的，可根据自己的需要二选一（也可以两条都保留，作为主备线路）；两种方式最终都回源到同一台 Nginx，后端 FastAPI 与 FRP 配置完全相同。
>
> **脱敏说明**：本文不记录公网服务器真实 IP、内网主机地址、SSH 账号密码、FRP Token、Cloudflare API Token、Zone ID、TLS 私钥等敏感信息；相关位置统一使用 `<...>` 占位。

---

## 一、整体架构

下图使用示范域名，自行部署时可替换为你自己的域名：

```text
客户端 / Koishi 插件 / VitePress 文档站
 ├─ https://cf-skykid-height-cosmetic-image.example.com   （示例：Cloudflare 代理，橙云）
 └─ https://skykid-height-cosmetic-image.example.com      （示例：DNS Only，直连）
        │
        ▼
公网中转机（qingshan）Nginx :443
 ├─ Let's Encrypt 证书（SAN 同时覆盖上面两个域名）
 ├─ 屏蔽 /img/background、/assets/background、/assets/cosmetic、/assets/logo
 └─ proxy_pass http://127.0.0.1:60705
        │
        ▼
公网中转机 frps（控制端口 7121，远端转发端口 60705）
        ↕  FRP 隧道
内网部署机 frpc（MCSManager 托管）
        │  127.0.0.1:60704
        ▼
FastAPI + Uvicorn + Pillow（MCSManager 托管，监听 60704）
```

请求链路说明：

- 浏览器或机器人访问公网域名 → Cloudflare（仅 `cf-` 域名）或直连公网中转机 → Nginx HTTPS → 本机 FRP 端口 `60705` → 内网 frpc → 内网 FastAPI `60704`。
- 两个域名最终都由同一台公网中转机的同一份 Nginx 配置承接，区别只是 DNS 是否经过 Cloudflare 代理。
- CORS 由 FastAPI 自身处理：仅对允许的 Origin（如文档站来源）返回 `access-control-allow-origin`；Nginx 不重复添加，避免出现重复 CORS 头。

---

## 二、关键参数速查

| 组件 | 位置 | 配置 / 说明 |
| :--- | :--- | :--- |
| FastAPI 服务 | 内网部署机 | 监听 `0.0.0.0:60704`，由 MCSManager 启动与重启 |
| FRP 客户端 `frpc` | 内网部署机 | 规则 `local_port = 60704` → `remote_port = 60705` |
| FRP 服务端 `frps` | 公网中转机 | `bind_port = 7121`，Token 鉴权（不写入本文） |
| Nginx 站点 | 公网中转机 | `/etc/nginx/sites-available/skykid-height-cosmetic-image.example.com` |
| Nginx 上游 | 公网中转机 | `http://127.0.0.1:60705` |
| TLS 证书 | 公网中转机 | Let's Encrypt，证书名 `skykid-height-cosmetic-image.example.com`，SAN 覆盖两个域名 |
| Cloudflare 记录 | Cloudflare DNS | `cf-` 子域开启 Proxied（橙云），直连子域 DNS Only（灰云） |

---

## 三、内网机：启动 FastAPI 与配置 frpc

### 3.1 启动 FastAPI

内网机通过 MCSManager 托管 FastAPI，启动命令示例（路径与 Python 环境以实际部署为准）：

```bash
uv run --project /path/to/skykid-height-cosmetic-image-draw-api \
  python -m uvicorn src.main:app \
  --app-dir /path/to/skykid-height-cosmetic-image-draw-api/server \
  --host 0.0.0.0 --port 60704
```

确认本机服务正常：

```bash
curl -sS -o /dev/null -w '%{http_code}\n' http://127.0.0.1:60704/
```

### 3.2 配置 frpc

`frpc.ini` 位于内网机 FRP 目录中（由 MCSManager 托管运行），在 `[common]` 下保持与公网 `frps` 一致的连接参数与 Token，并新增以下规则：

```ini
[common]
server_addr = <公网中转机公网地址>
server_port = 7121
token = <FRP_TOKEN>

[skykid-cosmetic-height-image]
type = tcp
local_ip = 127.0.0.1
local_port = 60704
remote_port = 60705
```

注意事项：

- `token` 必须与公网中转机 `frps.ini` 中的 Token 一致，**不要提交到 Git 或写入文档**。
- 修改 `frpc.ini` 前先备份，例如 `frpc.ini.bak.YYYYMMDD_HHMMSS`。
- 公网入口有两条历史 FRP 隧道时（旧线路 / qingshan 线路），只修改 qingshan 线路对应配置，不要动旧线路。
- 客户端配置由维护者在 MCSManager 中手动重启生效，Agent 不自动重启线上服务。
- 规则名沿用现有 `skykid-cosmetic-height-image` 即可；若改名需同步重启 frpc 并确认线上端口正常。

---

## 四、公网中转机：配置 frps

公网中转机上的 `frps.ini` 最小配置示例（作者当前使用 frp `0.51.3`，实际配置字段与完整示例请以 [fatedier/frp v0.51.3](https://github.com/fatedier/frp/tree/v0.51.3) 源码仓库中的配置说明为准）：

```ini
[common]
bind_port = 7121
token = <FRP_TOKEN>
```

说明：

- `bind_port = 7121` 是 `frpc` 连接 `frps` 的控制端口。
- 内网 `frpc` 申请 `remote_port = 60705` 后，`frps` 在本机监听 `60705`，供 Nginx 作为上游访问。
- 安全建议：云服务器安全组只对公网开放必要的 `80`、`443` 和需要访问的 FRP 控制端口；`60705` 仅作为 Nginx 回源端口，不建议直接暴露给公网。frp `0.51.3` 的 INI 字段名是 `proxy_bind_addr`（不是 `proxyBindAddr`）；当前配置未设置该项，因此 frps 默认监听 `*:60705`，如主机防火墙未启用，务必在云安全组/防火墙禁止公网访问 `60705`。注意全局 `proxy_bind_addr` 会影响同一 frps 上的所有转发端口，若该 frps 还承载其他隧道，不要贸然全局修改，优先按端口在安全组/防火墙做限制。
- 修改 `frps.ini` 前按 `.bak.YYYYMMDD_HHMMSS` 备份，并确认已有隧道（如 SSH 急救通道）不受影响。

---

## 五、公网中转机：配置 Nginx 与 HTTPS

### 5.1 Nginx 站点配置

配置文件：

```text
/etc/nginx/sites-available/skykid-height-cosmetic-image.example.com
/etc/nginx/sites-enabled/skykid-height-cosmetic-image.example.com -> 上面的软链
```

脱敏后的完整配置如下：

```nginx
server {
    listen [::]:443 ssl http2;
    listen 443 ssl http2;
    server_name skykid-height-cosmetic-image.example.com cf-skykid-height-cosmetic-image.example.com;

    ssl_certificate /etc/letsencrypt/live/skykid-height-cosmetic-image.example.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/skykid-height-cosmetic-image.example.com/privkey.pem;
    include /etc/letsencrypt/options-ssl-nginx.conf;
    ssl_dhparam /etc/letsencrypt/ssl-dhparams.pem;

    client_max_body_size 2m;

    location = /img/background {
        return 403;
    }
    location ^~ /assets/background {
        return 403;
    }
    location ^~ /assets/cosmetic {
        return 403;
    }
    location ^~ /assets/logo {
        return 403;
    }
    location ^~ /assets/fonts {
        return 403;
    }

    location = /assets/cosmetic/json/cosmetic_data.json {
        proxy_pass http://127.0.0.1:60705;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_connect_timeout 10s;
        proxy_read_timeout 120s;
        proxy_send_timeout 120s;
    }

    location / {
        proxy_pass http://127.0.0.1:60705;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_connect_timeout 10s;
        proxy_read_timeout 120s;
        proxy_send_timeout 120s;
    }
}

server {
    listen 80;
    listen [::]:80;
    server_name skykid-height-cosmetic-image.example.com cf-skykid-height-cosmetic-image.example.com;
    return 301 https://$host$request_uri;
}
```

关键点：

- 两个域名共用同一个 `server` 块和同一份证书。
- Nginx 层显式屏蔽 `/img/background` 与素材目录 `/assets/background`、`/assets/cosmetic`、`/assets/logo`、`/assets/fonts`，即使 FRP 转发到内网，也不允许公网绕过限制读取原始素材。
- `location = /assets/cosmetic/json/cosmetic_data.json` 是精确匹配，优先级高于 `location ^~ /assets/cosmetic`，仅放行这一个公开 JSON 文件；其余 `/assets/cosmetic/...` 仍返回 `403`。
- `proxy_pass` 指向本机 `127.0.0.1:60705`（即 `frps` 为当前规则开放的回源端口）。
- 修改配置前先备份，例如：

```bash
cp /etc/nginx/sites-available/skykid-height-cosmetic-image.example.com \
   /etc/nginx/sites-available/skykid-height-cosmetic-image.example.com.bak.$(date +%Y%m%d_%H%M%S)
nginx -t && systemctl reload nginx
```

### 5.2 申请 / 续期 Let's Encrypt 证书

证书需同时覆盖直连域名和 `cf-` 域名。示例签发命令（优先使用 DNS-01 或可用的 HTTP-01 方式，以实际环境为准）：

```bash
certbot certonly --nginx \
  -d skykid-height-cosmetic-image.example.com \
  -d cf-skykid-height-cosmetic-image.example.com
```

查看与续期（当前部署由 `certbot.timer` 自动续期，可用 `--dry-run` 做验证）：

```bash
certbot certificates | grep -A8 'skykid-height-cosmetic-image'
certbot renew --dry-run
```

签发后确认证书 SAN 包含两个域名：

```bash
openssl x509 -in /etc/letsencrypt/live/skykid-height-cosmetic-image.example.com/cert.pem \
  -noout -ext subjectAltName
```

### 5.3 公开 / 禁止公开路径清单（Nginx + FastAPI 双层策略）

| 路径 | 策略 | Nginx 层 | FastAPI 后端层 | 说明 |
| :--- | :--- | :--- | :--- | :--- |
| `/`、`/params-doc`、`/koishi-query-doc`、`/preview-html`、`/img/render`、`/api/v1/resolve-outfits`、`/img/cosmetic/{item}/{outfit_id}`、`/static/*` | 公开 | 反向代理到 `127.0.0.1:60705` | 对应页面/渲染/API 路由，`/static` 仅挂载 `server/static` | 业务接口与前端静态资源 |
| `/assets/cosmetic/json/cosmetic_data.json` | 公开（仅此单文件） | `location = ...` 精确放行并反代 | 仅注册该精确路由，返回 JSON 文件并带 `Cache-Control: public, max-age=300` | 需后端已加载最新代码；若仍返回 404，请在 MCSManager 重启 FastAPI |
| `/img/background` | 禁止公网访问 | `location = /img/background` 返回 403 | 仅允许本机 client/host 调试，公网请求返回 404 | 本地调试请直连 `127.0.0.1:60704`，不要暴露 `60705` |
| `/assets/background/*` | 禁止 | `location ^~ /assets/background` 返回 403 | 未挂载静态目录，返回 404 | 原始素材仅由后端内部读取 |
| `/assets/cosmetic/*`（除上面的 JSON 精确路径外） | 禁止 | `location ^~ /assets/cosmetic` 返回 403 | 未挂载静态目录，仅精确 JSON 路由，其余返回 404 | 包括 `/assets/cosmetic/image/...`、`/assets/cosmetic/json/other.json` 等 |
| `/assets/logo/*` | 禁止 | `location ^~ /assets/logo` 返回 403 | 未挂载静态目录，返回 404 | 原始 Logo / selected 资源仅内部使用 |
| `/assets/fonts/*` | 禁止 | `location ^~ /assets/fonts` 返回 403 | 未挂载静态目录，字体只由服务端内部加载，返回 404 | 双层保险，避免字体资源被直接下载 |
| `/server/*`、`server/templates/*` 等源码/模板路径 | 禁止 | 反向代理到后端 | 未注册路由/未挂载目录，返回 404 | 模板只通过页面路由渲染输出 |
| FastAPI 自动文档 `/docs`、`/redoc`、`/openapi.json` | 当前公开 | 反向代理到后端 | FastAPI 默认开启 | 若不想公开，可在 FastAPI 初始化时关闭 docs/redoc/openapi |
| 其他未注册路径 | 禁止 | 反向代理到后端 | 返回 404 | 没有兜底静态目录 |

对外效果是统一的：

| 类别 | Nginx | FastAPI | 结果 |
| :--- | :--- | :--- | :--- |
| 公开业务接口 / 文档页 / 静态资源 | 放行 | 有对应路由 | 一致 |
| 公开单文件 `cosmetic_data.json` | 精确放行 | 有精确路由 | 一致（重启 FastAPI 后生效） |
| 背景原图、素材目录、字体、Logo | 403 拦截 | 未挂载，返回 404 | 两边都拦截，状态码不同但都不放行 |
| `/img/background` | 403 | 只允许本机访问 | 两边都限制公网访问 |
| 未注册路径 | 转给 FastAPI | 返回 404 | 无兜底静态目录 |

说明：

- Nginx 是公网入口的第一层白名单/黑名单；FastAPI 只挂载了 `server/static`，没有把 `assets/` 下任何目录挂载为静态目录，只有 `/assets/cosmetic/json/cosmetic_data.json` 的精确文件路由和 `/img/background` 的本机访问限制，形成第二层保险。
- `/img/background` 的本机判断依赖客户端地址和 Host；由于经过 FRP 后后端看到的客户端地址可能是本机回源，务必同时确保云安全组/防火墙不对外暴露 `60705`。
- 当前部署若后端尚未重启加载最新路由，公开 JSON 路径会先返回 `404`；Nginx 改动生效后，其余敏感路径应立即返回 `403`。

---

## 六、Cloudflare DNS 与反代配置

### 6.1 DNS 记录规划

在 Cloudflare 的 `example.com` 区域中按需添加一条或两条 A 记录，均指向公网中转机公网 IP（脱敏为 `<QINGSHAN_PUBLIC_IP>`）：

| 类型 | 名称 | 内容 | 代理状态 | 用途 |
| :--- | :--- | :--- | :--- | :--- |
| A | `skykid-height-cosmetic-image` | `<QINGSHAN_PUBLIC_IP>` | DNS Only（灰云，`proxied: false`） | 国内直连低延迟备用线，TTL 可设 60 秒 |
| A | `cf-skykid-height-cosmetic-image` | `<QINGSHAN_PUBLIC_IP>` | Proxied（橙云，`proxied: true`） | Cloudflare 保护主线，隐藏源站 IP |

补充建议：

- 直连 HTTPS 与 Cloudflare 反代可按需二选一：
  - 只用直连 HTTPS：只需灰云（DNS Only）记录或普通 A 记录，Nginx 与 Let's Encrypt 证书仍按本文配置，不需要 Cloudflare 代理。
  - 只用 Cloudflare 反代：只需橙云（Proxied）记录，真实源站 IP 不直接暴露，但仍需源站 Nginx HTTPS 与证书，Cloudflare SSL/TLS 选择 **Full (strict)**。
  - 两条都用：按上表同时添加两条记录，主线推荐 `cf-` 域名，直连域名作为备用。
- Cloudflare SSL/TLS 模式建议选择 **Full (strict)**，源站使用上面签发并覆盖所用域名的 Let's Encrypt 证书。
- 直连域名设置为灰云后，真实源站 IP 会暴露在 DNS 中；主要对外推荐使用 `cf-` 域名，直连域名作为备用线路。
- 若使用 `certbot` HTTP-01 验证遇到 Cloudflare 代理影响，可保留直连域名灰云用于验证，或改用 Cloudflare DNS-01（`certbot-dns-cloudflare`）签发。

### 6.2 如何申请 Cloudflare API Token 让 Agent 协助配置域名 / CF

推荐创建**最小权限的 API Token**，不要使用拥有账号全权限的 Global API Key。流程如下：

1. 打开 Cloudflare 控制台 → 右上角头像 → **My Profile / 我的个人资料** → **API Tokens**，或直接访问：
   <https://dash.cloudflare.com/profile/api-tokens>
2. 点击 **Create Token / 创建令牌**。
3. 选择模板 **Edit zone DNS / 编辑区域 DNS**，点击 **Use template / 使用模板**。
4. 按下面配置权限：
   - **Token name**：例如 `skykid-dns-edit`
   - **Permissions**：`Zone` → `DNS` → `Edit`（模板默认即为该项）
   - **Zone Resources**：`Include` → `Specific zone` → 选择 `example.com`
   - 其他 TTL / IP 限制保持默认或按需配置
5. 点击 **Continue to summary**，确认只对目标域名有 DNS 编辑权限后点击 **Create Token**。
6. 页面只展示一次 Token，立即复制保存，**不要提交到 Git、不要粘贴进 README 或聊天记录**。

同时获取 **Zone ID**：

- Cloudflare 控制台 → 进入域名 `example.com` 概览页 → 右侧 **API** 区域 → **Zone ID / 区域 ID**（32 位字符串）。

将凭据交给 Agent 时建议：

- 用临时环境变量传入，例如 PowerShell：
  ```powershell
  $env:CLOUDFLARE_API_TOKEN = "<你的API_Token>"
  $env:CF_ZONE_ID = "<你的Zone_ID>"
  ```
  或让 Agent 读取本机被 `.gitignore` 忽略的临时凭据文件；不要把 Token 写进仓库、脚本或文档。
- 任务完成后可在 Cloudflare 控制台撤销或轮换该 Token。

Agent 可通过 Cloudflare API 幂等创建 / 更新 DNS 记录，例如：

```bash
# 创建 cf- 域名（橙云代理）
curl -sS -X POST "https://api.cloudflare.com/client/v4/zones/${CF_ZONE_ID}/dns_records" \
  -H "Authorization: Bearer ${CLOUDFLARE_API_TOKEN}" \
  -H "Content-Type: application/json" \
  --data '{
    "type": "A",
    "name": "cf-skykid-height-cosmetic-image",
    "content": "<QINGSHAN_PUBLIC_IP>",
    "ttl": 1,
    "proxied": true
  }'

# 创建直连域名（灰云，DNS Only）
curl -sS -X POST "https://api.cloudflare.com/client/v4/zones/${CF_ZONE_ID}/dns_records" \
  -H "Authorization: Bearer ${CLOUDFLARE_API_TOKEN}" \
  -H "Content-Type: application/json" \
  --data '{
    "type": "A",
    "name": "skykid-height-cosmetic-image",
    "content": "<QINGSHAN_PUBLIC_IP>",
    "ttl": 60,
    "proxied": false
  }'
```

如果记录已存在，先查询记录 ID 再走 `PUT/PATCH /zones/${CF_ZONE_ID}/dns_records/<RECORD_ID>` 更新，避免重复创建。

---

## 七、验收检查

```bash
# 内网本机 FastAPI
curl -sS -o /dev/null -w '%{http_code}\n' http://127.0.0.1:60704/

# 公开装扮映射 JSON（应返回 200 且 Content-Type 为 application/json；若返回 404 请先重启 FastAPI 加载路由）
curl -sS -o /dev/null -w '%{http_code}\n' https://skykid-height-cosmetic-image.example.com/assets/cosmetic/json/cosmetic_data.json
curl -sS -o /dev/null -w '%{http_code}\n' https://cf-skykid-height-cosmetic-image.example.com/assets/cosmetic/json/cosmetic_data.json

# 公网直连备用线（启用时检查，应返回 200，响应头 Server 包含 nginx）
curl -sS -o /dev/null -w '%{http_code}\n' https://skykid-height-cosmetic-image.example.com/

# 公网 Cloudflare 主线（启用时检查，应返回 200，响应头含 Server: cloudflare 与 cf-ray）
curl -sS -o /dev/null -w '%{http_code}\n' https://cf-skykid-height-cosmetic-image.example.com/

# 敏感路径应被 Nginx 拦截返回 403（两条线路都启用时两个域名都检查）
for p in /img/background /assets/background/ /assets/cosmetic/image/ /assets/cosmetic/json/other.json /assets/logo/ /assets/fonts/LXGWWenKaiMono-Regular.ttf; do
  echo "$p -> $(curl -sS -o /dev/null -w '%{http_code}' https://skykid-height-cosmetic-image.example.com$p)"
done

# 检查允许来源的 CORS 响应头
curl -sS -D - -o /dev/null -H 'Origin: https://vincentzyuapps.github.io' \
  https://cf-skykid-height-cosmetic-image.example.com/ | tr -d '\r' | grep -iE '^HTTP/|^access-control|^vary:'

# 查看 CF 线路响应头
curl -sS -I https://cf-skykid-height-cosmetic-image.example.com/ | tr -d '\r' | grep -iE 'HTTP/|server:|cf-ray|cf-cache-status'
```

确认项：

- 已启用线路的域名 HTTPS 均正常返回 `200`（直连与 CF 反代二选一时，只检查对应域名即可）。
- 公开 JSON 路径返回 `200` 且为 `application/json`；其余 `/assets/cosmetic/...` 返回 `403`。
- `cf-` 域名响应包含 `Server: cloudflare` 与 `cf-ray`；直连域名响应来自 Nginx（当前会显示 `nginx/1.22.1`）。
- `/img/background`、`/assets/background`、`/assets/cosmetic`（除精确 JSON）、`/assets/logo`、`/assets/fonts` 均返回 `403`。
- 允许的 Origin（如 `https://vincentzyuapps.github.io`）才会返回 `access-control-allow-origin`，且 Nginx 不重复添加 CORS 头。
- Nginx 证书 SAN 包含已启用的域名（两条线路都启用时同时覆盖两个域名）；`certbot.timer` 正常启用，建议以 `certbot renew --dry-run` 验证续期。
- 作者线上默认 API 地址即开头列出的 Cloudflare 主线域名，VitePress 文档站与 Koishi 插件默认使用该地址；自行部署时按自己的域名调整客户端配置。

---

## 八、维护与回滚备忘

- 修改 Nginx、`frpc.ini`、`frps.ini` 前均先做精确到秒的备份：`xxx.bak.YYYYMMDD_HHMMSS`。
- 变更顺序建议：先确认内网 `60704` 正常 → 确认 FRP `60705` 连通 → 改 Nginx 并 `nginx -t` 重载 → 最后调整 Cloudflare DNS / 代理开关。
- 回滚时恢复对应备份配置并重载 Nginx / 重启对应 FRP 实例；涉及 FRP 旧线路时不要影响其他端口的既有隧道。
- 不在文档、提交或日志中写入任何 Token、密码、私钥、Cloudflare 凭据或公网服务器真实 IP。

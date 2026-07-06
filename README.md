# 🌌 skykid-height-cosmetic-image-draw-api

光遇身高和装扮查询出图 API。项目已整理为 FastAPI + Uvicorn 结构，资源目录在 `assets/`，运行配置示例在 `config/config.example.yaml`。

## 🐍 Python 版本

`Python >= 3.11`，推荐 `3.13.x`。

## 🚀 使用步骤

步骤一：创建虚拟环境

推荐使用 `uv` 和 Python 3.13：

```bash
uv venv --python 3.13
```

步骤二：安装依赖

方式一，按 `requirements.txt` 安装：

```bash
uv pip install -r ./requirements.txt
```

方式二，手动安装核心依赖：

```bash
uv pip install fastapi "uvicorn[standard]" jinja2 pillow requests PyYAML
```

步骤三：复制配置文件

默认不提交本地运行配置。首次使用时复制示例配置：

```bash
cp ./config/config.example.yaml ./config/config.yaml
```

`config/config.yaml` 已写入 `.gitignore`，可以按本机环境自由修改。

配置项和资源相对路径说明见 [config/config.example.yaml](./config/config.example.yaml) 内注释。

步骤四：启动服务

默认端口是 `60704`：

```bash
uv run python -m uvicorn src.main:app --host 0.0.0.0 --port 60704
# 如果需要watch文件自动重启：
uv run python -m uvicorn src.main:app --host 0.0.0.0 --port 60704 --reload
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

随机返回一张背景原图：

```bash
GET /img/background
```

示例：

```bash
http://127.0.0.1:60704/img/render?bg_x=640&bg_y=360&body_name=9501707&body-txt_name=true
```

## ✅ 开发验证

检查 Python 文件是否存在语法错误：

```bash
uv run python -m compileall ./src
```

`compileall` 是 Python 标准库命令，只做编译检查，不等同于接口测试。

## 📁 目录结构

```bash
.
├── assets/
│   ├── background/          # 背景图，原 bg
│   ├── cosmetic/            # 装扮资源，原 image
│   │   ├── image-id/
│   │   ├── image-txt/
│   │   └── json/
│   │       └── cosmetic_data.json
│   ├── fonts/
│   │   └── LXGWWenKaiMono-Regular.ttf
│   └── logo/
│       └── selected/        # 原 lastimage，现在叫 selected
├── config/
│   ├── config.example.yaml  # 示例配置，提交到 git
│   └── config.yaml          # 本地配置，不提交
├── templates/
│   ├── index.html
│   ├── koishi_query_doc.html
│   ├── params_doc.html
│   └── preview.html
└── src/
    ├── assets.py
    ├── config.py
    ├── draw.py
    ├── image.py
    ├── main.py
    ├── param_docs.py
    ├── params.py
    ├── renderer.py
    ├── schemas.py
    └── text.py
```

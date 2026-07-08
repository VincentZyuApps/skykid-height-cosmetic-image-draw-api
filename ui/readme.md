# 光遇装扮 JSON 工具

这是一个 PyQt 图形工具，用来扫描 Steam 版《光·遇》客户端资源，对比本项目的 `assets/cosmetic/json/cosmetic_data.json`，编辑缺失装扮名称，导出预览 JSON，并把确认后的差量追加写入正式 JSON。

Python 文件名保持为单词形式：`main.py`、`config.py`、`extractor.py`、`store.py`。

## 安装和启动

在当前 `ui` 目录下运行：

```bash
uv pip install -r ./requirements.txt
uv run python ./main.py
```

## 配置

可以复制示例配置：

```bash
copy ./gui.example.config.toml ./gui.config.toml
```

也可以直接在图形界面里填写路径，然后点击“保存配置”，程序会生成或更新 `gui.config.toml`。

## 使用流程

1. 选择 Steam 版《光·遇》客户端目录，例如 `G:/GGames/Steam/steamapps/common/Sky Children of the Light`。
2. 选择本项目的 `assets/cosmetic/json/cosmetic_data.json`。
3. 点击“分析客户端”。
4. 使用分页标签查看数据：
   - “全部装扮”：当前 JSON 里已有的装扮。
   - “差量待处理”：客户端 `NpcDefs.json` 中存在，但当前 JSON 里缺失的装扮。
   - “预览变更”：当前 JSON 加上当前差量后的预览结果。
5. 在“差量待处理”表格里编辑 `name_cn` 和 `name_en`。
6. 点击“导出预览 JSON”，写出 `ui/output/cosmetic_data.preview.json`。
7. 点击“写入差量到正式 JSON”，程序会先备份当前 JSON，再追加写入差量。

图形工具只会自动追加来自 `NpcDefs.json` 的明确数字 ID 数据。`Localizable.strings` 中提取到的名称候选只作为参考显示，不会自动写入。

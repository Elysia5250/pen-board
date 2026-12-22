# 给 Agent 的 pen-board 安装指南

用户请你安装时，完成以下步骤并交付一页可打开的样张。使用内置笔迹即可，无需用户提供手稿。

## 1. 确认安装位置

先检查当前 Agent 是否已经安装了 `pen-board`。已有安装就跳到第 3 步，保留 `assets/hand.json`、用户脚本和本地修改。目录冲突时先说明情况，避免覆盖或重复安装。

- **Codex** 使用 `$CODEX_HOME/skills/pen-board`。未设置 `CODEX_HOME` 时使用 `~/.codex/skills/pen-board`。
- **其他 Agent** 使用其支持的技能目录。若只支持运行 Python，在用户工作区独立安装，交付时说明如何运行脚本。

执行命令前，将变量 `D` 设为选定的 `pen-board` 目录的绝对路径。

## 2. 首次安装

来源为 [Elysia5250/pen-board](https://github.com/Elysia5250/pen-board) 的 `main` 分支。**仓库根目录就是技能目录**。

- 若有 Codex 的 `skill-installer`，调用其 `install-skill-from-github.py`，参数为 `--repo Elysia5250/pen-board --path . --name pen-board`。
- 也可以执行 `git clone --depth 1 https://github.com/Elysia5250/pen-board.git "$D"`。如果下载 ZIP，把解压后顶层文件夹里的内容放进 `$D`。

确认 `$D/SKILL.md`、`$D/scripts/formula.py` 和 `$D/assets/hand.json` 都存在。阅读 [SKILL.md](SKILL.md) 了解日常调用方式。

## 3. 检查 Python 环境

优先复用已安装的依赖。按 `SKILL.md` 选择解释器，用 `-c "from formula import page, publish"` 替换命令中的 `页面.py` 测试导入。例如，macOS / Linux 上没有 `.venv` 时可运行 `sh "$D/scripts/ink" -c "from formula import page, publish"`。

导入成功就直接试写。缺少依赖时按系统选择下面一组命令，推荐 Python 3.12。若已有 `.venv`，只执行第二行。

**macOS / Linux**

```sh
python3 -m venv "$D/.venv"
"$D/.venv/bin/python" -m pip install -r "$D/scripts/requirements.txt"
```

**Windows PowerShell**

```powershell
py -3 -m venv "$D\.venv"
& "$D\.venv\Scripts\python.exe" -m pip install -r "$D\scripts\requirements.txt"
```

## 4. 试写和交付

1. 在技能目录之外新建空的试写目录，将 [README](README.md) 中的 Python 示例以 UTF-8 保存为 `notes.py`，从试写目录按 `SKILL.md` 运行它。
2. 确认 `output/notes.pdf` 能打开、`output/notes.json` 包含笔画，查看 `output/notes.png` 中的「求和」、积分上下限和根式。
3. 给用户看 PNG，附上 PDF、安装位置和下次调用示例。若环境限制导致某一步无法完成，说明卡在哪一步和已完成的部分。

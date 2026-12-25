# 给 Agent 的 pen-board 安装指南

用户请你安装时，完成以下步骤并交付一页可打开的样张。使用内置笔迹即可，无需用户提供手稿。

## 1. 确认安装位置

分别检查 `pen-board` 和 `pen-learn`，只安装用户需要且缺少的技能。保留 `assets/hand.json`、用户脚本、本地修改和个人风格目录。目录冲突时先说明情况，避免覆盖或重复安装。

- **Codex** 使用 `$CODEX_HOME/skills/pen-board`。未设置 `CODEX_HOME` 时使用 `~/.codex/skills/pen-board`。
- **其他 Agent** 使用其支持的技能目录。若只支持运行 Python，在用户工作区独立安装，交付时说明如何运行脚本。

执行命令前，将变量 `D` 设为选定的 `pen-board` 目录的绝对路径。

## 2. 安装画板和可选的笔迹学习技能

来源为 [Elysia5250/pen-board](https://github.com/Elysia5250/pen-board) 的 `main` 分支。仓库根目录是画板，`pen-learn/` 是独立的学习技能。仅在工作区运行 Python 时可以保持原目录结构。

- 用 Codex 的 `skill-installer` 调用 `install-skill-from-github.py`，参数为 `--repo Elysia5250/pen-board --path . --name pen-board --dest <临时目录>`。也可以把仓库浅克隆或解压到临时目录。
- 从临时副本安装两项技能时，把根目录内容复制到 `$D`，排除 `.git` 和 `pen-learn`。将 `pen-learn` 复制到与 `$D` 平级的技能目录，即 `$D/../pen-learn`。两份 `SKILL.md` 各自位于对应的技能根目录。
- 只补装学习技能时，可直接用安装器参数 `--repo Elysia5250/pen-board --path pen-learn`。检查已有画板的 `SKILL.md` 是否包含 `stylebook.py`。若缺少且用户要求接入，只合并新版的「陌生字的风格」一节。

确认 `$D/SKILL.md`、`$D/scripts/formula.py`、`$D/scripts/delivery.py` 和 `$D/assets/hand.json` 都存在。阅读 [SKILL.md](SKILL.md) 了解日常调用方式。

## 3. 检查 Python 环境

优先复用已安装的依赖。按 `SKILL.md` 选择解释器，用 `-c "from formula import deliver, page, publish"` 替换命令中的 `页面.py` 测试导入。例如，macOS / Linux 上没有 `.venv` 时可运行 `sh "$D/scripts/ink" -c "from formula import deliver, page, publish"`。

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

装了学习技能时，用同一 Python 解释器运行学习技能目录下的 `scripts/stylebook.py hint 星=上下,上日,下生`，确认能读取参考。安装验证只用只读查询，不执行 `save` 或 `undo`。

1. 在技能目录之外新建空的试写目录，将[手动安装和试写](README.md#手动安装和试写)中的 `publish` 示例以 UTF-8 保存为 `notes.py`，从试写目录按 `SKILL.md` 运行它。安装测试只在试写目录中生成文件。
2. 确认 `output/notes.pdf` 能打开、`output/notes.json` 包含笔画，查看 `output/notes.png` 中的「求和」、积分上下限和根式。
3. 给用户看 PNG，附上 PDF、安装位置和下次调用示例。若环境限制导致某一步无法完成，说明卡在哪一步和已完成的部分。

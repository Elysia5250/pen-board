# pen-board · 工科手写板

用 Python 在 A4 白纸上写公式、排中文短句、画工程图。画板将笔画轨迹绘制成矢量 PDF，同时导出逐页 PNG 和可再次编辑的 JSON。可以在本地独立运行，也可以作为 Codex 技能使用。

![内置笔迹示例，包含中文、积分和分式](references/gestures.png)

## 从一页纸开始

在仓库根目录创建虚拟环境，安装依赖。以下示例使用 Python 3.12。

**macOS / Linux**

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r scripts/requirements.txt
```

**Windows PowerShell**

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r scripts\requirements.txt
```

把下面的代码保存为仓库根目录的 `notes.py`。

```python
from formula import page, publish

s = page()
s.row(74, 78, 1.06).t("求和").space(16).t("X=").sigma("n=0", "N-1").t("x(n)")
s.row(101, 177).expr("E_s=").integral("0", "T_s").expr("s^2(t)dt")
s.row(93, 270).expr("P_b=Q(").root("2E_b", "N_0").t(")")
publish("output/notes", s)
```

在 macOS 或 Linux 运行以下命令。

```sh
PEN_PYTHON="$PWD/.venv/bin/python" ./scripts/ink notes.py
```

在 Windows PowerShell 直接使用虚拟环境中的 Python。

```powershell
$env:PYTHONPATH = (Resolve-Path .\scripts).Path
.\.venv\Scripts\python.exe notes.py
```

打开 `output/notes.pdf` 看矢量页，或查看 `output/notes.png`。笔迹保存在 `output/notes.json`。要生成多页，给每页新建一个 `page()`，然后调用 `publish("output/book", [s1, s2])`。重复使用同一输出名会覆盖文件。

## 书写要点

- 用 `.t()` 写普通文字，用 `.expr()` 写上下标和根式。多个字符组成的根式写成 `√{10}`。上下分式用 `.frac("a", "b")`。
- 内置字形有限。用 `s.missing("待写内容")` 检查缺字，再按[自由运笔说明](references/pen.md)用 `s.define()` 补写。新增字形只影响当前页面。
- 用 `s.line()` 和 `s.b.pen()` 画图，用 `s.label()` 写图注。导出时会检查页面边界与文字间距，字形、数学含义和图注归属仍需人工复核。
- [SKILL.md](SKILL.md) 介绍了书写接口、页面坐标和校对流程。

## 运行测试

从 Git 克隆仓库，按上面的步骤安装依赖。在 macOS 或 Linux 运行以下命令。

```sh
PEN_PYTHON="$PWD/.venv/bin/python" ./scripts/ink -m unittest discover -s tests
```

Windows PowerShell 沿用前面的 `PYTHONPATH` 设置，执行 `.\.venv\Scripts\python.exe -m unittest discover -s tests`。

# pen-board · 工科手写板

用 Python 在 A4 白纸上写公式、排中文短句、画工程图。正式导出默认每题一页，整份作业合为一个矢量 PDF。可以在本地独立运行，也可以作为 Codex 技能使用。

**第一次用？** [从安装到第一份 PDF，逐步跟着做](START_HERE.md) · [打开第二版笔迹采样单](pen-learn/assets/sample.pdf)

![内置笔迹示例，包含中文、积分和分式](references/gestures.png)

## 让 AI 帮我装

在 Codex 里打开一个工作文件夹，把下面整段复制进聊天框。也可以发给能在你电脑上读写文件、运行命令的其他 AI 助手。

```text
请按下面的指南帮我安装 pen-board 和 pen-learn，保留已有笔迹和本地修改。
https://raw.githubusercontent.com/Elysia5250/pen-board/main/INSTALL.md
装好后请试写一页，给我看预览图，并告诉我以后怎么调用。
```

看到安装样张后，在 Codex 新建对话，发下面这段。这个例子不用上传附件。

```text
用 $pen-board 手写两题，写出过程。第一题求 1 到 100 的整数和，第二题求 x² 在 0 到 1 上的定积分。文件名用「第一次试写」，写完给我 PDF 链接。
```

你会得到一份两页的 PDF，默认保存在 `~/Documents/pen-board/第一次试写.pdf`。首次导出会自动创建文件夹。同名时加 ` (2)`、` (3)` 等序号，保留旧稿。也可以直接告诉 Codex「两题合一页，另存一张 PNG」。[查看导出选项](#正式导出)。

## 让新字沿用自己的书写习惯

画板自带笔迹，直接使用即可。想让 Agent 补写陌生字时参考自己的字迹，可以用一页已有手稿，或照着 [A4 采样单](pen-learn/assets/sample.pdf) 按平时的速度写一遍。

只采中文写第 01–03 行，共 56 字。数字与符号在第 04–06 行，工科公式在第 07–09 行，可以按需选写。后六行中的数字、字母和数学符号各出现至少三次，方便比较同一符号的自然变化。写好后把照片或扫描件连同下面这句话发给 Agent。

> 用 `$pen-learn` 学习这页手稿，保存为以后补写陌生字时的参考。

[笔迹学习技能](pen-learn/SKILL.md) 由 Agent 归纳书写习惯和部件写法，保存到本机的 `~/.pen-board/style.json`。日常补字只查询已保存的参考。已有字形和模型权重保持不变。需要撤回时，告诉 Agent「用 `$pen-learn` 撤销上次学习」。

## 模型试写

六款模型用同一套笔迹写了三道通信原理题。最后一轮盲评中，两份获认可的三页稿从读题到交稿分别用了 **83.60 秒** 和 **87.92 秒**。每种配置只测了一次。

[查看五轮试写和计时数据](https://github.com/Elysia5250/pen-board/tree/main/benchmarks)，可以先看中文、公式和星座图，再展开模型对应表。

## 手动安装和试写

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

打开 `output/notes.pdf` 看矢量页，或查看 `output/notes.png`。笔迹保存在 `output/notes.json`。试写沿用原有的 `publish`，在工作目录生成三种文件，重复使用同一输出名会覆盖文件。安装试写不会在文稿目录中留下样张。

## 正式导出

每题建一个 `page()`，按顺序一次传给 `deliver`。下面的示例会生成一份三页 PDF，并打印实际保存路径。

```python
from formula import deliver, page

q1, q2, q3 = page(), page(17), page(23)
q1.row(70, 80).t("1.").space(16).expr("E_s=").integral("0", "T_s").expr("s^2(t)dt")
q2.row(70, 80).t("2.").space(16).expr("P_s=").frac("E_s", "T_s")
q3.row(70, 80).t("3.").space(16).expr("P_b=Q(").root("2E_b", "N_0").t(")")
print(deliver("通信原理_公式练习", [q1, q2, q3]))
```

按需要给 `deliver` 添加关键字参数。单题也可直接传一个 `page()` 对象。

| 需求 | 参数 |
| --- | --- |
| 只要每页图片 | `formats="png"` 或 `formats="jpg"` |
| 整份 PDF 和逐页图片 | `formats=("pdf", "png")` |
| 保留可编辑笔迹 | `formats=("pdf", "json")` |
| 每页两题，末页可少一题 | `pagination=2` |
| 第一题独占一页，后两题合页 | `pagination=[1, 2]` |
| 另存到指定目录 | `directory="output/final"` |

多页图片和笔迹文件按页加 `-01`、`-02` 等后缀。合页只上下平移笔迹，空间不足时提示调整分组。长题可在推导步骤之间另建续页，例如 `deliver("推导", [q1, q2a, q2b])`。手动指定每页数量时，合计应等于传入的页面数。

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

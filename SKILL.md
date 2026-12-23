---
name: pen-board
description: 在 A4 白纸上模拟手写工科笔记、数学推导、少量中文和工程图，生成矢量 PDF、PNG 及可编辑的笔迹。适用于手写、绘图或修改已有笔迹的请求。
metadata:
  version: "5.0.0"
---

# 工科手写板

日常书写沿用已保存的潦草笔迹。无需原始手稿。新字只在当前页补写。学习和修改长期笔迹是独立任务，只有用户明确要求时才进行。

## 书写

把页面脚本保存在任务目录，从该目录运行，输出路径相对当前工作目录。下文的 `$D` 是本技能根目录的绝对路径。

- macOS / Linux 用 `sh "$D/scripts/ink" 页面.py`。若安装时创建了 `.venv`，用 `PEN_PYTHON="$D/.venv/bin/python" sh "$D/scripts/ink" 页面.py`。
- Windows PowerShell 在当前进程设置 `$env:PYTHONPATH = Join-Path $D 'scripts'`，再运行 `& "$D\.venv\Scripts\python.exe" 页面.py`。若未创建虚拟环境，使用已验证的 Python。
- 缺少依赖时参照[安装指南](INSTALL.md)检查 Python 环境。

```python
from formula import page, publish

s = page()
s.row(74, 78, 1.06).t('求和').space(16).t('X=').sigma('n=0', 'N-1').t('x(n)')
s.row(101, 177).expr('E_s=').integral('0', 'T_s').expr('s^2(t)dt')
s.row(93, 270).expr('P_b=Q(').root('2E_b', 'N_0').t(')')
print(publish('output/notes', s))
```

- 每页新建 `page(phase=11)`，可换整数使落笔节奏错开。纸面宽 1000、高约 1414，左上为原点，向右向下为正，四边通常留 50–85。
- `s.row(x,y,z=1,slope=-.008)` 的 y 是普通字符顶端，z 常用 0.94–1.1，负斜率略微上扬。字间紧凑，整行自然起伏。普通行相距约 55–75，有上下限或分式时放宽到 85–105。按语义断行，续行适当缩进。行内位置交给画板，勿逐字加抖动或额外空白。
- `.t('中文')` 按字面写，`.expr('W_N^{nk}')` 解析上下标。两者都忽略空格，逗号和句号用英文。停顿用 `.space(16)`，行末位置读 `r.right`。
- 数字 1 全部单直竖。分数均用 `.frac('T_s','2')`，指数内分式用 `.expfrac('-j','2π','N','nk')`。积分限用 `.integral(下限,上限)` 落在钩的右侧，求和用 `.sigma(下限,上限)`。在 `.expr` 和分子分母内可写 `√2` 或 `√{2-√2}`，分式外根号用 `.root('2','N_0')`。不要传入 LaTeX 或斜杠除法。
- 用 `s.missing('待写内容')` 找缺字。需要补笔势、画图或修改 JSON 时参阅[自由运笔](references/pen.md)。图上文字用 `s.label`，图形用 `s.line` 或 `s.b.pen`。

## 陌生字的风格

遇到缺字时，汇总本次缺字并拆出结构、部件和位置。先查同级技能目录 `$D/../pen-learn`，直接在仓库运行时也可用 `$D/pen-learn`。以实际学习技能目录为 `$L`，用已验证的 Python 一次查询整批，按需加 `--strokes` 看局部轨迹。

```sh
python3 "$L/scripts/stylebook.py" hint 星=上下,上日,下生 件=左右,左亻,右牛
```

只参考与新字相符的动作，换位时重排宽高、留白与进出笔。同部件缺例时借结构，再退到整体习惯。用 `s.define` 重写整字，检查辨识度，避免逐块贴轨迹。缺少工具或资料无效时沿用原补字法。普通书写不启动学习，不保存新风格。只有用户明确要求学习或恢复时才使用 `$pen-learn`。

## 校对与交付

`publish('output/notes', [s1, s2])` 自动检查图注与跨行间距，生成一份 PDF 和每页的 PNG、JSON。单页可直接传 s。选用新的输出名，避免覆盖已有文件。图注可整组小幅避让，正文和图形保持位置。若报告冲突，按页和行修改脚本。用 `s.b.preview('detail.png', box=(50,40,600,290), scale=2)` 放大查看局部。

打开最终 PNG 对照题面核查公式、小字、分数线、图注归属和分页。间距检查无法判断电路拓扑或标注的数学含义。给出 PDF 和 PNG，保留源脚本和 JSON 供修改。

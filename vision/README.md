# 固定机位视觉样例 ｜ Pitt 1500

[回到项目首页](../README.md) · [逐帧数据](data/frames.jsonl) · [可调用函数](tracking.py) · [回归测试](../tests/test_vision.py)

## 复核方式

在仓库根目录执行。验证环境为 Python 3.12、NumPy 2.3.5 和 OpenCV 4.14.0.94。

```bash
python -m pip install -r vision/requirements.txt
python -m vision.verify
python -m unittest discover -s tests -v
```

默认模式读取已保存的候选列表、选点和姿态关键帧，按帧重建并核对 [frames.jsonl](data/frames.jsonl)。示例中的 13 个未标帧保留空值。只有在相邻帧都标出了球心时才连线。测试通过表示数据、公式和示例输出相符。

| 可选命令 | 作用 |
|---|---|
| `python -m vision.preview` | 从逐帧记录生成 [preview.svg](preview.svg)，只需要标准库 |
| `python -m vision.verify --export new_frames.jsonl` | 将重建的记录写入新文件，跳过与现有 JSONL 的逐行比对 |
| `python -m vision.verify --video "/path/to/original.mp4"` | 对同一原片做 SHA-256 核对，重算两个回合的候选列表及第一分的辅助选点 |

原视频及其剪辑版本均不随仓库分发。最后一条命令只用于持有原片者的额外核验。不同解码器可能造成细微差异，转码、裁剪或变速后的文件无法用于该核验。

## 在另一段视频上提取候选

`motion_candidates` 对中心帧计算相邻帧中位背景差，再用连通域的灰度、大小筛选候选。以下最小例子用一个固定白点和一个暂时出现的亮点测试它。

```python
import numpy as np
from vision.tracking import motion_candidates

window = np.zeros((9, 40, 60), dtype=np.uint8)
window[:, 5:8, 5:8] = 255
window[4, 13:16, 29:32] = 180
print(motion_candidates(window, 4))
# [[30.0, 14.0, 180, 180, 9]]
```

真实输入使用连续、等尺寸的单通道 uint8 灰度图。可选的 `roi=(x0, y0, x1, y1)` 采用左闭右开边界。返回的每行依次为原图 x、y、最大灰度差的整数部分、区域最高亮度和像素面积。函数按峰值灰度差降序返回最多四个候选。返回空列表表示没有候选通过阈值。

默认设置与第二分一致。前后各四帧的窗口在 30 fps 时需要约 133 ms 的未来画面，这还没有计入计算耗时。新机位、球的像素尺寸和曝光变化都可能要求调参。

## 样例来源

### 第一分

[replay.py](replay.py) 在指定区域计算空间高斯差和相邻帧中位背景差，按组合得分取局部峰值，并用 5×5 邻域加权定位球心。[第一分候选](data/candidates1.json) 每行按 `[x, y, score]` 保存。原始算法的时间窗口在边界使用循环索引，此处保留该行为用于复现。

[第一分选点](data/firstball.json) 共 123 帧。其中 103 帧用手定窗口筛选候选，F10–14 和 F112–125 的 19 帧在单独指定的小区域重新计算质心，F111 直接给定坐标。F24、F59、F60 未标。

### 第二分

[第二分候选](data/candidates2.json) 来自四个分时段设定的搜索区，F255 仅参与背景估计。逐帧查看候选及连续性后，人工选择 [55 个球心](data/secondball.json)，38 个取第一名，17 个取第二名。F202–206、F215、F243–246 未标。

| 帧号 | 第一名 (x, y) | 最终保留 (x, y) |
|---|---|---|
| F193 | (282.8, 534.2) | (282.8, 534.2) |
| F194 | (265.3, 494.7) | (282.0, 525.0) |
| F195 | (280.7, 516.1) | (280.7, 516.1) |

两个回合的候选得分定义不同，不宜跨回合比较。选点过程使用了候选列表，不能把保留的球心作为评估同一检测器的独立真值。

## 逐帧字段

原片 512×910 像素，左上为原点，向右和向下分别为 x、y 正方向。下表描述 [frames.jsonl](data/frames.jsonl) 中的字段。仅在相应帧有数据时写入姿态、鞋位、手腕和拍头。

| 字段 | 含义 |
|---|---|
| `frame` / `t_s` / `point` | 从零开始的原片帧号、按 30 fps 计算的秒数、回合编号 |
| `ball_xy` / `ball_source` | 球心坐标和来源。空坐标表示未标，不能据此判定画面中没有球 |
| `candidate_rank` | 以保存精度匹配主要候选列表的排名，从 1 开始。空值表示未匹配 |
| `shoe_centers` / `shoe_source` | 球员本人左鞋 x、y 和右鞋 x、y。根据暗色区域与画面估点，部分帧复用坐标 |
| `horizontal_gap_px` | 两只鞋中心的横坐标差绝对值。投影重合时两脚仍可能有前后距离 |
| `joints` / `joint_source` | 双肩、双髋、双膝、双踝、双肘共十点。标记为手标关键帧或线性插值 |
| `manual_wrist` / `manual_racket` | 16 帧手腕和 25 帧拍头的手工估点 |
| `tilt_deg_2d` | F105 和 F114 的肩髋中线相对画面竖线的无符号夹角，单位为度 |

[pose.py](pose.py) 的 37 个手标关键帧来自 600×440 局部画面，导出时用 `x/2 + 152` 和 `y/2 + 446` 换回原图坐标。插值仅覆盖 F60–120 与 F226–248。每对关节按标注顺序排列，转身遮挡时无法保证解剖左右身份。角度不能直接用于估算三维重心或受力。[双鞋数据](data/shoes.json) 覆盖 65 帧，其中最初 21 帧共用同一组坐标。

## 原始制作记录

[reference/](reference/) 保存了剪辑时的代码片段，使用文本扩展名以免被误导入。它们依赖制作时的文件布局、字体和媒体，仅供查阅。运行入口请使用上文的 Python 模块。

- [落区计算](reference/landing.py.txt) 使用手选的球台四角和估计弹台位置做平面映射。空中球的二维投影不能直接当作弹台位置。
- [临近帧差分](reference/temp.py.txt) 和 [坐标记录](reference/emit.py.txt) 展示第二分从候选到手选的过程。
- [复盘绘制](reference/film.py.txt) 包含骨架、拍头轨迹、俯视示意及目标动作的绘制逻辑，目标动作是教学示意。

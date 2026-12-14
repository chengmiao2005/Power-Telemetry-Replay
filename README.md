# 电源遥测缺帧回放与能量估算

[![Verify MATLAB exports](https://github.com/chengmiao2005/Power-Telemetry-Replay/actions/workflows/check.yml/badge.svg?branch=main)](https://github.com/chengmiao2005/Power-Telemetry-Replay/actions/workflows/check.yml)　**[在线演示](https://chengmiao2005.github.io/Power-Telemetry-Replay/)** · [English](README.en.md) · [MATLAB 源码](matlab/replay_energy.m) · [Python 回放](tests/replay_csv.py) · [数据格式](docs/method.md)

**只丢 2% 的帧，能量会算错多少？** 在这段合成记录中，丢掉稳态的 20 ms，线性插值恰好正确。缺口若覆盖整个负载脉冲，估算值就会从 **12.696 J 降至 12.000 J，低估 5.48%**。把缺口向前移 20 ms，结果又会变成高估。

[![上图为缺失的负载脉冲，下图为同样长的缺口移到不同位置后产生的能量误差](docs/gap_effect.svg)](https://chengmiao2005.github.io/Power-Telemetry-Replay/)

**对比波形**　[稳态缺帧](https://chengmiao2005.github.io/Power-Telemetry-Replay/#start=100&gap=20) · [紧邻上升沿](https://chengmiao2005.github.io/Power-Telemetry-Replay/#start=430&gap=20) · [完全遮住脉冲](https://chengmiao2005.github.io/Power-Telemetry-Replay/#start=450&gap=20) · [隐藏缺口真值](https://chengmiao2005.github.io/Power-Telemetry-Replay/#start=450&gap=20&truth=0)

图中下半部分展示 400–500 ms 内的 101 个起点。[完整扫描表](docs/sweep.csv)包含所有位置。在线演示支持拖动缺口、点击曲线和复制地址分享当前场景。也可下载 [HTML 文件](docs/index.html) 在本地打开。

## 一个脉冲，两种方向的误差

这段 1 秒的记录共 1,000 帧，每帧代表 1 ms。负载通常为 12 W，在第 450 至 469 ms 升至 46.8 W，随后回到 12 W。删掉连续 20 帧，用缺口两侧的功率做线性插值。

| 丢失的采样时刻 | 缺口两侧的功率 | 插值后总能量 | 相对误差 |
| --- | --- | ---: | ---: |
| 100–119 ms，位于稳态 | 12 W → 12 W | 12.696 J | 0.00% |
| 430–449 ms，紧邻上升沿 | 12 W → 46.8 W | 13.044 J | +2.74% |
| 450–469 ms，覆盖完整脉冲 | 12 W → 12 W | 12.000 J | −5.48% |

### 两条真值曲线，留下同一份记录

构造第二条全程 12 W 的曲线，真实能量为 12.000 J。从两条曲线中都删掉 450–469 ms 后，剩余 980 帧逐行相同。此时从已收到的帧无法判断脉冲是否发生。脚本在回放前用 `isequal` 核对两份输入，完整曲线只供评估使用。

本例假设每个缺失区间的平均功率位于 0–75 W，且有效读数准确。980 帧给出 11.760 J，20 帧缺口最多再贡献 1.500 J。程序保留 **11.760–13.260 J** 的可行范围并标记缺测。这个范围依赖上述假设，不表示统计置信度。

## 用自己的 CSV 回放

只需 Python 3.10+ 标准库。在仓库根目录运行下面两条命令，比较同一份[乱序、重复和冲突帧样例](examples/mixed_capture.csv)在两种门限下的结果。

```bash
python tests/replay_csv.py examples/mixed_capture.csv --samples 32
python tests/replay_csv.py examples/mixed_capture.csv --samples 32 --max-gap 4 --trace
```

样例缺 9 格。默认门限 3 ms 时补上 5 格，剩余 4 格无法确定，`short_J` 返回 `null`。门限改为 4 ms 后，9 格都能补齐，估算为 0.6816 J。`--trace` 输出每个时间格的功率，`--max-gap 0` 可关闭限长插值。

CSV 表头为 `tick_ms,seq8,voltage_mV,current_mA`。采样间隔为 1 ms，8 位序号从 250 起算。`--samples` 要包含预期但未收到的首尾帧。接入其他记录前先核对[时间戳、量程和序号约定](docs/method.md)。

## 数据处理与回归测试

[MATLAB 核心函数](matlab/replay_energy.m) 接收按到达顺序排列的帧及预期总帧数，按设备时间重排，校验循环序号和量程，合并重复读数，隔离同一时刻的冲突读数。随后按 1 ms 区间对功率求和。

- **全插值对照**对两侧都有有效读数的缺口插值，不限制缺口长度。
- **限长插值**只补两侧存在读数且长度不超过设定值（默认 3 ms） 的缺口。仍有缺失时返回 `NaN`，同时给出有效观测能量和上下界。两种方法都不外推首尾。
- **交叉核算**用 Python 将电压、电流相乘得到整数微瓦。对矩形脉冲的位置扫描，另按缺口与脉冲的重叠长度和等差数列求和公式直接计算结果。

对每个长度，从第一个到最后一个合法起点逐毫秒移动缺口。共扫描 **3,976 组长度与起点组合**，另有 **14 个命名场景**，部分场景用于复查相同的边界条件。

| 连续缺口 | 所有起点 | 两侧均有读数 | 限长法给出点估计 | 全插值最大绝对误差 |
| ---: | ---: | ---: | ---: | ---: |
| 1 ms | 1,000 | 998 | 998 | 0.0174 J |
| 3 ms | 998 | 996 | 996 | 0.0522 J |
| 4 ms | 997 | 995 | 0 | 0.0696 J |
| 20 ms | 981 | 979 | 0 | 0.6960 J |

表中最大误差只统计有两侧读数的情形。3 ms 是示例门限。即使缺口只有 3 ms，靠近阶跃也会产生误差。限长法通过放弃部分点估计来标出信息不足的记录，同样会放弃某些本可正确插值的稳态片段。

[14 个命名场景](docs/directed.csv) · [扫描汇总](docs/summary.csv) · [输入约定、异常回放与计算方法](docs/method.md)

## 复现和交叉核算

使用基础 MATLAB（本地验证版本 R2024a）重新生成结果，再用 Python 核对 14 个场景、245 行轨迹和 3,976 组扫描数据。

```bash
matlab -batch "addpath('tests'); test_matlab; run_replay"
python -m unittest discover -s tests -v
python tests/check_results.py --fresh
```

只有 Python 时，执行上面的单元测试，再运行 `python tests/check_results.py` 核对仓库中的 MATLAB 输出。用 `--publish-local` 可将核对过的本地结果写入 `docs/`。GitHub Actions 运行 Python 检查，并用 Node.js 执行 `node --test tests/demo.test.cjs`，将演示结果与全部扫描记录比对。MATLAB 在本地运行。

### 在 MATLAB 中复用

```matlab
addpath('matlab')
frames = readmatrix('examples/mixed_capture.csv','NumHeaderLines',1);
r = replay_energy(frames,32);
disp([r.invalid_rows r.duplicates r.conflicts r.missing r.short_filled r.unresolved])
% Expected: 2  2  1  9  5  4
```

`replay_energy(frames,32,4)` 可将限长门限改为 4 ms。仓库使用自定义的合成记录，未接入真实设备。模型未覆盖采样抖动、通道偏差或电压电流采样不同步的情况。

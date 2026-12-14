# Power Telemetry Replay

[简体中文](README.md) · **[Interactive demo](https://chengmiao2005.github.io/Power-Telemetry-Replay/)** · [Offline HTML](docs/index.html) · [Sweep results](docs/summary.csv)

**Can losing 2% of the samples hide a load transient?** A synthetic one-second trace draws 12 W except for a 46.8 W pulse at 450–469 ms. The true energy is **12.696 J**. Move a single 20 ms gap and the error changes sign.

[![A 20 ms gap hides the entire pulse. The lower plot shows how interpolation error varies with the gap start time.](docs/gap_effect.svg)](https://chengmiao2005.github.io/Power-Telemetry-Replay/)

| Missing samples | Energy after linear interpolation | Error |
| --- | ---: | ---: |
| 100–119 ms, steady load | 12.696 J | 0.00% |
| 430–449 ms, just before the rising edge | 13.044 J | +2.74% |
| 450–469 ms, entire pulse | 12.000 J | −5.48% |

In the last case, the 980 surviving frames match a constant 12 W load exactly. Assuming accurate readings and 0–75 W per missing interval, the data support an energy range of **11.760–13.260 J**. Both traces fit.

## Replay rules

The [MATLAB estimator](matlab/replay_energy.m) orders frames by device time, removes duplicates and treats conflicting readings as missing. It interpolates power only between valid samples. The default policy fills gaps up to 3 ms and withholds the total if any gaps remain. The table uses unrestricted interpolation for comparison.

The [CSV example](examples/mixed_capture.csv) uses 1 ms intervals starting at tick zero, sequence numbers `(250 + tick_ms) mod 256`, and integer readings of 0–15,000 mV and 0–5,000 mA. Supply the expected sample count to preserve missing endpoints. All data are synthetic. The model assumes synchronized channels and excludes sampling jitter.

## Reproduce the results

Run from the repository root. Python 3.10+ uses the standard library. The [independent checker](tests/check_results.py) verifies 14 cases, 245 trace rows and 3,976 gap placements against the published MATLAB exports.

```sh
python -m unittest discover -s tests
python tests/check_results.py
python tests/replay_csv.py examples/mixed_capture.csv --samples 32 --trace
```

To regenerate the exports in `build/` with [MATLAB](run_replay.m) and verify them locally, run

```sh
matlab -batch "addpath('tests'); test_matlab; run_replay"
python tests/check_results.py --fresh
```

Use the interactive page or open the downloaded HTML file directly in a browser. Only the [demo regression tests](tests/demo.test.cjs) require Node.js. They compare the JavaScript calculations with every [sweep row](docs/sweep.csv).

```sh
node --test tests/demo.test.cjs
```

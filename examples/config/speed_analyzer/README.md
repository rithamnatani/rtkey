## speed_analyzer

This folder keeps the physical benchmark workspace:

- `data/` with the recorded transition timing data
- `movement_benchmark.py` as the benchmark-analysis script
- optional generated reports in `movement_benchmark_report.md` and `movement_benchmark_report.json`

## Run

From the repo root:

```powershell
uv run --no-project python examples/config/speed_analyzer/movement_benchmark.py
```

This writes:

- `examples/config/speed_analyzer/movement_benchmark_report.md`
- `examples/config/speed_analyzer/movement_benchmark_report.json`

The benchmark script is intentionally separate from the main `rtkey` analyzer. It analyzes measured physical timing data, not corpus-driven layout scores.

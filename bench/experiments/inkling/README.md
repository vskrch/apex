# Inkling 2 Mini vs existing open models (focused comparison)

Purpose: test whether Apex changes outcomes for a local 26B model on the same five blind tasks used in the main benchmark, and compare it side-by-side with the already-saved DeepSeek V4.1 Flash (free), Muse Ember 1.1 (free), SubQ Savant 1.4 (free) and Ornith 1.5 9B runs.

## Model configuration

`models.json` defines:

- Key `inkling-2-mini`
- Model `inkling-2-mini:latest` (Ollama, 26.4B, nvfp4)
- Backend `codex-ollama` (Codex CLI + ephemeral Ollama server)
- `think: false`, `ollama_context: 32768`, per-run timeout `1800 s`

The `think:false` loopback shim and ephemeral Ollama server are the same controls used for the saved Ornith 9B runs; they apply identically to both arms. No hidden tests, reference solutions or benchmark paths are copied into the agent workspace; grading is the same blind `bench/grade.py`.

## Run

```sh
python3 bench/harness.py \
  --models-file bench/experiments/inkling/models.json \
  --models inkling-2-mini --tasks all --arms with,without --jobs 1 \
  --out bench/results/inkling-vs-existing/runs \
  --logs bench/results/inkling-vs-existing/logs
```

To regenerate the 5-model comparison report and graphs, combine the saved main
runs with these runs (the report is reproducible from JSON):

```sh
mkdir -p /tmp/apex-combined-runs
ln -s "$PWD"/bench/results/runs/*.json /tmp/apex-combined-runs/
ln -s "$PWD"/bench/results/inkling-vs-existing/runs/*.json /tmp/apex-combined-runs/
python3 bench/analyze.py --runs /tmp/apex-combined-runs \
  --out bench/results/inkling-vs-existing \
  --models-file bench/experiments/inkling/models-combined.json
```

## Notes

- Results for all 5 tasks (10 cells; `hard-job-scheduler` with Apex timed out at 1,803 s though its workspace scored 10/10) are in `bench/results/inkling-vs-existing/` (`README.md`, `report.md`, `CODE_QUALITY.md`, `benchmark.json`, `graphs/`, `runs/`, `logs/`).
- `opencode-go/beam-contributor` was probed and works with existing OpenCode login, but it was not included here: running it inside the isolated benchmark harness would require pointing the agent at the user's real OpenCode data/credential store, which was declined. The isolated-auth path was not set up.
- Qwen: the saved main comparison includes `ornith-1.5:9b`, a Qwen3.5-architecture local model. A separate local Qwen3.8-27B run was not performed in this pass.

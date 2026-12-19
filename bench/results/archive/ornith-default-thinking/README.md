# Supplementary: local 9B with default Ollama thinking

`ornith-1.5-9b__without__hard-ledger-replay.json` and its transcript are the one
full run completed under Ollama's default thinking mode (Codex/Ollama, 1200 s cap):
the model finished `hard-ledger-replay` without Apex in 1089 s, scoring 12/12
criteria. Other default-thinking runs were too slow for a complete matrix, so
the main benchmark runs local 9B with Ollama `think:false` via a loopback shim
(matching Codex's declared `reasoning effort: none`) for both arms. This file is
kept for transparency and is not read by `bench/analyze.py`.

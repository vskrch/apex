# Graph Patterns & Failure Modes — Deep Dive

Load this when designing complex or novel graph workflows.

## Table of Contents

1. [The Diamond Data Flow](#the-diamond-data-flow)
2. [Verification Architecture](#verification-architecture)
3. [Anchor Node Types](#anchor-node-types)
4. [Fan-In Strategies](#fan-in-strategies)
5. [Cost Model](#cost-model)
6. [Graph vs Loop vs Chain](#graph-vs-loop-vs-chain)
7. [Failure Mode Catalog](#failure-mode-catalog)

---

## The Diamond Data Flow

```
INPUT (question/scope)
  │
  ├──→ Worker A (own context) ──→ structured output A
  ├──→ Worker B (own context) ──→ structured output B
  └──→ Worker C (own context) ──→ structured output C
                                       │
                                 REDUCE (code, not LLM)
                                 - dedupe, filter, normalize format
                                       │
                                 VERIFY (fresh subagent)
                                 - attack each finding
                                 - tag: confirmed / contested / drop
                                       │
                                 SYNTHESIZE (final subagent)
                                 - write answer from verified survivors
                                       │
                                    OUTPUT
```

### Key rules

- **Worker output contracts**: Every worker returns the same schema. Free-text walls can't be merged. Define the shape: `{finding, evidence, source, confidence}`.
- **Reduce is code**: Deduplication, filtering, sorting — no LLM needed. Deterministic and free.
- **Model allocation**: Cheap/fast models for workers. Strongest model for synthesis. Mid-tier for checkers.

---

## Verification Architecture

### Three-lens checking

| Lens | Question | Method |
|---|---|---|
| **Correctness** | Is the claim accurate? | Cross-reference independent sources |
| **Currency** | Is this current? | Check date, look for superseding info |
| **Source validity** | Does the source exist and say what's claimed? | Visit URL, verify quote |

### Checker isolation rules

1. Own context — blank conversation, receives only structured findings.
2. Adversarial framing — "your job is to find reasons this is wrong."
3. Binary output — `pass` or `fail` with reasoning. No "maybe."

### When to skip verification

- Pure code transforms where tests are the anchor
- Trivial lookups with obvious answers
- Time-critical tasks where verification latency exceeds value

---

## Anchor Node Types

| Type | Example | Why |
|---|---|---|
| Test execution | `npm test` passing | Binary, deterministic |
| Type checker | `tsc --noEmit` | Structural, LLM-independent |
| Linter | `biome ci .` | Rule-based |
| External API | Live database query | Ground truth |
| Frozen rules | "Never expose PII" | Can't be weakened by optimizer |
| Human review | The human gate | Ultimate anchor |

Place at least one anchor per graph. Prefer anchors at merge points.

---

## Fan-In Strategies

### Problem

100 worker outputs → one merge context → context window overflow.

### Layered fan-in

```
100 workers → 10 batches of 10 → 10 summarizers → 1 meta-summarizer → OUTPUT
```

- Batch size: 5-15 items per summarizer
- Summarizer output: fixed schema `{key_findings[], stats, exceptions[]}`
- Information loss is intentional — forces compression of what matters
- Exception propagation: each summarizer surfaces outliers explicitly

---

## Cost Model

```
Total ≈ (workers × worker_tokens × price) + (verifiers × tokens × price) + (1 × synth_tokens × strong_price)
```

| Lever | Effect |
|---|---|
| Cap total agents | Hard spend ceiling (default: 10) |
| Scope first run | Calibrate cost before widening |
| Cheap workers, strong synth | Workers = fast models, synthesis = best model |
| Code-level reduce | Zero tokens for dedup/filter |
| Early termination | Stop when 2 rounds find nothing new |

**Trade-off**: 5-worker diamond = ~5x tokens but ~1/5 wall-clock time vs chain.

---

## Graph vs Loop vs Chain

```
Single bounded job? → Single agent. Done.
All steps need previous output? → Chain. Loop if iterative.
2+ steps with no real edge? → Graph. Fan them out.
Iterative on one dimension? → Loop.
Iterative on multiple dimensions? → Graph of loops.
Unknown work size? → Discovery loop (graph + LOOP + CAP + DEDUPE).
```

| Pattern | When | Shape |
|---|---|---|
| Chain | Truly sequential | A → B → C → D |
| Loop | Iterative single-dimension | A → check → adjust → repeat |
| Diamond | Independent parallel + merge | Fan-out → reduce → verify → synth |
| Graph of loops | Multi-dimension iteration | Connected loops |
| Discovery loop | Unknown-size work | Diamond + LOOP + CAP |

---

## Failure Mode Catalog

### 1. Context Collapse
- **Symptom**: Synthesis produces garbage or truncates
- **Cause**: Too many raw outputs in one merge
- **Fix**: Layered fan-in. Calculate expected output size before fan-out.

### 2. False Independence
- **Symptom**: Workers overwrite each other or hit rate limits
- **Cause**: Shared resource not modeled as an edge
- **Fix**: Audit resources (files, APIs, DBs). Isolate workspaces.

### 3. Silent Node Failure
- **Symptom**: Report looks complete but missing coverage
- **Cause**: Worker timeout with merge running anyway
- **Fix**: Count `received` vs `expected` at every merge. Timeout = explicit failure.

### 4. Self-Grading
- **Symptom**: High confidence, low quality
- **Cause**: Worker and checker share context
- **Fix**: Strict isolation. Adversarial prompt. Structured output only.

### 5. Anchor-Free Verification
- **Symptom**: Internally consistent but wrong
- **Cause**: Circular validation — checkers verify against each other
- **Fix**: Add external anchor (test run, real API, frozen rule).

### 6. Unbounded Discovery Loop
- **Symptom**: Cost spirals, agents keep spawning
- **Cause**: No cap on iterations or agents
- **Fix**: Hard CAP (default: 15 agents, 4 iterations).

### 7. Premature Graph
- **Symptom**: Graph is slower/costlier than a chain
- **Cause**: All edges were real — no parallelism to exploit
- **Fix**: Run fake-edge test first. If all edges real → use chain/loop.

# Graph Spec Template Library

Ready-to-paste Graph Spec templates. Each includes the spec block, a mermaid topology diagram, and execution notes.

## Table of Contents

1. [Research Diamond](#1-research-diamond)
2. [Codebase Sweep](#2-codebase-sweep)
3. [SEO Content Machine](#3-seo-content-machine)
4. [Go-To-Market Kit](#4-go-to-market-kit)
5. [Refactor Sweep](#5-refactor-sweep)
6. [Discovery Loop](#6-discovery-loop)

---

## 1. Research Diamond

Decision-grade research on any question. Replaces a week of googling or an expensive analyst invoice.

### Spec

```
▸ GRAPH SPEC
GOAL:       decision-grade research on [your question]
FAN OUT:    split into 5 distinct angles, one researcher per angle, in parallel
RULE:       every finding needs a source link and a date
VERIFY:     a skeptic attacks each finding and tries to disprove it, drop what fails
MERGE:      survivors into one report ranked by confidence
SAVE:       research-report.md, then show me the top findings
HUMAN GATE: change nothing after that without asking me
```

### Topology

```mermaid
graph LR
    S["START: Define question + 5 angles"] --> R1["Researcher 1"]
    S --> R2["Researcher 2"]
    S --> R3["Researcher 3"]
    S --> R4["Researcher 4"]
    S --> R5["Researcher 5"]
    R1 --> V["Skeptic Verifier"]
    R2 --> V
    R3 --> V
    R4 --> V
    R5 --> V
    V --> M["Merge: rank by confidence"]
    M --> H["HUMAN GATE"]
```

### Execution Notes

- **Fan-out**: 5 subagents, each with `search_web` + `read_url_content` tools. Each gets a unique angle (market, technical, competitive, regulatory, user sentiment).
- **Rule enforcement**: Each finding must include `{claim, source_url, date, confidence}`. Reject findings without sources.
- **Verifier**: Fresh subagent. Receives only the structured findings, not the search context. Tries to find contradicting evidence. Tags each finding: `confirmed | contested | unverifiable`.
- **Merge**: Code-level filter — drop `unverifiable`, flag `contested`, rank `confirmed` by confidence score.
- **Cost**: ~5-8 subagent invocations. Cap at 10.

---

## 2. Codebase Sweep

For security issues, broken error handling, dead code, or any repo-wide audit.

### Spec

```
▸ GRAPH SPEC
GOAL:       hunt this repo for [security issues / broken error handling / dead code]
FAN OUT:    run finders in parallel — one per category
DEDUPE:     check each new find against everything already seen
VERIFY:     an independent checker on the survivors
LOOP:       keep going until two rounds in a row find nothing new, then stop
CAP:        hard limit of 10 total agents
REPORT:     final list ranked by severity
```

### Topology

```mermaid
graph TD
    S["START: scope repo, define categories"] --> F1["Finder: Security"]
    S --> F2["Finder: Error Handling"]
    S --> F3["Finder: Dead Code"]
    F1 --> D["Dedupe + Merge"]
    F2 --> D
    F3 --> D
    D --> V["Independent Verifier"]
    V --> CHK{"New findings?"}
    CHK -->|Yes| S2["Round N+1 Finders"]
    S2 --> D
    CHK -->|No, 2nd consecutive| R["REPORT: ranked by severity"]
    R --> H["HUMAN GATE"]
```

### Execution Notes

- **Fan-out**: One subagent per category. Each uses `grep_search`, `view_file`, semantic search. Scoped to specific directories/patterns.
- **Dedupe**: Code-level. Maintain a set of `{file, line, category, description}`. New finds are diffed against the set.
- **Loop termination**: Track `new_findings_count` per round. Stop when two consecutive rounds return 0 new findings.
- **Cap**: Hard limit of 10 total subagent invocations across all rounds.
- **Verifier**: Fresh context. Receives only the deduped finding list. Opens each file and confirms the issue exists and is correctly categorized. Tags: `confirmed | false-positive | needs-context`.
- **Cost**: Variable. First round ~3-5 subagents. Each loop iteration adds 1-3. Cap prevents runaway.

---

## 3. SEO Content Machine

One ranking-ready draft per run.

### Spec

```
▸ GRAPH SPEC
GOAL:       ranking-ready article on [topic/keyword]
FAN OUT:    keyword researcher, competitor analyzer, outline drafter, in parallel
RULE:       keyword researcher returns top 10 keywords with volume; competitor analyzer returns top 5 ranking pages with structure
MERGE:      combine into a brief: target keyword, secondary keywords, competitor gaps, recommended structure
SYNTHESIZE: one writer drafts the full article from the brief
VERIFY:     SEO checker scores the draft against the brief requirements
SAVE:       article-draft.md + seo-score.md
HUMAN GATE: nothing publishes without my approval
```

### Topology

```mermaid
graph LR
    S["START: topic + seed keyword"] --> KW["Keyword Researcher"]
    S --> CA["Competitor Analyzer"]
    S --> OD["Outline Drafter"]
    KW --> B["Merge into Brief"]
    CA --> B
    OD --> B
    B --> W["Writer: full draft"]
    W --> V["SEO Checker"]
    V --> H["HUMAN GATE"]
```

### Execution Notes

- **Fan-out**: 3 subagents. Keyword researcher uses `search_web`. Competitor analyzer reads top 5 ranking URLs. Outline drafter generates structure based on topic intent.
- **Brief**: Code-level merge. Structured JSON: `{primary_keyword, secondary_keywords[], competitor_gaps[], recommended_sections[]}`.
- **Writer**: Single subagent. Receives only the brief, not the raw research.
- **SEO checker**: Fresh context. Checks: keyword density, heading structure, internal link opportunities, meta description quality.
- **Cost**: 5-6 subagent invocations.

---

## 4. Go-To-Market Kit

Full launch pack in one run.

### Spec

```
▸ GRAPH SPEC
GOAL:       complete GTM kit for [product/feature]
FAN OUT:    positioning writer, landing page copywriter, email sequence writer, social media posts writer, in parallel
RULE:       all outputs must use the same voice, value props, and target persona
MERGE:      combine into one GTM bundle, flag any voice/messaging inconsistencies
VERIFY:     brand consistency checker reviews entire bundle
SAVE:       gtm-kit/ directory with individual files
HUMAN GATE: I approve every piece before it goes anywhere
```

### Topology

```mermaid
graph LR
    S["START: product brief + persona"] --> P["Positioning"]
    S --> LP["Landing Page Copy"]
    S --> EM["Email Sequence"]
    S --> SM["Social Posts"]
    P --> M["Merge + Consistency Check"]
    LP --> M
    EM --> M
    SM --> M
    M --> V["Brand Verifier"]
    V --> H["HUMAN GATE"]
```

### Execution Notes

- **Shared input**: All workers receive the same product brief and persona doc. This is input sharing, not context sharing — each subagent has its own conversation.
- **Merge**: Code-level. Check for term consistency, value prop alignment, tone scoring.
- **Verifier**: Fresh context. Receives the full bundle. Checks brand voice, messaging consistency, and flags contradictions.
- **Cost**: 5-6 subagent invocations.

---

## 5. Refactor Sweep

Parallel refactoring across a whole repo.

### Spec

```
▸ GRAPH SPEC
GOAL:       refactor [pattern] across this repo (max 20 files)
FAN OUT:    one worker per file, all at the same time
RULE:       each worker edits only its assigned file, runs the file's tests after
VERIFY:     an independent reviewer checks each diff against the refactor spec
MERGE:      collect all diffs, run full test suite
CAP:        max 20 files per run
SAVE:       refactor-report.md with all changes
HUMAN GATE: I review the report before any commits
```

### Topology

```mermaid
graph LR
    S["START: define pattern + file list"] --> W1["Worker: file1"]
    S --> W2["Worker: file2"]
    S --> WN["Worker: fileN"]
    W1 --> V["Reviewer: check diffs"]
    W2 --> V
    WN --> V
    V --> T["Full Test Suite"]
    T --> R["Refactor Report"]
    R --> H["HUMAN GATE"]
```

### Execution Notes

- **File isolation**: Each worker gets exclusive ownership of one file. No shared writes.
- **Test per file**: Worker runs the file's unit tests after editing. If tests fail, the worker fixes or flags.
- **Reviewer**: Fresh context. Receives only the diffs and the refactor spec. Checks: does the diff match the spec? Does it introduce new issues?
- **Full test suite**: Code-level. Run after all diffs are collected. If tests fail, identify which worker's changes broke them.
- **Cap**: 20 files per run. For larger repos, batch into multiple runs.
- **Cost**: 1 subagent per file + 1 reviewer + 1 test runner. For 20 files: ~22 subagent invocations.

---

## 6. Discovery Loop

For jobs where you don't know the size until you're in it. Finds keep revealing more finds.

### Spec

```
▸ GRAPH SPEC
GOAL:       exhaustive [bug hunt / dependency audit / API surface mapping]
FAN OUT:    initial finders scoped to [entry points / top-level modules]
DEDUPE:     every new finding is diffed against the master list
LOOP:       each new finding can spawn a follow-up finder for related areas
CAP:        max 15 total agents, max 4 loop iterations
VERIFY:     independent verifier on the full deduped list after loop terminates
REPORT:     final list ranked by [severity / depth / impact]
HUMAN GATE: I decide what gets acted on
```

### Topology

```mermaid
graph TD
    S["START: entry points"] --> F1["Finder A"]
    S --> F2["Finder B"]
    F1 --> D["Dedupe + Master List"]
    F2 --> D
    D --> CHK{"New findings? Under cap?"}
    CHK -->|Yes| FF["Spawn follow-up finders"]
    FF --> D
    CHK -->|No or cap hit| V["Independent Verifier"]
    V --> R["REPORT: ranked"]
    R --> H["HUMAN GATE"]
```

### Execution Notes

- **Dynamic fan-out**: Unlike fixed-width diamonds, this graph grows based on what it finds. Each finding can spawn 0-2 follow-up finders.
- **Cap is critical**: Without it, a bug hunt in a large repo can spawn agents indefinitely. Hard cap on both total agents (15) and loop iterations (4).
- **Dedupe is mandatory**: Without deduplication, the same issue gets reported by multiple finders from different angles.
- **Verifier**: Runs after the loop terminates. Fresh context. Receives only the deduped master list.
- **Cost**: Unpredictable but bounded by cap. Worst case: 15 subagent invocations + 1 verifier.

---

## Building Custom Graph Specs

To design your own:

1. **List all jobs**. What needs to happen?
2. **Run the fake-edge test** on every pair. Does B need A's output?
3. **Draw the real edges**. Independent jobs become parallel branches.
4. **Add the verify layer**. Fresh context, clean checker.
5. **Add anchors**. At least one node must check against ground truth (tests, real data, external API).
6. **Set a cap**. Default: 10 total agents. Increase only after a successful scoped run.
7. **Add the human gate**. Always last.

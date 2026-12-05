---
layout: distill
title: "What the Bitter Lesson Cannot Eat in an Agent Harness"
description: "An empirical and systems analysis of why cognitive scaffolding shrinks as models scale, while the non-AI execution runtime bridging stateless inference to live environments remains structurally irreducible."
date: 2026-12-03
future: true
htmlwidgets: true
thumbnail: assets/img/2026-12-03-what-the-bitter-lesson-cannot-eat/crossing-trajectories.svg
tags:
  - Agentic System
  - Harness

authors:
  - name: Jie-Jing Shao
    url: "https://shaojj.github.io/"
    affiliations:
      name: A*STAR CFAR

bibliography: 2026-12-03-what-the-bitter-lesson-cannot-eat.bib

toc:
  - name: 1. A Two-Layer Decomposition
  - name: 2. Observation: The Research-to-Production Gap in Agent Harnesses
    subsections:
      - name: 2.1 Academic Research vs. Production Practice
      - name: 2.2 Auditing Modern Agent Harnesses
  - name: 3. Mechanistic Case Studies
    subsections:
      - name: 3.1 Pause, Resume, and Tool-Call Reconciliation
      - name: 3.2 Mid-Session Tool Replacement and Contract Drift
      - name: 3.3 Surviving a Rolling Server Deployment
  - name: 4. Design Primitives and Future Outlook
    subsections:
      - name: 4.1 Four Irreducible Runtime Primitives
      - name: 4.2 Future Shifts and Boundary Conditions
      - name: 4.3 Looking Ahead: The 100x Intelligence Litmus Test
  - name: Acknowledgments
---

An **agent harness** is defined across recent engineering practice and systems surveys <d-cite key="anthropic2025harnesses,hashimoto2026journey,lopopolo2026harness,guo2026survey,barbaste2026harness"></d-cite> as the software infrastructure surrounding a foundation model that turns stateless inference into a working agent, encompassing its execution loop, tool interfaces, context and state management, and verification hooks. Because this surrounding layer can shift task performance more sharply than switching base models <d-cite key="zhang2026disclosing,lee2026metaharness"></d-cite>, the field has converged on a widely accepted formulation:

$$\text{Agent} = \text{Model} + \text{Harness}$$

This decomposition, however, has given rise to a central tension in agent design. On one hand, viewing `Agent = Model + Harness` through Rich Sutton's *Bitter Lesson* <d-cite key="sutton2019bitter"></d-cite> suggests that general scaling in model weights and reasoning will progressively absorb hand-engineered agent logic. This view is supported by recent minimalist evaluations showing that stripping away preset prompts, workflows, and heuristics improves frontier-model performance while lowering cost <d-cite key="zeng2026freehand,li2026jaz"></d-cite>. On the other hand, production open-source harnesses continue to expand into large, multi-layered software systems spanning tens to hundreds of thousands of lines of code.

Resolving this apparent contradiction requires asking a sharper question: **which components of an agent harness shrink as models scale, and which components remain structurally irreducible?**

In this post, we examine this question in four parts:

1. **Conceptual Framework (Section 1)**: We decompose the overloaded term "harness" into two layers, transient *Cognitive Scaffolding* and an irreducible *Execution Runtime*, and propose the hypothesis that they move in opposite directions as models scale.
2. **Observation (Section 2)**: We examine this hypothesis through the research-to-production gap in agent harnesses, contrasting what academic research and production systems engineering emphasize, and auditing non-blank production source lines of code across four open-source harnesses (`mini-swe-agent`, `FreeHand`, `pi`, and `deepseek-harness`).
3. **Mechanistic Case Studies (Section 3)**: We analyze three live operational discontinuities, spanning user pause/resume, mid-session tool contract drift, and rolling server deployments, to show why the execution runtime resists absorption into model weights.
4. **Design Primitives and Future Outlook (Section 4)**: We distill four irreducible runtime primitives, examine how future model architectures may shift the boundary, and propose a forward-looking design criterion for building durable agent systems.

## 1. A Two-Layer Decomposition

The apparent contradiction dissolves once we stop using the single label "harness" to conflate two layers with different engineering disciplines and, we hypothesize, opposite trajectories as models scale:

| Dimension | Cognitive Scaffolding | Execution Runtime (The True Harness) |
| :--- | :--- | :--- |
| **Core purpose** | Compensate for limited model reasoning, domain know-how, or semantic memory | Bridge stateless, turn-based inference to a stateful, asynchronous, mutable environment |
| **Representative components** | Behavioral system prompts, domain skills, rigid multi-step workflows, reflection loops, heuristic memory extraction | Durable loop state machine, pause/resume reconciliation, wire/auth normalization, tool contract versioning, OS sandboxing, deterministic replay |
| **Primary discipline** | Applied AI / prompt, workflow, and policy search | **Systems engineering** (distributed state machines, OS isolation, protocol design) |
| **Hypothesized trajectory** | **Shrinks toward zero** as capabilities move into weights and test-time reasoning | **Grows more critical** as longer horizons and higher autonomy multiply operational failure modes |

An analogy is the **CPU versus the operating system kernel**. Faster silicon or near-oracle branch prediction does not eliminate the operating system. Regardless of processor speed, a kernel must sit outside the instruction stream to handle `SIGSTOP`/`SIGCONT`, multiplex asynchronous I/O, enforce process isolation, survive power loss, and maintain stable ABI contracts <d-cite key="lampson1983hints"></d-cite>. Note that this differs from earlier "LLM-as-OS" framings such as MemGPT <d-cite key="packer2023memgpt"></d-cite> or AIOS <d-cite key="mei2024aios"></d-cite>, which often blend virtualized semantic memory together with low-level execution mechanics. The cleanest boundary lies strictly along the **AI versus non-AI cut**: logic that attempts to *reason or decide on behalf of the model* belongs to transient cognitive scaffolding; logic that manages *process lifecycle, external side effects, protocol invariants, isolation, and fault tolerance* belongs to the execution runtime.

{% include figure.liquid path="assets/img/2026-12-03-what-the-bitter-lesson-cannot-eat/crossing-trajectories.svg" title="Hypothesized crossing trajectories of cognitive scaffolding and execution runtime" class="img-fluid rounded z-depth-1" caption="Figure 1: Conceptual illustration of our core hypothesis. As model capability and autonomous horizons expand from short benchmark episodes to multi-hour production runs, cognitive scaffolding decays toward zero while execution runtime requirements intensify." %}

Figure 1 illustrates this hypothesis: as foundation models become stronger and operate autonomously over longer horizons, the two layers of a harness evolve in opposite directions. When a weaker model fails within a few turns, often in seconds, it rarely runs long enough to encounter a human pause, an external API contract upgrade, or an infrastructure rollout; its primary bottleneck is capability, which cognitive scaffolding tries to patch. As frontier models sustain autonomous trajectories across hundreds of turns and hours of wall-clock time, those cognitive crutches become less necessary, while longer horizons, higher tool concurrency, and broader live-system footprints steadily increase exposure to real-world operational discontinuities.

To examine and ground this hypothesis, Section 2 looks at the research-to-production gap in agent harnesses from two complementary perspectives:

1. **Academic research vs. production practice (Section 2.1)**: how controlled research settings and deployed systems naturally focus on different layers of the stack.
2. **Modern harness codebases (Section 2.2)**: how production source lines of code are actually distributed between cognitive scaffolding and execution runtime across four open-source harnesses.

## 2. Observation: The Research-to-Production Gap in Agent Harnesses

### 2.1 Academic Research vs. Production Practice

A close reading of 2026–2027 literature suggests that the disagreement over whether models will "eat the harness" reflects a structural research-to-production gap: academic studies and production engineering often use the same word to examine different layers of the stack.

In academic agent research across major ML venues (ICML 2026, NeurIPS 2026, COLM 2026, and recent ICLR 2027 submissions), the prevailing paradigm treats an agent harness as an **optimizable or distillable policy artifact**. Outer-loop optimization frameworks such as *Meta-Harness* <d-cite key="lee2026metaharness"></d-cite>, *AutoHarness* <d-cite key="lou2026autoharness"></d-cite>, and *VeRO* <d-cite key="ursekar2026vero"></d-cite> automatically synthesize or evolve prompts, action verifiers, and scaffolding code to maximize pass rates for a fixed base model. Complementary studies highlight the *Binding Constraint Thesis*, arguing that undisclosed harness configurations confound leaderboard comparisons <d-cite key="zhang2026disclosing"></d-cite>, while minimalist ablations such as *Freehand* <d-cite key="zeng2026freehand"></d-cite> and *JAZ* <d-cite key="li2026jaz"></d-cite> show that strong frontier models outperform heavy static presets when given minimal instructions and direct execution primitives, echoing earlier practitioner guidance <d-cite key="schluntz2024building"></d-cite>. Across all of these works, the harness is implicitly studied as **cognitive scaffolding**, comprising domain prompts, planning templates, reflection loops, and heuristic compaction whose utility naturally decays or distills into weights as base models improve.

By contrast, systems research and production source-code studies treat the harness as a **runtime and interposition substrate**. Large-scale empirical audits of eleven production coding agents, spanning roughly 4 million lines of code, find that real systems universally reject general-purpose agent frameworks in favor of hand-rolled async runtimes, and rely on deterministic code-navigation and OS primitives rather than learned vector retrieval <d-cite key="barbaste2026harness"></d-cite>. Similarly, systems work such as UC Berkeley's *Agency* <d-cite key="park2026agency"></d-cite> treats the harness boundary as an interposition plane for deterministic token, caching, and execution optimizations independent of model weights.

The root cause of this gap is structural rather than accidental. **To ensure controlled, reproducible evaluation, standard ML benchmarks execute inside sterile, ephemeral, single-task containers.** That isolation is scientifically valuable for measuring capability gains cleanly, but it also filters out operational reality: inside a benchmark box, no human interrupts an execution mid-flight, no external MCP server changes schema mid-session, and no serving pod receives `SIGTERM` during a rolling upgrade. Consequently, the only harness dimension that moves benchmark metrics is cognitive scaffolding, which helps explain why methods developed in controlled research settings rarely translate directly into the bulk of a production codebase. Outside the benchmark box, an agent is no longer a single turn-based inference call <d-cite key="yao2023react"></d-cite>; it is a **long-lived, stateful software process** embedded in a mutable, asynchronous, failure-prone environment.

### 2.2 Auditing Modern Agent Harnesses

To ground this decomposition quantitatively, we conducted a commit-pinned source-code audit of four open-source agent harnesses spanning the spectrum from academic minimalism to full-stack modular platforms:

- **`SWE-agent/mini-swe-agent`** (`04d809c`): an academic minimalist Python coding harness built around a single-file execution loop.
- **`microsoft/FreeHand`** (`bd24c7a`): the reference implementation of the *Bitter Lesson* minimalist harness thesis <d-cite key="zeng2026freehand"></d-cite> (a 202-word prompt and a single `bash` tool).
- **`earendil-works/pi`** (`ed16d8e`): Mario Zechner's minimalist TypeScript coding agent, audited at two architectural scopes: its classic CLI stack (`agent`, `ai`, `coding-agent`, `tui`, `mcp`, `schema`, `codemode`, `telemetry`) and its expanded core library stack adding `pi-durable`, `pi-env`, and `chord`.
- **`deepseek-ai/deepseek-harness`** (`841f76d3`, `v0.2.3-alpha.3`): DeepSeek's modular plugin-based production harness (non-experimental production core).

**Methodology.** Across every repository, we count **non-blank production source lines of code (SLOC)**, strictly excluding tests, benchmarks, fixtures, snapshots, examples, documentation, build scripts, and vendored dependencies. Every production file is assigned to one mutually exclusive category: **Cognitive Scaffolding (`C1`)** (system-prompt assembly, workspace context directives, semantic compaction, skills, plan/todo/goal/workflow heuristics), **Multi-Agent Delegation (`C2`)** (subagent/team orchestration), four **Execution Runtime** subsystems (**`R1`** Core Loop, Durable State & Sessions; **`R2`** LLM Wire Protocol, Providers & Auth; **`R3`** Env Execution, Tools, Sandbox, MCP & Approvals; **`R4`** Extensibility, Plugin/RPC Platform & Telemetry), and **Client UI** (Web, Desktop, TUI, and CLI presentation shells). Client UI is reported transparently as its own category in Figure 2 and Table 2 without further UI-specific analysis, alongside the **Headless Runtime %** (the share of `R1–R4` after excluding Client UI)<d-footnote>In <code>mini-swe-agent</code>, prompt templates live in external YAML configuration files (1,162 non-blank lines across 8 benchmark variants) rather than Python source code. In <code>deepseek-harness</code>, <code>R2</code> appears compact (3.8% of core SLOC) partly because <code>packages/llm/llm-pi-ai</code> delegates multi-provider wire normalization to <code>pi-ai</code> as an external dependency. Full repository totals including experimental packages and personal-server apps follow the same pattern (<code>deepseek-harness</code> full monorepo: 679.0K SLOC, 90.7% headless runtime; <code>pi</code> full monorepo: 500.4K SLOC, 98.7% headless runtime).</d-footnote>.

{% include figure.liquid path="assets/img/2026-12-03-what-the-bitter-lesson-cannot-eat/harness-loc-anatomy.svg" title="Production SLOC composition across four open-source agent harnesses" class="img-fluid rounded z-depth-1" caption="Figure 2: Mutually exclusive breakdown of non-blank production SLOC across four open-source harnesses. Cognitive scaffolding (orange) occupies 0.0%–3.8% of total code (0.0%–7.4% of headless backend code), whereas non-AI execution runtime subsystems (steel blue) account for 88.3%–100.0% of the headless harness." %}

| Harness (Scope) | SLOC | `C1` | `C2` | Runtime (`R1–R4`) | UI | Headless Runtime |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| **mini-swe-agent** (`src/` Python) | 3,659 | 0.0% | 0.0% | 90.1% | 9.9% | **100.0%** |
| **FreeHand** (`src/` + `desktop/`) | 31,313 | 1.4% | 0.0% | 30.8% | 67.8% | **95.6%** |
| **Pi Classic CLI** (`agent+ai+cli+tui+mcp`) | 142,104 | 1.7% | 0.0% | 65.5% | 32.8% | **97.5%** |
| **Pi Core Libraries** (`packages/` + `durable/env/chord`) | 269,981 | 1.1% | 0.0% | 80.4% | 18.5% | **98.6%** |
| **DeepSeek Harness** (Non-Exp Core) | 498,693 | 3.8% | 2.3% | 45.8% | 48.1% | **88.3%** |

Three empirical findings emerge directly from the audit:

- **Finding 1: Cognitive scaffolding already represents a minimal share of production code.** Even in the full-featured `deepseek-harness` core (`498,693` SLOC), `core/system-prompt` occupies `1,040` SLOC (`0.21%`) and `core/agent-loop` occupies `1,993` SLOC (`0.40%`), while all cognitive scaffolding packages combined (`context`, `skill`, `compaction`, `goal`, `workflow`, `preset`, `plan`, `todo`, `guard`) total `3.84%` (`7.40%` headless). By contrast, cross-version session log migrations alone (`session-format-v0-to-v4`) require **`7,318` SLOC** (**3.7× the core agent loop**) purely to preserve backward compatibility for historical transcripts across harness releases, alongside `3,748` SLOC for multi-OS sandboxing (`bwrap`, Landlock, Seatbelt, Windows ACL) and `28,013` SLOC for Cordis host/client plugin runners.
- **Finding 2: Extending a minimalist harness to durable execution multiplies runtime code by an order of magnitude.** `pi` provides a controlled longitudinal test of Figure 1 within a single codebase. Its minimalist CLI core relies on a `210`-line `system-prompt.ts`, four base tools, and a `2,316`-SLOC `pi-agent-core` loop (`1.7%` cognitive scaffolding overall). When the same authors extended Pi to support crash recovery, remote execution, and long-lived server processes, they built `@earendil-works/pi-durable` (`34,200` SLOC: atomic SQLite/JSONL commits, Cloudflare Durable Object eviction alarms, parked webhook tools, `replay: "safe"` recovery, crash-loop breakers), `@earendil-works/pi-env` (`12,985` SLOC: remote SSH execution daemons), and `@earendil-works/chord` (`78,265` SLOC: multi-process object state and live plugin reload). Non-AI runtime infrastructure expanded **54×** relative to `pi-agent-core`, while cognitive scaffolding remained near `1%`.
- **Finding 3: Even radically minimalist baselines hit an irreducible systems floor.** `microsoft/FreeHand` compresses its prompt to `202` words (`4` non-blank lines in `prompt.md`) and explicitly delegates sandboxing and permission enforcement to an external container. Yet once its client UI (`67.8%`) is set aside, **`95.6%` (`9,635` SLOC)** of its headless backend remains non-AI runtime plumbing: turn and stream control (`agent.py`, `control.py`), multi-provider wire normalization (`providers.py`, `auth.py`, `wsclient.py`), session persistence and per-turn rollback snapshots (`session.py`, `snapshots.py`), MCP integration, and call-trace logging. Likewise, in `mini-swe-agent`, the `172`-SLOC core loop (`default.py`) sits inside `1,755` SLOC (`48.0%`) of LLM wire/cache/retry normalization and `811` SLOC (`22.2%`) of Docker, Singularity, and Bubblewrap isolation wrappers.

## 3. Mechanistic Case Studies

Why does this non-AI runtime layer resist absorption into model weights? Because the operational failures it handles occur **outside the model's forward pass**. To make this mechanism concrete, we examine three orthogonal discontinuities triggered by **the user**, **external tools**, and **serving infrastructure**.

### 3.1 Pause, Resume, and Tool-Call Reconciliation

Consider a coding or research agent executing three parallel tool calls emitted in a single assistant turn:

1. `bash_build("cargo test --workspace")`: a long-running local process that compiles code and writes temporary build artifacts;
2. `read_file("src/state_machine.rs")`: a fast local read;
3. `http_fetch("https://api.internal/deploy/status")`: an outbound network call waiting on a slow upstream service.

Two seconds into execution, **the user triggers Pause** (to inspect an assumption, edit a file manually, or close their laptop) and clicks **Resume** ten minutes later. At the moment of interruption, the harness holds a split-brain runtime state:

- `read_file` completed cleanly and returned 140 lines of code;
- `bash_build` was interrupted mid-flight by `SIGTERM`, emitting 38 lines of partial `stdout`, exiting with code `143`, and leaving a lockfile on disk;
- `http_fetch` never returned before its socket was aborted (or remained queued without dispatch).

This heterogeneous state directly collides with strict inference API invariants: every assistant `tool_use` block must be paired with a corresponding `tool_result` block in turn order before the next inference call. Dropping an unfinished `tool_use` causes a `400` protocol error; fabricating a clean result misleads the model about dirty disk state; deleting the interrupted turn invalidates the KV-cache prefix built over prior turns<d-footnote>Mutating or deleting earlier turns in <code>messages[]</code> breaks prefix cache matching on prompt-caching inference backends, turning a cheap cached continuation into a full prefill recomputation while erasing the model's record of prior side effects.</d-footnote>.

A production harness must therefore function as a **state-machine reconciler**: preserving the completed `read_file` output verbatim, synthesizing a truthful structured interruption record for `bash_build` (partial `stdout`, exit signal, dirty-state metadata), synthesizing a deterministic cancellation record for `http_fetch`, keeping the prior transcript prefix intact for KV-cache reuse, and appending any out-of-band human file edits as a deterministic runtime observation *after* reconciliation. The interactive simulator below illustrates this state transition and compares a reconciling runtime against a naive transcript.

<div class="l-body-outset">
  <iframe src="{{ 'assets/html/2026-12-03-what-the-bitter-lesson-cannot-eat/pause-resume-sim.html' | relative_url }}" frameborder="0" scrolling="no" height="585px" width="100%" style="border: 1px solid #e7e9ee; border-radius: 10px; background: #ffffff;"></iframe>
  <div class="caption">Interactive Widget: Step through a live 3-tool-call turn. Click <strong>Replay Live Turn</strong>, interrupt it with <strong>Pause Mid-Flight</strong>, optionally toggle <strong>Inject Drift</strong>, and inspect how the harness reconciles heterogeneous execution states into a protocol-valid, cache-preserving <code>messages[]</code> payload on <strong>Resume &amp; Reconcile</strong>.</div>
</div>

Crucially, **while tools execute and while the session is paused, the model is not running**. Scaling model intelligence or post-training cannot catch `SIGTERM`, drain partial OS pipes, maintain message-pairing invariants, or detect disk mutations made while the session was suspended.

### 3.2 Mid-Session Tool Replacement and Contract Drift

A second operational discontinuity arises when **external tools mutate underneath an active session**. Suppose a multi-hour investigation invokes an external telemetry or MCP tool at Turn 3 under schema `v1`:

```json
{
  "name": "query_incidents",
  "arguments": { "service": "payments", "limit": 5 }
}
```

That call and its `v1` response remain embedded in `messages[]`. An hour later (at Turn 24, or across a pause/resume boundary), the upstream service upgrades to `v2`, renaming `limit` to `max_results`, requiring a qualified namespace, or replacing `query_incidents` with `search_telemetry`. This produces three coupled runtime hazards:

1. **In-context inertia versus live schema**: Twenty turns of `v1` history act as strong in-context demonstrations, causing even frontier models to emit stale `v1` arguments against a `v2` registry.
2. **The prefix-cache trap**: Mutating the system prompt or top-level tool declarations mid-session invalidates the entire prompt-cache prefix, creating immediate latency and cost spikes.
3. **In-flight contract races**: Calls emitted just before a registry reload or pause fail with opaque schema errors if dispatched naively after the swap.

Resolving capability drift requires classic **systems compatibility mechanisms** analogous to ABI versioning and API gateways: session-scoped schema pinning or translation shims (`v1 → v2`) wherever semantically lossless; append-only capability-change runtime events at the tail of `messages[]` when breaking changes occur (preserving prefix cache hits); and structured contract-diff validation feedback at the dispatch boundary. Because contract evolution occurs externally between turns, only the runtime owning the tool registry can detect and mediate it.

### 3.3 Surviving a Rolling Server Deployment

The third discontinuity originates from **serving infrastructure itself**. Standard web backends assume short-lived, stateless HTTP requests: during a rolling release, Kubernetes or a load balancer issues `SIGTERM` to retiring pods, waits a ~30-second grace window for millisecond requests to drain, and terminates old workers. Long-running agent loops violate this assumption directly. At deployment time, hundreds of active sessions may be streaming tokens over SSE/WebSockets, awaiting shell commands or webhooks, or parked on human approval gates.

An in-memory worker loop breaks immediately under routine deployment churn:

```python
# Fragile in-memory loop: a routine rolling deploy orphans live sessions
async def run_agent_request(session_id, user_msg):
    messages = load_messages(session_id) + [user_msg]
    while True:
        reply = await llm.generate(messages)     # <- SIGTERM kills this stream
        messages.append(reply)
        if not reply.tool_calls:
            return reply
        results = await run_tools(reply.tool_calls)  # <- orphaned child processes
        messages.extend(results)
```

Surviving rolling deployments requires turning the harness into a **durable execution runtime**, precisely the architecture observed in `pi-durable` and `deepseek-harness`'s versioned session plane in Section 2.2:

1. **Event-sourced state externalization**: Persist every state transition (`TURN_STARTED`, `TOOL_DISPATCHED`, `TOOL_CHUNK`, `TOOL_COMPLETED`, `USER_PAUSED`) to an append-only durable store before acknowledgment rather than relying on process RAM.
2. **Graceful drain and lease hand-off**: On `SIGTERM`, retiring workers stop claiming new turns, checkpoint in-flight state (or suspend external handles with durable task IDs), and release session leases.
3. **Cross-version hydration**: Incoming server versions acquire leases, replay durable logs through versioned format migrations (e.g., `v0 → v4`), and resume without discarding completed tool work.
4. **Resumable client streaming**: Decouple client SSE/WebSocket connections from worker processes via monotonic event cursors (`Last-Event-ID`) so streams reconnect seamlessly across pod hand-offs.

Even an arbitrarily capable model running inside an in-memory worker loop remains vulnerable to `SIGTERM`.

## 4. Design Primitives and Future Outlook

### 4.1 Four Irreducible Runtime Primitives

Synthesizing the codebase audit (Section 2.2) and the three operational case studies (Section 3) yields **four irreducible systems primitives** that constitute the durable core of an agent harness:

1. **Durable Loop & Transcript Reconciliation**: Owning the external execution state machine, including atomic checkpoints, crash-loop breakers, cross-version log migrations, pause/resume/cancel, per-turn rollback, mid-turn steering, and protocol invariant repair across heterogeneous tool states.
2. **Temporal, Wire & Async Impedance Bridging**: Normalizing heterogeneous LLM wire protocols, auth/credentials, retry taxonomies, and prompt-cache affinity while bridging synchronous turn-based inference to continuous asynchronous I/O (background daemons, parked webhook tools, streaming `stdout`, timeouts, and scheduled wakeups).
3. **Capability Versioning, Isolation & Side-Effect Control**: Enforcing OS-level sandboxes (`bwrap`, Landlock, Seatbelt, containers, WASM), least-privilege human approval gates, persistent PTY takeover, idempotency keys, and tool-contract shims. These boundaries cannot be delegated to model intelligence any more than user/kernel isolation can be delegated to application code.
4. **Deterministic Context Plumbing, Extensibility & Replay**: Mechanical projection of raw environment outputs into bounded token streams (byte truncation, spill-to-disk backpressure, KV-cache prefix stability), hot-swappable plugin/RPC seams, and deterministic event-sourced replay and telemetry for offline debugging and evaluation.

The fourth primitive clarifies the most frequently contested boundary: **context plumbing is not semantic AI memory**. Deciding which user preferences to extract into a knowledge graph or when to trigger reflection is cognitive scaffolding, and it steadily shrinks as models scale. Preventing a runaway command from overflowing a context window, keeping prompt prefixes cache-aligned, and recording deterministic execution traces are pure substrate plumbing, directly echoing Saltzer, Reed, and Clark's end-to-end division of labor <d-cite key="saltzer1984endtoend"></d-cite><d-footnote>In Saltzer, Reed, and Clark's classic end-to-end principle, application semantics belong at the endpoints (here, the model), whereas framing, flow control, isolation, and fault recovery belong to the substrate bridging the endpoints to the external world.</d-footnote>.

### 4.2 Future Shifts and Boundary Conditions

Looking forward, two natural counterarguments test where these boundaries may shift as models and agent interfaces evolve:

- **Does a single minimal `bash` tool eliminate tool-contract drift?** Only at the LLM schema surface. Exposing a single shell reduces API-level tool declarations and works well in single-user coding sandboxes <d-cite key="zeng2026freehand"></d-cite>, yet environment drift persists (CLI flags upgrade, OAuth tokens expire mid-session, remote HTTP APIs change response shapes, containers restart). More fundamentally, multi-tenant production deployments cannot grant unrestricted shell and credential access to every session; typed capability boundaries, permission gates, and versioned service connectors remain mandatory wherever isolation and auditability matter.
- **What if future foundation models replace stateless `messages[]` APIs with natively stateful, continuous inference?** Moving beyond turn-based wire protocols would simplify transcript reconciliation, much as hardware interrupts and DMA reshaped CPU-peripheral interfaces. However, even a continuously stateful model executes *inside* an inference cluster while filesystems, external databases, human operators, and rolling deployment pipelines live *outside* it. Isolation, side-effect atomicity, human override arbitration, and cross-version infrastructure upgrades remain systems boundaries outside model weights.

### 4.3 Looking Ahead: The 100x Intelligence Litmus Test

Looking ahead, the implication of this analysis is neither to build bloated prompt-heavy frameworks nor to abandon harness engineering in anticipation of stronger models. Both extremes arise from treating cognitive scaffolding and execution runtime as a single monolith. As frontier models continue to scale in autonomy and horizon length, a simple decision rule separates durable engineering investment from disposable glue:

> **If tomorrow's underlying model became 100× more capable, would this component disappear, or would it become even more mission-critical?**

- **Components that disappear** (such as hand-tuned task routers, domain skill heuristics, rigid planning graphs, and custom semantic memory pipelines) belong to **cognitive scaffolding**. Keep them thin, decoupled, and inexpensive to delete as the *Bitter Lesson* absorbs them.
- **Components that grow more mission-critical** (such as durable pause/resume reconciliation, cross-version session storage, wire/cache normalization, capability versioning, OS sandboxing, rolling-deploy survival, and deterministic replay) belong to the **execution runtime**. Because a 100× more capable model will operate over longer horizons and touch higher-stakes external systems, these non-AI runtime guarantees become more indispensable, not less.

Recognizing where the *Bitter Lesson* stops clarifies what harness engineering is ultimately about: not teaching models how to think, but building **the reliable execution runtime between stateless intelligence and live operational reality**.

## Acknowledgments

Thanks to [Xiao-Wen Yang](https://njuyxw.github.io) for helpful discussions.

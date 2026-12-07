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
  - name: "Appendix: Audit Details"
---

An **agent harness** is the software infrastructure around a foundation model that turns stateless inference into a working agent: its execution loop, tool interfaces, context and state management, and verification hooks <d-cite key="anthropic2025harnesses,hashimoto2026journey,lopopolo2026harness,guo2026survey,barbaste2026harness"></d-cite>. Because this layer can shift task performance more sharply than switching base models <d-cite key="zhang2026disclosing,lee2026metaharness"></d-cite>, the field has converged on a simple formulation:

$$\text{Agent} = \text{Model} + \text{Harness}$$

Read through Rich Sutton's *Bitter Lesson* <d-cite key="sutton2019bitter"></d-cite>, this formula predicts that scaling will progressively absorb hand-engineered agent logic. Recent minimalist evaluations agree: stripping away preset prompts, workflows, and heuristics improves frontier-model performance while lowering cost <d-cite key="zeng2026freehand,li2026jaz"></d-cite>. Yet production open-source harnesses keep growing into software systems spanning tens to hundreds of thousands of lines of code.

Both observations hold because the word "harness" covers two layers that move in opposite directions as models scale. To tell them apart, ask of any component: if the model became 100× more capable tomorrow, would this component disappear, or would it matter more? We argue that the first kind is *cognitive scaffolding*, the second is the *execution runtime*, and the Bitter Lesson only eats the first. We support the claim with a source-code audit of four open-source harnesses and three operational failures that happen while the model is not running.

## 1. A Two-Layer Decomposition

The two layers belong to different engineering disciplines and, we hypothesize, follow opposite trajectories:

| Dimension | Cognitive Scaffolding | Execution Runtime (The True Harness) |
| :--- | :--- | :--- |
| **Core purpose** | Compensate for limited model reasoning, domain know-how, or semantic memory | Bridge stateless, turn-based inference to a stateful, asynchronous, mutable environment |
| **Representative components** | Behavioral system prompts, domain skills, rigid multi-step workflows, reflection loops, heuristic memory extraction | Durable loop state machine, pause/resume reconciliation, wire/auth normalization, tool contract versioning, OS sandboxing, deterministic replay |
| **Primary discipline** | Applied AI / prompt, workflow, and policy search | **Systems engineering** (distributed state machines, OS isolation, protocol design) |
| **Hypothesized trajectory** | **Shrinks toward zero** as capabilities move into weights and test-time reasoning | **Grows more critical** as longer horizons and higher autonomy multiply operational failure modes |

An analogy is the CPU versus the operating system kernel. Faster silicon does not eliminate the operating system: regardless of processor speed, a kernel must sit outside the instruction stream to handle `SIGSTOP`/`SIGCONT`, multiplex asynchronous I/O, enforce process isolation, survive power loss, and maintain stable ABI contracts <d-cite key="lampson1983hints"></d-cite>. Earlier "LLM-as-OS" framings such as MemGPT <d-cite key="packer2023memgpt"></d-cite> and AIOS <d-cite key="mei2024aios"></d-cite> blend semantic memory with execution mechanics; we draw the line along the **AI versus non-AI cut** instead. Logic that *reasons or decides on behalf of the model* is cognitive scaffolding. Logic that manages *process lifecycle, external side effects, protocol invariants, isolation, and fault tolerance* is execution runtime.

{% include figure.liquid path="assets/img/2026-12-03-what-the-bitter-lesson-cannot-eat/crossing-trajectories.svg" title="Hypothesized crossing trajectories of cognitive scaffolding and execution runtime" class="img-fluid rounded z-depth-1" caption="Figure 1: Conceptual illustration of our core hypothesis. As model capability and autonomous horizons expand from short benchmark episodes to multi-hour production runs, cognitive scaffolding decays toward zero while execution runtime requirements intensify." %}

Why would the trajectories cross? A weaker model that fails within a few turns rarely runs long enough to meet a human pause, an API contract upgrade, or an infrastructure rollout; its bottleneck is capability, which scaffolding tries to patch. A frontier model that sustains hundreds of turns over hours of wall-clock time needs fewer of those crutches, but its longer horizons, higher tool concurrency, and broader live-system footprint expose it to far more operational discontinuities.

## 2. Observation: The Research-to-Production Gap in Agent Harnesses

### 2.1 Academic Research vs. Production Practice

The disagreement over whether models will "eat the harness" is largely a research-to-production gap: the two communities use the same word for different layers.

Academic agent research treats the harness as an **optimizable policy artifact**. Outer-loop frameworks such as *Meta-Harness* <d-cite key="lee2026metaharness"></d-cite>, *AutoHarness* <d-cite key="lou2026autoharness"></d-cite>, and *VeRO* <d-cite key="ursekar2026vero"></d-cite> evolve prompts, verifiers, and scaffolding code to maximize pass rates for a fixed model. Others argue that undisclosed harness configurations confound leaderboard comparisons <d-cite key="zhang2026disclosing"></d-cite>, and minimalist ablations such as *Freehand* <d-cite key="zeng2026freehand"></d-cite> and *JAZ* <d-cite key="li2026jaz"></d-cite> show frontier models outperforming heavy presets when given minimal instructions, echoing earlier practitioner guidance <d-cite key="schluntz2024building"></d-cite>. In all of these, the harness under study is cognitive scaffolding.

Systems research and production code studies treat it as a **runtime substrate**. An audit of eleven production coding agents, roughly 4 million lines of code, finds that real systems reject general-purpose agent frameworks in favor of hand-rolled async runtimes <d-cite key="barbaste2026harness"></d-cite>, and UC Berkeley's *Agency* <d-cite key="park2026agency"></d-cite> treats the harness boundary as an interposition plane for deterministic optimizations independent of model weights.

The gap is structural. To stay reproducible, ML benchmarks run inside sterile, ephemeral, single-task containers, where no human interrupts an execution mid-flight, no MCP server changes schema mid-session, and no serving pod receives `SIGTERM` during a rolling upgrade. Inside that box, the only harness dimension that moves the metric is cognitive scaffolding. Outside it, an agent is no longer a turn-based inference loop <d-cite key="yao2023react"></d-cite>; it is a long-lived, stateful software process in a mutable, asynchronous, failure-prone environment.

### 2.2 Auditing Modern Agent Harnesses

To put numbers on the decomposition, we audited the production source code of four open-source harnesses, from academic minimalism to full-stack platforms: `mini-swe-agent`, Microsoft's `FreeHand` (the reference implementation of the minimalist thesis <d-cite key="zeng2026freehand"></d-cite>), Mario Zechner's `pi` (at two scopes: its classic CLI stack and its expanded core libraries), and `deepseek-harness`. Every production file is assigned to exactly one category: cognitive scaffolding, multi-agent delegation, execution runtime, or client UI. Pinned commits, category definitions, and the full table are in the [appendix](#appendix-audit-details).

{% include figure.liquid path="assets/img/2026-12-03-what-the-bitter-lesson-cannot-eat/harness-loc-anatomy.svg" title="Production SLOC composition across four open-source agent harnesses" class="img-fluid rounded z-depth-1" caption="Figure 2: Mutually exclusive breakdown of non-blank production SLOC across four open-source harnesses. Cognitive scaffolding (orange) occupies 0.0%–3.8% of total code (0.0%–7.4% of headless backend code), whereas non-AI execution runtime subsystems (steel blue) account for 88.3%–100.0% of the headless harness." %}

Three findings stand out:

- **Cognitive scaffolding is already a small share of production code.** In the `deepseek-harness` core (about 499K lines), all scaffolding packages combined account for 3.8% of the code. The core agent loop is 1,993 lines. The session-log migrations that keep old transcripts readable across releases (`session-format-v0-to-v4`) are 7,318 lines, 3.7× larger.
- **Making a minimalist harness durable multiplies runtime code by an order of magnitude.** `pi`'s CLI core is a 210-line system prompt, four tools, and a 2,316-line agent loop. When the same authors added crash recovery, remote execution, and long-lived server processes (`pi-durable`, `pi-env`, and `chord`), they wrote about 125K lines of infrastructure, 54× the size of the loop, while cognitive scaffolding stayed near 1%.
- **Even radical minimalism hits a systems floor.** `FreeHand` compresses its prompt to 202 words and delegates sandboxing to an external container. With its client UI set aside, 95.6% of the remaining backend is still non-AI plumbing: stream control, provider wire normalization, session persistence and rollback snapshots, MCP integration, and trace logging. `mini-swe-agent` has the same shape: a 172-line core loop surrounded by about 2,600 lines of wire normalization and sandbox wrappers.

## 3. Mechanistic Case Studies

Why does this runtime layer resist absorption into model weights? Because the failures it handles occur **outside the model's forward pass**. Three discontinuities make this concrete, triggered respectively by the user, external tools, and serving infrastructure.

### 3.1 Pause, Resume, and Tool-Call Reconciliation

Consider an agent that emits three parallel tool calls in a single assistant turn:

1. `bash_build("cargo test --workspace")`: a long-running local process that compiles code and writes temporary build artifacts;
2. `read_file("src/state_machine.rs")`: a fast local read;
3. `http_fetch("https://api.internal/deploy/status")`: an outbound network call waiting on a slow upstream service.

Two seconds in, the user hits Pause (to inspect an assumption, edit a file by hand, or close their laptop) and clicks Resume ten minutes later. At the moment of interruption, the three calls are in three different states:

- `read_file` completed and returned 140 lines of code;
- `bash_build` was killed by `SIGTERM`, leaving 38 lines of partial `stdout`, exit code `143`, and a lockfile on disk;
- `http_fetch` never returned before its socket was aborted.

Inference APIs, however, require every assistant `tool_use` block to be paired with a `tool_result` block before the next call, and each shortcut fails in its own way. Dropping the unfinished `tool_use` causes a `400` protocol error. Fabricating a clean result misleads the model about dirty disk state. Deleting the interrupted turn invalidates the KV-cache prefix built over prior turns<d-footnote>Mutating or deleting earlier turns in <code>messages[]</code> breaks prefix cache matching on prompt-caching inference backends, turning a cheap cached continuation into a full prefill recomputation while erasing the model's record of prior side effects.</d-footnote>.

A production harness therefore has to act as a **state-machine reconciler**: keep the completed `read_file` output verbatim, write a truthful interruption record for `bash_build` (partial `stdout`, exit signal, dirty-state metadata), write a deterministic cancellation record for `http_fetch`, leave the transcript prefix intact for cache reuse, and append any human file edits made during the pause as a runtime observation. The animation below walks through the turn and ends by contrasting a naive resume with a reconciled one.

<div class="l-body-outset">
  <iframe src="{{ 'assets/html/2026-12-03-what-the-bitter-lesson-cannot-eat/pause-resume-sim.html' | relative_url }}" title="Animation: pause, resume, and tool-call reconciliation" frameborder="0" scrolling="no" height="616px" width="100%" style="border: 1px solid #e7e9ee; border-radius: 10px; background: #ffffff;"></iframe>
  <div class="caption">Animation: one assistant turn with three parallel tool calls, interrupted by a user pause. The top half is what happens in the runtime; the bottom half is what the next request to the model must contain. It plays on its own, and the controls step through it.</div>
</div>

While tools execute and while the session is paused, **the model is not running**. No amount of model intelligence can catch `SIGTERM`, drain partial OS pipes, maintain message-pairing invariants, or detect disk mutations made while the session was suspended.

### 3.2 Mid-Session Tool Replacement and Contract Drift

The second discontinuity comes from external tools changing underneath an active session. Suppose a multi-hour investigation calls an MCP tool at Turn 3 under schema `v1`:

```json
{
  "name": "query_incidents",
  "arguments": { "service": "payments", "limit": 5 }
}
```

An hour later, the upstream service upgrades to `v2` and renames `limit` to `max_results`. Twenty turns of `v1` history now act as in-context demonstrations, so even a frontier model keeps emitting stale `v1` arguments. Rewriting the tool declarations at the top of the prompt would fix that, but it invalidates the entire prompt-cache prefix.

The way out is a classic compatibility mechanism, analogous to ABI versioning and API gateways: pin or translate schemas per session (`v1 → v2`) where that is lossless, and otherwise append a capability-change event at the tail of `messages[]`, which keeps the cache prefix intact. Contract evolution happens externally, between turns, so only the runtime that owns the tool registry can detect and mediate it.

<div class="l-body-outset">
  <iframe src="{{ 'assets/html/2026-12-03-what-the-bitter-lesson-cannot-eat/contract-drift.html' | relative_url }}" title="Animation: mid-session tool contract drift" frameborder="0" scrolling="no" height="530px" width="100%" style="border: 1px solid #e7e9ee; border-radius: 10px; background: #ffffff;"></iframe>
  <div class="caption">Animation: an argument is renamed upstream in the middle of a session. The top half follows one call from the model to the service; the bottom half shows the prompt and its cached prefix.</div>
</div>

### 3.3 Surviving a Rolling Server Deployment

The third comes from the serving infrastructure itself. Web backends assume short, stateless requests: during a rolling release, Kubernetes sends `SIGTERM` to retiring pods, waits a ~30-second grace window for requests to drain, and terminates the old workers. Agent sessions violate that assumption. At deploy time, hundreds of them may be streaming tokens, awaiting shell commands, or parked on human approval gates, and an in-memory loop loses all of it:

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

Surviving a deploy means turning the harness into a **durable execution runtime**, the architecture that `pi-durable` and `deepseek-harness`'s versioned session plane implement. Every state transition is persisted to an append-only store before it is acknowledged. On `SIGTERM`, a retiring worker checkpoints in-flight work and releases its session lease. The incoming server version replays the log through format migrations and resumes without discarding completed tool work. Client streams are decoupled from worker processes by event cursors, so they reconnect across pod hand-offs.

<div class="l-body-outset">
  <iframe src="{{ 'assets/html/2026-12-03-what-the-bitter-lesson-cannot-eat/rolling-deploy.html' | relative_url }}" title="Animation: surviving a rolling server deployment" frameborder="0" scrolling="no" height="610px" width="100%" style="border: 1px solid #e7e9ee; border-radius: 10px; background: #ffffff;"></iframe>
  <div class="caption">Animation: a rolling deploy reaches a pod in the middle of an agent turn. Step 4 shows the outcome with an in-memory loop; steps 5 and 6 replay the same deploy with a durable runtime.</div>
</div>

Even an arbitrarily capable model running inside an in-memory worker loop remains vulnerable to `SIGTERM`.

## 4. Design Primitives and Future Outlook

### 4.1 Four Irreducible Runtime Primitives

The audit and the case studies point to four systems primitives that form the durable core of an agent harness:

1. **Durable loop and transcript reconciliation**: checkpoints, pause/resume/cancel, cross-version log migration, and protocol-invariant repair across heterogeneous tool states.
2. **Wire and async bridging**: normalizing LLM wire protocols, auth, retries, and prompt-cache affinity, and connecting turn-based inference to continuous asynchronous I/O.
3. **Capability versioning, isolation, and side-effect control**: OS-level sandboxes, human approval gates, idempotency keys, and tool-contract shims. These boundaries cannot be delegated to model intelligence any more than user/kernel isolation can be delegated to application code.
4. **Deterministic context plumbing and replay**: bounding raw environment output into token streams, keeping prompt prefixes cache-stable, and recording event-sourced traces for debugging and evaluation.

The fourth marks the most contested boundary: **context plumbing is not semantic memory**. Deciding which user preferences to extract into a knowledge graph, or when to trigger reflection, is cognitive scaffolding and shrinks as models scale. Preventing a runaway command from overflowing the context window, keeping prefixes cache-aligned, and recording deterministic traces is substrate plumbing, echoing Saltzer, Reed, and Clark's end-to-end division of labor <d-cite key="saltzer1984endtoend"></d-cite><d-footnote>In Saltzer, Reed, and Clark's classic end-to-end principle, application semantics belong at the endpoints (here, the model), whereas framing, flow control, isolation, and fault recovery belong to the substrate bridging the endpoints to the external world.</d-footnote>.

### 4.2 Future Shifts and Boundary Conditions

Two counterarguments test where this boundary might move.

- **Does a single `bash` tool eliminate tool-contract drift?** Only at the schema surface. One shell means fewer tool declarations and works well in single-user coding sandboxes <d-cite key="zeng2026freehand"></d-cite>, but the environment still drifts: CLI flags change, OAuth tokens expire mid-session, containers restart. And multi-tenant deployments cannot hand every session an unrestricted shell; typed capability boundaries and permission gates remain mandatory wherever isolation and auditability matter.
- **What if models become natively stateful, replacing `messages[]` with continuous inference?** Transcript reconciliation would get simpler, much as hardware interrupts and DMA reshaped CPU-peripheral interfaces. But a stateful model still runs *inside* an inference cluster, while filesystems, databases, human operators, and deployment pipelines live *outside* it. Isolation, side-effect atomicity, and human override remain systems boundaries outside model weights.

### 4.3 Looking Ahead: The 100x Intelligence Litmus Test

The implication is neither to build prompt-heavy frameworks nor to abandon harness engineering while waiting for stronger models. Both mistakes come from treating cognitive scaffolding and execution runtime as one monolith. The question from the introduction separates durable engineering investment from disposable glue:

> **If tomorrow's underlying model became 100× more capable, would this component disappear, or would it become even more mission-critical?**

- **Components that disappear** (hand-tuned task routers, domain skill heuristics, rigid planning graphs, custom semantic memory pipelines) are cognitive scaffolding. Keep them thin, decoupled, and inexpensive to delete as the *Bitter Lesson* absorbs them.
- **Components that grow more mission-critical** (pause/resume reconciliation, cross-version session storage, capability versioning, OS sandboxing, rolling-deploy survival, deterministic replay) are the execution runtime. A 100× more capable model will run over longer horizons and touch higher-stakes external systems, so it needs these guarantees more, not less.

Recognizing where the *Bitter Lesson* stops clarifies what harness engineering is ultimately about: not teaching models how to think, but building **the reliable execution runtime between stateless intelligence and live operational reality**.

## Acknowledgments

Thanks to [Xiao-Wen Yang](https://njuyxw.github.io) for helpful discussions.

## Appendix: Audit Details

The audit in Section 2.2 is pinned to the following commits:

- **`SWE-agent/mini-swe-agent`** (`04d809c`): an academic minimalist Python coding harness built around a single-file execution loop.
- **`microsoft/FreeHand`** (`bd24c7a`): a 202-word prompt and a single `bash` tool.
- **`earendil-works/pi`** (`ed16d8e`): audited at two scopes, its classic CLI stack (`agent`, `ai`, `coding-agent`, `tui`, `mcp`, `schema`, `codemode`, `telemetry`) and its expanded core library stack adding `pi-durable` (34,200 SLOC), `pi-env` (12,985 SLOC), and `chord` (78,265 SLOC).
- **`deepseek-ai/deepseek-harness`** (`841f76d3`, `v0.2.3-alpha.3`): the non-experimental production core.

We count non-blank production source lines of code (SLOC), excluding tests, benchmarks, fixtures, snapshots, examples, documentation, build scripts, and vendored dependencies. Every production file is assigned to one mutually exclusive category: **Cognitive Scaffolding (`C1`)** (system-prompt assembly, workspace context directives, semantic compaction, skills, plan/todo/goal/workflow heuristics), **Multi-Agent Delegation (`C2`)** (subagent/team orchestration), four **Execution Runtime** subsystems (**`R1`** Core Loop, Durable State & Sessions; **`R2`** LLM Wire Protocol, Providers & Auth; **`R3`** Env Execution, Tools, Sandbox, MCP & Approvals; **`R4`** Extensibility, Plugin/RPC Platform & Telemetry), and **Client UI** (Web, Desktop, TUI, and CLI presentation shells). **Headless Runtime** is the share of `R1–R4` after excluding Client UI<d-footnote>In <code>mini-swe-agent</code>, prompt templates live in external YAML configuration files (1,162 non-blank lines across 8 benchmark variants) rather than Python source code. In <code>deepseek-harness</code>, <code>R2</code> appears compact (3.8% of core SLOC) partly because <code>packages/llm/llm-pi-ai</code> delegates multi-provider wire normalization to <code>pi-ai</code> as an external dependency. Full repository totals including experimental packages and personal-server apps follow the same pattern (<code>deepseek-harness</code> full monorepo: 679.0K SLOC, 90.7% headless runtime; <code>pi</code> full monorepo: 500.4K SLOC, 98.7% headless runtime).</d-footnote>.

| Harness (Scope) | SLOC | `C1` | `C2` | Runtime (`R1–R4`) | UI | Headless Runtime |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| **mini-swe-agent** (`src/` Python) | 3,659 | 0.0% | 0.0% | 90.1% | 9.9% | **100.0%** |
| **FreeHand** (`src/` + `desktop/`) | 31,313 | 1.4% | 0.0% | 30.8% | 67.8% | **95.6%** |
| **Pi Classic CLI** (`agent+ai+cli+tui+mcp`) | 142,104 | 1.7% | 0.0% | 65.5% | 32.8% | **97.5%** |
| **Pi Core Libraries** (`packages/` + `durable/env/chord`) | 269,981 | 1.1% | 0.0% | 80.4% | 18.5% | **98.6%** |
| **DeepSeek Harness** (Non-Exp Core) | 498,693 | 3.8% | 2.3% | 45.8% | 48.1% | **88.3%** |

Within the `deepseek-harness` core, `core/system-prompt` is 1,040 SLOC (0.21%) and `core/agent-loop` is 1,993 SLOC (0.40%); all cognitive scaffolding packages combined are 3.84% of the code (7.40% of the headless backend). Multi-OS sandboxing (`bwrap`, Landlock, Seatbelt, Windows ACL) takes 3,748 SLOC and the Cordis host/client plugin runners take 28,013 SLOC. In `mini-swe-agent`, the 172-SLOC core loop (`default.py`) sits inside 1,755 SLOC (48.0%) of LLM wire/cache/retry normalization and 811 SLOC (22.2%) of Docker, Singularity, and Bubblewrap isolation wrappers.

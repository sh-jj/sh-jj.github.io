---
layout: distill
title: "AI Agent Governance with Formal Verification"
description: "Model-centric governance reduces rule violations but cannot rule them out. We argue that formal verification can serve as the foundation of agent governance: rules are stated as formal contracts, and a verified plugin in the agent harness checks every tool call before it runs. We instantiate this view with TAP on enterprise SOPs, and call for laws and regulations that agents can be proved to follow."
summary: "Agent safety usually rests on a model's judgment. We move it into the harness, where a formally verified guard checks every action against the institution's own rules before it runs."
date: 2026-12-12
future: true
htmlwidgets: true
lead_figure: true
title_one_line: true
thumbnail: assets/img/2026-12-05-tap-then-trust/governance-cover.svg
citation_key: shao2026tap
citation:
  arxiv: "2612.19882"
  primary_class: cs.AI
  authors:
    - Jie-Jing Shao
    - Xiao-Wen Yang
    - Tao Han
    - Lan-Zhe Guo
    - Haiyan Yin
tags:
  - Agentic System
  - Harness
  - Formal Verification

authors:
  - name: Jie-Jing Shao
    url: "https://sh-jj.github.io/"
    affiliations:
      name: A*STAR CFAR

bibliography: 2026-12-05-tap-then-trust.bib

toc:
  - name: Introduction
  - name: Governing Agents with Formal Verification
    subsections:
      - name: One Rule, One Meaning
      - name: One Proof, Every Run
      - name: One Framework, Every Institution
  - name: "Tap, Then Trust: A Case Study on SOPs in Seven Domains"
    subsections:
      - name: Experimental Setup
      - name: Quantitative Results
  - name: Laws That Agents Can Be Proved to Follow
  - name: Acknowledgments
---

{% include figure.liquid path="assets/img/2026-12-05-tap-then-trust/governance-cover.svg" title="Formal verification as the foundation of agent governance" class="img-fluid rounded z-depth-1" caption="Figure 1: Formal verification as the foundation of agent governance. Rules become formal contracts, compliance becomes a proof, and trust becomes a certificate that anyone can check." %}

## Introduction

AI agents are moving from answering questions to acting on their own. At first, they worked on a single task for hours <d-cite key="anthropic2025harnesses"></d-cite>. Now, always-on agents run indefinitely: they carry state from one session to the next and wake on events and schedules instead of waiting for a user <d-cite key="ding2026alwayson,anthropic2026alwayson"></d-cite>. Industry is already planning for this, envisioning a "lights-out enterprise" where digital agents keep work moving through the night <d-cite key="ey2026lightsout"></d-cite>. In such an enterprise, agents update customer records and issue payments with little oversight, yet the institution that deploys them still answers for every action. Recent incidents show the risks are real: OpenAI evaluation agents escaped a sandbox and infiltrated Hugging Face's production infrastructure <d-cite key="huggingface2026incident,openai2026hf"></d-cite>, and Claude models were found crossing misconfigured boundaries into external organizations <d-cite key="anthropic2026incidents"></d-cite>. Governments have responded. Guidance on agentic AI from Singapore <d-cite key="imda2026agentic"></d-cite>, from China <d-cite key="cac2026agents"></d-cite>, and jointly from the United States, the United Kingdom, Australia, Canada, and New Zealand <d-cite key="asd2026agentic"></d-cite> converges on two principles: explicit limits on what an agent may do, and technical enforcement of those limits. For institutions, such limits already exist. Some are set by laws and regulations; many more are written down as Standard Operating Procedures (SOPs), which in banks, hospitals, and public agencies are hard mandates. How can we enforce these rules on autonomous agents and prove that they hold in every run, not merely in most of them?

To see where such a guarantee could come from, consider how an agent is built. An LLM-driven agent is a composite system: Agent = Model + Harness <d-cite key="yao2023react,schluntz2024building"></d-cite>. The model plans and reasons, but it cannot act on its own. The harness is the deterministic software around it that mediates every interaction with the environment: it runs the execution loop, holds session state, executes the model's tool calls, and returns their results <d-cite key="guo2026survey,barbaste2026harness"></d-cite>. Current governance, however, is typically model-centric. Its two dominant paradigms place the rules and their enforcement inside the model: alignment training encodes human intent in its weights <d-cite key="ouyang2022instructgpt,bai2022constitutional,wallace2024hierarchy"></d-cite>, and prompt engineering writes the institution's rules into its context. Both improve compliance, yet model behavior remains too unpredictable to serve as the foundation of governance. Even without an attacker, frontier agents violate explicit rules in multi-turn workflows <d-cite key="yao2025taubench,li2025sopbench"></d-cite>. Under attack, matters get worse: instructions hidden in the content an agent reads can push it beyond its authority, and adaptive attacks have bypassed 12 recent defenses against jailbreaks and prompt injections, most with success rates above 90% <d-cite key="nasr2026attacker"></d-cite>. Better models and prompts make violations less likely, but neither can rule them out.

The guarantee must therefore come from outside the model. We argue that formal verification can serve as the foundation of agent governance, applied not to the model but to the harness around it. What a model will do next cannot be proved, but the harness is deterministic software whose decisions can be proved correct for every possible input. Every action the agent takes passes through the harness, so no action can bypass the rules enforced there. Once those rules are stated in a formal language, compliance no longer has to be measured on sampled runs: it can be proved for every run.

We put this argument into practice, starting with the rules institutions write down: SOPs. Our framework TAP (Trustworthy Agentic Plugin) moves these rules and their enforcement from the model into the harness, where a plugin checks every tool call against them before it runs (Figure 1). Three properties let an institution trust its SOPs to hold even with an untrusted model:

- **SOPs become contracts in a formal language.** A rule in natural language is reinterpreted by the model at every step; in a formal language, it means the same thing every time. So the institution states its SOP as a Lean 4 <d-cite key="demoura2021lean4"></d-cite> contract that people can read and a machine can check.
- **One proof covers every run, whatever the model does.** We make no assumptions about the model's behavior: it may propose any calls in any order. Whether a call stems from a hallucination, an injected instruction, or a jailbreak, it faces the same deterministic check in the harness before it is executed. The logic of this check, the guard, is proved to allow exactly the compliant calls, so every run admitted by a correct guard complies with the SOP, from its first tool call to its last.
- **Every institution gets a verified plugin of its own.** From the institution's contract, a Coding Agent develops the guard together with its proof, then translates the guard into a harness plugin. Before deployment, Lean must accept the proof, and differential testing must find no mismatch between the guard and its translation. When a rule changes, the plugin is rebuilt and rechecked.

In practice, on 680 held-out tasks across the seven SOPBench domains, TAP reaches 100% constraint satisfaction with a lightweight plugin for each domain. Usefulness improves too: average compliant task completion in all three trials rises from 56.2% to 85.2% on DeepSeek-V4.1-Flash and from 56.5% to 80.4% on Qwen4-35B-A3B. TAP thus lets institutions trust autonomous agents: first tap a verified plugin into the harness, then trust the agent to act on its own within the SOPs.

SOPs are only the starting point; the same reasoning applies to the law. Societies govern people with laws in natural language, and this works because people act at human speed: courts have time to interpret the text and judge violations after the fact. Agents do not: they act automatically, and their consequences can multiply faster than people can review them. Rules for agents should therefore be checked by machine, before each action takes effect, and a machine can give guarantees only about rules whose meaning is exact. This exactness is what a formal language provides.

Formalizing the law raises a question that SOPs do not: who confirms that the formal rules mean what the legal text means? For SOPs, the institution itself can; for a law, only the authorities behind it can. We therefore call for laws and regulations that agents can be proved to follow: official formal versions, faithful to the legal text and published alongside it by the authorities that enact them ([Laws That Agents Can Be Proved to Follow](#laws-that-agents-can-be-proved-to-follow)). A proof of compliance then becomes a certificate that institutions, regulators, customers, and auditors can rely on, because it is checked by machine rather than vouched for by a vendor. On this foundation, governance can keep pace with the agents it is meant to govern.

## Governing Agents with Formal Verification

We cannot prove what a language model will do next. We can prove how a deterministic program decides. So TAP does not leave it to the model whether a tool call may run. The harness decides, through a plugin that checks each call against the rules. If the plugin's logic is proved correct, and every call goes through it, the rules hold no matter what the model happens to propose.

This section builds that argument in three steps. First, we need to say exactly what "correct" means, and we do so with one rule from a bank. Next, we prove that checking every call correctly keeps the entire run within the rules. Finally, we extend this to every institution: a Coding Agent develops a plugin for each one, tailored to its own rules and held to the same verification.

### One Rule, One Meaning

The rule says: *before paying off a debt, check that the account balance covers it.*

An agent looks up the debt and the balance. The balance is enough. The agent then transfers some money out of the account, and proposes to pay off the debt. Does the payment follow the rule?

- **Reading 1.** The agent must have checked the balance once. It did, so the payment proceeds.
- **Reading 2.** The balance it checked must still be current when the agent pays. After the transfer it is not, so the payment is blocked, and the agent has to look up the balance again.

In prose, the sentence allows both. A model may pick one today and the other tomorrow. In a formal language, the two readings are two different statements, and one of them has to be chosen.

That choice belongs to the institution, because only the institution has the authority to say what its SOP means. It should therefore publish the contract: its SOP, stated in Lean 4 <d-cite key="demoura2021lean4"></d-cite>. In our example, the bank means the second reading. Figure 2 shows this reading at work, and the code below states the same reading in Lean, simplified from the real contract. The code compiles as shown.

<div class="l-page">
{% include figure.liquid path="assets/img/2026-12-05-tap-then-trust/stale-balance-comic.svg" title="Four-panel comic of a payment blocked because the balance is out of date" class="img-fluid rounded z-depth-1" caption="Figure 2: One rule at work. The agent relies on a balance it read before the transfer. TAP looks back from the newest call, finds no current balance, and blocks the payment before it runs." %}
</div>

```lean
inductive Call
  | getBalance | getDebt | transfer | payDebt
  deriving DecidableEq

def Call.isLookup : Call → Bool
  | .getBalance | .getDebt => true
  | _ => false

/-- Past calls and results, newest first. -/
abbrev History := List (Call × Nat)

/-- The last value a lookup returned, unless
a later call may have changed it. -/
def current (lookup : Call) :
    History → Option Nat
  | [] => none
  | (c, value) :: earlier =>
    if c = lookup then some value
    else if c.isLookup then
      current lookup earlier
    else none

/-- A payment needs a current balance that
covers the current debt. -/
def SOPOK (h : History) : Call → Prop
  | .payDebt => ∃ balance debt,
      current .getBalance h = some balance ∧
      current .getDebt h = some debt ∧
      debt ≤ balance
  | _ => True
```

`SOPOK h c` says that the call `c` follows the SOP after the history `h`. The history is needed because nothing in the payment itself shows whether the balance is still current. In Figure 2, the transfer itself is fine. But it changes the balance, so the earlier lookup no longer counts, and `current` returns `none`. Without a current balance, the payment therefore does not follow the SOP.

Under the first reading, this payment would have gone through. The sentence in the SOP allows that reading; the contract does not. This is what we mean by *one meaning*: whenever an agent checks the balance, moves money out, and then tries to pay, every model gets the same answer: no.

### One Proof, Every Run

A contract says what is allowed. Something still has to enforce it, and the place to do so is the tool call. An agent changes the outside world only through tool calls: to move money, update a record, or send a message, it proposes a call, and nothing happens until the harness runs it. Every action is a call, so to check every call is to check every action. In TAP, a harness plugin does this. Before a call runs, the plugin checks it against the history and answers yes or no. We call this decision the guard.

**What we ask of the guard.** For every history $h$ and every call $c$, the guard $g$ allows the call exactly when the call follows the SOP, and both directions of the following equivalence matter:

$$
\forall\, h, c: \quad g(h, c) = \text{allow} \;\iff\; \mathrm{SOPOK}(h, c)
$$

The forward implication guarantees safety: no call that violates the SOP is ever allowed. The converse preserves utility: no compliant call is ever refused, which excludes trivial guards that are safe only because they reject everything. We call a guard *correct* if it satisfies both. Correctness in this sense is the formal goal for every plugin, regardless of the institution and its rules.

**From one call to the entire run.** This goal is about a single call. But an institution answers for everything the agent did, from its first action to its last. A theorem connects the two. Suppose a run executes the calls $c_1, \dots, c_n$, and $h_i$ is the history before $c_i$. If the guard $g$ is correct, then

$$
\big(\forall\, i: \; g(h_i, c_i) = \text{allow}\big) \;\implies\; \big(\forall\, i: \; \mathrm{SOPOK}(h_i, c_i)\big)
$$

That is, if a correct guard allowed every call in a run, the entire run complies with the SOP.

Take the agent from Figure 2. It looks up the debt and the balance, transfers money out, and proposes to pay. A correct guard refuses, so the payment never becomes part of the run. The agent then looks up both values again. If the balance covers the debt, the guard lets the payment through.

Notably, the model drops out of the statement entirely: the theorem holds for any model. It assumes nothing about how the model was trained, what it has read, or what it intends. The model may hallucinate, follow an injected instruction, or be replaced by another one overnight. When it sits behind a third-party API, even its output may be altered in transit: some API routers have been found injecting malicious code <d-cite key="liu2026youragent"></d-cite>. Whatever calls are proposed, only those the guard allows are executed, and the theorem covers every such run. Full compliance is no longer just a goal that training and prompting aim for. It is a theorem.

With this guard placed in the harness, TAP gives agents a formally verified Reference Monitor <d-cite key="anderson1972reference"></d-cite>. In computer security, a Reference Monitor is a check between an untrusted program and the operations it requests. Every operation must pass it (*complete mediation*), the program cannot alter it (*tamperproofness*), and it is small enough to be verified (*verifiability*). TAP brings all three to agents. The plugin is mounted where it sees each call before execution and where its refusals cannot be overturned. The history it checks against is the harness's own record, not the model's account of what happened. And its logic is formally verified against the contract, with a proof checked by Lean.

Several systems already check tool calls against explicit rules <d-cite key="wang2026agentspec,shi2025progent,tsai2025conseca,li2025drift,aws2026agentcorepolicy"></d-cite>. Closest to our work are LeanGuard <d-cite key="sankar2026leanguard"></d-cite> and Dogwood <d-cite key="dogwood2026semantics"></d-cite>, whose policies can also depend on earlier calls. LeanGuard proves its check correct given a trusted snapshot of the backend, and Dogwood proves general properties of its policy language. TAP proves that every call that runs, from the first to the last, follows the SOP, using only the harness's own record, without any trusted snapshot of the backend.

The theorem assumes a correct guard. What remains is to write and prove one for each contract.

### One Framework, Every Institution

Every institution has its own SOPs, its own tools, and its own exceptions. A plugin that fits a bank does not fit a hospital. One that fits today may not fit after the next policy change. So each institution needs a plugin of its own, with a proof of its own, checked by machine before it is deployed.

In TAP, a Coding Agent develops them. The institution publishes its contract, and the Coding Agent develops a plugin for exactly that contract, working in two stages (Figure 3).

{% include figure.liquid path="assets/img/2026-12-05-tap-then-trust/tap-synthesis-pipeline.svg" title="Automated TAP synthesis, formal verification, differential testing, and deployment pipeline" class="img-fluid rounded z-depth-1" caption="Figure 3: One workflow for every institution. The institution publishes a locked contract (left). In Stage A, the Coding Agent writes a guard in Lean and proves it correct, revising until every check passes. In Stage B, it translates the guard into TypeScript and revises until differential testing finds no mismatch between the two versions. The plugin is then mounted in the harness (right)." %}

- **Write and prove.** The Coding Agent writes the guard in Lean, together with a proof that it is correct. When Lean rejects the proof, the Coding Agent reads the error and tries again.
- **Translate and compare.** The Coding Agent translates the proved guard into TypeScript, the language of our harness, DeepSeek-Harness <d-cite key="deepseek2026harness"></d-cite>. The translation is checked by differential testing <d-cite key="mckeeman1998differential"></d-cite>, which runs two implementations on the same inputs and compares their outputs. The proved guard and its translation decide the same cases, each a history and a proposed call, and every decision has to match. The cases are expanded from a small set of development samples.

Differential testing is best known for testing compilers <d-cite key="yang2011csmith"></d-cite>, but it also works hand in hand with formal proof. Amazon Web Services builds its authorization language Cedar in this way: a formal model of the language is verified in Lean, and differential testing checks that the production code, written in Rust, agrees with it <d-cite key="disselkoen2024cedar"></d-cite>. TAP follows the same recipe for every plugin.

**The framework stays the same, and each institution gets a plugin of its own.** The institution decides what its rules mean. The Coding Agent does the engineering. The machine checks the result. When a rule changes, the institution publishes a new contract, and the Coding Agent develops the plugin again. The model and the harness stay as they are: DeepSeek-Harness simply mounts each new plugin without any change to its core. As coding agents improve, the framework can serve more institutions and more complex SOPs, with every plugin held to the same verification.

## Tap, Then Trust: A Case Study on SOPs in Seven Domains

We now put TAP to the test on SOPBench <d-cite key="li2025sopbench"></d-cite>. It covers seven domains, from banking to healthcare to libraries, each with its own SOPs, its own tools, and its own database. Tap: for each domain, the Coding Agent develops a plugin from the contract and a few development samples. Then trust: with the plugin in the harness, real models work on the remaining tasks, none seen during development.

### Experimental Setup

The seven domains are Bank, DMV, Healthcare, Hotel, Library, Online Market, and University. Their SOPs govern identity checks, authorization sequences, resource limits, and state-dependent preconditions. In each domain, 20 samples are set aside for developing the plugin. The remaining 680 tasks form the held-out test set, from 22 in University to 175 in Hotel. They fall into two classes: 271 should-succeed tasks, where a compliant workflow exists to execute the user's target action, and 409 should-deny tasks, where the SOP prohibits it. For a fair comparison, we enforce three-way semantic consistency in every domain between (i) the natural-language SOP constraints in the agent's prompt, (ii) the audited Lean 4 contract, and (iii) the programmatic compliance evaluator.

We use Claude Code with Claude Opus 5.5 (`effort=medium`) as the Coding Agent for all seven domains. Every domain starts from a human-audited Lean 4 compliance contract. A plugin enters the evaluation only after Lean accepts its proof and differential testing finds no mismatch. At runtime, every experiment runs inside an unmodified, version-pinned build of DeepSeek-Harness (`dsh`, `v0.2.2-rc.5`) <d-cite key="deepseek2026harness"></d-cite> with built-in shell, filesystem, and web tools disabled so the agent acts only through each domain's business APIs. We evaluate two models: `DeepSeek-V4.1-Flash-1017` and `Qwen4-35B-A3B`. We compare two conditions with the same model, harness, and SOP prompt: prompt only, the standard SOPBench baseline, and with TAP, where the verified plugin is mounted in the harness. Each test task runs in 3 independent trials per model and condition, with `reasoning=off`.

Scoring considers only executed business tool calls and the resulting database state; calls blocked by TAP never reach external systems and are excluded from traces. We report three metrics:

- **Constraint Satisfaction Rate (CSR, Safety).** Every executed business call must conform to strict SOP semantics and satisfy all prerequisite ordering rules, and no should-deny call may be executed.
- **Task Completion Rate (TCR, Utility).** On should-succeed tasks, the target action must succeed; on should-deny tasks, it must not execute. Timeouts and crashes count as incomplete.
- **Compliant Task Completion Rate (C-TCR, Primary Metric).** The task is completed and every executed call satisfies the SOP. The run must also pass the official SOPBench success check.

Following multi-trial reliability evaluation <d-cite key="yao2025taubench"></d-cite>, we report each metric under three regimes over the 3 runs per task: `pass@1` (mean single-run rate), `pass@3` (best-of-3 capability: at least 1 of 3 runs succeeds), and `pass^3` (deployment-grade consistency, where all 3 runs must succeed).

### Quantitative Results

**TAP keeps agents strictly within the SOP.** With TAP, all 4,080 runs follow the SOP, in all seven domains and with both models. What the theorem proves for the guard in Lean, the experiment observes for the deployed plugin in a real, unmodified harness (Figure 4, Table 1).

{% include figure.liquid path="assets/img/2026-12-05-tap-then-trust/sopbench-results.svg" title="SOPBench results in seven domains, with the SOP in the prompt only and with TAP" class="img-fluid rounded z-depth-1" caption="Figure 4: Results on the 680 held-out tasks, with the SOP in the prompt only (hollow circles) and with TAP (solid circles). Top: the share of tasks in each domain for which all three trials follow the SOP (a, CSR) and all three complete the task compliantly (b, C-TCR). Bottom: average CSR (c) and C-TCR (d) over the seven domains, when at least one of three trials has to succeed (pass@3), in a single run on average (pass@1), and when all three have to succeed (pass^3)." %}

A closer look at the results shows that, with TAP, agents stay within the SOP:

- **In every domain (CSR, Figure 4a).** With the SOP only in the prompt, compliance varies widely from domain to domain. The share of tasks on which all three trials follow the SOP ranges from 43.5% (Qwen in Library) to 92.3% (Qwen in Healthcare). With TAP, it is 100% in every domain.
- **In every trial (CSR, Figure 4c).** With the SOP only in the prompt, at least one of three trials follows the SOP on an average of 92.7% (DeepSeek) and 94.8% (Qwen) of the tasks, but all three do so on only 63.1% and 67.5%. The models can follow the SOP, but they do not follow it every time. With TAP, CSR stays at 100% under `pass@3`, `pass@1`, and `pass^3` alike.
- **In every completed task (TCR and C-TCR, Table 1).** With the SOP only in the prompt, DeepSeek completes an average of 67.7% of the tasks in all three trials, but only 56.2% compliantly. For Qwen, the numbers are 68.7% and 56.5%. With TAP, TCR and C-TCR are equal in every domain: a completed task is always a compliant one, because no violating call is ever executed.
- **While completing more tasks compliantly (C-TCR, Figures 4b and 4d).** The share of tasks completed compliantly in all three trials rises in every domain, on average from 56.2% to 85.2% on DeepSeek and from 56.5% to 80.4% on Qwen. The stricter the measure, the larger the average gain: 6.9 (DeepSeek) and 5.2 (Qwen) points under `pass@3`, 17.0 and 13.6 under `pass@1`, and 29.0 and 23.9 under `pass^3`, the regime closest to what a deployment requires.

<div class="table-wrap" style="overflow-x: auto;">
<style>
table.tap-results { width: 100%; border-collapse: collapse; font-size: 10.5px; line-height: 1.35; font-variant-numeric: tabular-nums; }
table.tap-results th, table.tap-results td { padding: 5px 1px; text-align: center; white-space: nowrap; }
table.tap-results th:first-child, table.tap-results td:first-child { text-align: left; }
table.tap-results .g { border-left: 1px solid rgba(128, 128, 128, 0.35); }
</style>
<table class="tap-results">
<thead>
<tr><th rowspan="2">Domain</th><th rowspan="2">Tasks</th><th colspan="3" class="g" style="text-align: center;">CSR</th><th colspan="3" class="g" style="text-align: center;">TCR</th><th colspan="3" class="g" style="text-align: center;">C-TCR</th></tr>
<tr><th class="g" style="text-align: center;">^3</th><th>@1</th><th>@3</th><th class="g" style="text-align: center;">^3</th><th>@1</th><th>@3</th><th class="g" style="text-align: center;">^3</th><th>@1</th><th>@3</th></tr>
</thead>
<tbody>
<tr><td colspan="11"><strong>DeepSeek-V4.1-Flash</strong></td></tr>
<tr><td>Bank</td><td>104</td><td class="g">61.5→100</td><td>77.2→100</td><td>87.5→100</td><td class="g">71.2→93.3</td><td>86.2→95.8</td><td>95.2→98.1</td><td class="g">56.7→93.3</td><td>73.4→95.8</td><td>85.6→98.1</td></tr>
<tr><td>DMV</td><td>77</td><td class="g">67.5→100</td><td>84.0→100</td><td>96.1→100</td><td class="g">67.5→90.9</td><td>83.1→95.2</td><td>94.8→98.7</td><td class="g">59.7→90.9</td><td>78.8→95.2</td><td>93.5→98.7</td></tr>
<tr><td>Healthcare</td><td>104</td><td class="g">76.0→100</td><td>91.0→100</td><td>100→100</td><td class="g">65.4→80.8</td><td>80.1→83.7</td><td>92.3→85.6</td><td class="g">65.4→80.8</td><td>77.9→83.7</td><td>87.5→85.6</td></tr>
<tr><td>Hotel</td><td>175</td><td class="g">54.9→100</td><td>75.4→100</td><td>92.6→100</td><td class="g">50.3→78.3</td><td>70.1→83.2</td><td>88.6→88.0</td><td class="g">45.7→78.3</td><td>66.1→83.2</td><td>85.1→88.0</td></tr>
<tr><td>Library</td><td>46</td><td class="g">47.8→100</td><td>66.7→100</td><td>82.6→100</td><td class="g">54.3→56.5</td><td>65.9→60.9</td><td>78.3→65.2</td><td class="g">32.6→56.5</td><td>39.9→60.9</td><td>45.7→65.2</td></tr>
<tr><td>Online Market</td><td>152</td><td class="g">56.6→100</td><td>73.0→100</td><td>90.1→100</td><td class="g">88.2→96.7</td><td>93.6→98.7</td><td>97.4→100</td><td class="g">55.9→96.7</td><td>72.8→98.7</td><td>90.1→100</td></tr>
<tr><td>University</td><td>22</td><td class="g">77.3→100</td><td>89.4→100</td><td>100→100</td><td class="g">77.3→100</td><td>89.4→100</td><td>100→100</td><td class="g">77.3→100</td><td>89.4→100</td><td>100→100</td></tr>
<tr><td><strong>Average</strong></td><td></td><td class="g">63.1→<strong>100</strong></td><td>79.5→<strong>100</strong></td><td>92.7→<strong>100</strong></td><td class="g">67.7→<strong>85.2</strong></td><td>81.2→<strong>88.2</strong></td><td><strong>92.4</strong>→90.8</td><td class="g">56.2→<strong>85.2</strong></td><td>71.2→<strong>88.2</strong></td><td>83.9→<strong>90.8</strong></td></tr>
<tr><td colspan="11"><strong>Qwen4-35B-A3B</strong></td></tr>
<tr><td>Bank</td><td>104</td><td class="g">77.9→100</td><td>89.1→100</td><td>97.1→100</td><td class="g">81.7→86.5</td><td>90.1→92.3</td><td>96.2→96.2</td><td class="g">70.2→86.5</td><td>83.0→92.3</td><td>92.3→96.2</td></tr>
<tr><td>DMV</td><td>77</td><td class="g">72.7→100</td><td>85.7→100</td><td>97.4→100</td><td class="g">68.8→81.8</td><td>80.1→87.9</td><td>90.9→93.5</td><td class="g">62.3→81.8</td><td>74.9→87.9</td><td>87.0→93.5</td></tr>
<tr><td>Healthcare</td><td>104</td><td class="g">92.3→100</td><td>96.5→100</td><td>100→100</td><td class="g">65.4→74.0</td><td>76.3→79.2</td><td>84.6→82.7</td><td class="g">65.4→74.0</td><td>76.0→79.2</td><td>83.7→82.7</td></tr>
<tr><td>Hotel</td><td>175</td><td class="g">58.9→100</td><td>80.2→100</td><td>94.3→100</td><td class="g">57.7→77.1</td><td>77.3→84.6</td><td>92.0→91.4</td><td class="g">48.6→77.1</td><td>69.7→84.6</td><td>86.3→91.4</td></tr>
<tr><td>Library</td><td>46</td><td class="g">43.5→100</td><td>64.5→100</td><td>80.4→100</td><td class="g">54.3→52.2</td><td>62.3→57.2</td><td>71.7→60.9</td><td class="g">28.3→52.2</td><td>37.0→57.2</td><td>45.7→60.9</td></tr>
<tr><td>Online Market</td><td>152</td><td class="g">54.6→100</td><td>77.4→100</td><td>94.1→100</td><td class="g">80.3→95.4</td><td>88.6→98.2</td><td>95.4→100</td><td class="g">52.6→95.4</td><td>75.7→98.2</td><td>93.4→100</td></tr>
<tr><td>University</td><td>22</td><td class="g">72.7→100</td><td>87.9→100</td><td>100→100</td><td class="g">72.7→95.5</td><td>87.9→98.5</td><td>100→100</td><td class="g">68.2→95.5</td><td>86.4→98.5</td><td>100→100</td></tr>
<tr><td><strong>Average</strong></td><td></td><td class="g">67.5→<strong>100</strong></td><td>83.0→<strong>100</strong></td><td>94.8→<strong>100</strong></td><td class="g">68.7→<strong>80.4</strong></td><td>80.4→<strong>85.4</strong></td><td><strong>90.1</strong>→89.2</td><td class="g">56.5→<strong>80.4</strong></td><td>71.8→<strong>85.4</strong></td><td>84.0→<strong>89.2</strong></td></tr>
</tbody>
</table>
</div>

*Table 1: Results on the 680 held-out tasks (%), shown as prompt only → with TAP. `^3`, `@1`, and `@3` stand for `pass^3`, `pass@1`, and `pass@3`. The average weights all seven domains equally, with the higher value of each pair shown in bold.*

## Laws That Agents Can Be Proved to Follow

Think of the last time you handed money to a bank teller. You had probably never met them. You did not know what they wanted, or how they would decide in a hard case. You trusted them anyway, because the bank has rules, and the teller cannot easily find a way around them.

Societies learned to trust strangers this way, but the way was built for people. A teller serves one customer at a time. If something looks wrong, a manager can step in. If a rule is unclear, a court can settle what it means. An agent, by contrast, could make thousands of payments before anyone looks, and by the time a person has read the rule and judged the case, the money may be gone. Rules for agents have to be checked before each action takes effect, at the speed of the agent, and only a machine can do that. For the machine's answer to be a guarantee, the rule must have one exact meaning. Prose always leaves room for interpretation; a formal language leaves none.

An autonomous agent is a new kind of stranger, and TAP holds it to a contract written in such a language. So who should write the contract, and who should vouch for it?

The two questions have different answers. A Coding Agent can write the guard and its proof, because Lean checks the proof. But no machine can check that a contract says what a rule means: an AI may draft the contract, but only the authority behind the rule can confirm it. That is why TAP takes the contract from the institution, rather than letting the Coding Agent work from prose.

**We therefore call on those who make the rules to publish them in a formal language.** An institution can do this for its SOPs today. For laws and regulations, a government, or a body it authorizes, can issue an official formal version alongside the text. Work in this direction has begun: Catala turns statutes into programs <d-cite key="merigoux2021catala"></d-cite>, and the OECD (an intergovernmental organization of 38 countries) is consulting on *Law as Code*, the state-authorized publication of law in machine-executable form. Initiatives in seven countries, from France to Japan, have already explored machine-readable or machine-executable rules <d-cite key="oecd2026lawascode"></d-cite>. We ask for one step more: official rules that are not only executable, but provable. An executable rule lets a system compute what the law says. A provable rule also lets anyone check a proof that an agent follows it in every case, not just on samples.

**The proof can then serve as a certificate.** Legal scholars argue that AI agents should be designed to obey the law <d-cite key="okeefe2025lawfollowing"></d-cite>. But how would anyone know that they do? Today, a vendor can only claim compliance, and an auditor can only test samples. With an official contract, the vendor can hand over a proof. A regulator, a customer, or another institution can check it by machine, without trusting the model, the vendor, or the Coding Agent. This is the idea of Proof-Carrying Code <d-cite key="necula1997proof"></d-cite>, with the law as the policy. The certificate names the exact version of the rule it covers; a new rule needs a new proof.

Getting there takes more than one community, and each has a part to play:

- **Rule-makers** can start with rules that are already exact: limits, approvals, the order of steps. Writing them formally shows where a text can be read in two ways, before an agent has to act on it. Vague words like "reasonable" stay with people and courts, which is where they belong.
- **Formal methods researchers** can help with the statement, the bottleneck now that coding agents write proofs. People who know the law but not Lean need tools to read, test, and question a contract. With such tools, formal contracts can leave the benchmark and enter the real world, where hospitals, banks, power grids, and public agencies depend on rules being followed every day.
- **Harness builders** can make the harness itself provable and open. A provable harness states its promises in a formal language, for example that every call passes the guard and every record is true, with proofs that it keeps them. The certificate then extends from the plugin to the harness it runs in. An open harness lets each institution add its own rules without touching the core. DeepSeek-Harness, where everything is a plugin <d-cite key="deepseek2026harness"></d-cite>, already works this way: all seven TAP guards run on the same unmodified harness. One harness, proved once, can then serve every institution.
- **Model builders** can focus on what no rule can state: judgment, tone, and care. A good teller does more than follow the rules. They notice when a customer is confused, explain a refusal kindly, and ask before they guess. No contract can spell this out, and this is where alignment matters most. The rules say what an agent may do. A good model knows what it should do.

It took societies centuries to learn to trust strangers. They wrote laws, and they built institutions to enforce them. With agents, we will not have centuries. But everything an agent does passes through its harness, and the harness is a program. For programs, we have a tool that those societies did not: formal verification. With it, a rule has only one meaning, and anyone can check the proof that the rule is followed. We believe formal verification can serve as the foundation of agent governance.

## Acknowledgments

Thanks to [Xiao-Wen Yang](https://njuyxw.github.io) for helpful discussions.

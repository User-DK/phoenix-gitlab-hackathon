# PHOENIX — Complete Technical Documentation

> This file covers everything: what PHOENIX is, how it works, how to set it up, how the GitLab platform integrates, how Claude is used, how chaos testing works, the green metrics math, and how to demo it.

---

## Table of Contents
1. [What PHOENIX Is](#1-what-phoenix-is)
2. [How GitLab Duo Flows & Agents Work](#2-how-gitlab-duo-flows--agents-work)
3. [Critical: When Does The Flow Actually Run?](#3-critical-when-does-the-flow-actually-run)
4. [The Safe Push Guide](#4-the-safe-push-guide)
5. [Full Architecture](#5-full-architecture)
6. [The 4-Phase Flow Explained](#6-the-4-phase-flow-explained)
7. [Anthropic Claude Integration (Free!)](#7-anthropic-claude-integration-free)
8. [Chaos Testing — Sandbox Architecture](#8-chaos-testing--sandbox-architecture)
9. [The 8 Custom Tools](#9-the-8-custom-tools)
10. [Green Metrics — The Math](#10-green-metrics--the-math)
11. [The Generated MR Format](#11-the-generated-mr-format)
12. [Category Prize: Green Agent](#12-category-prize-green-agent)
13. [Setting Up on GitLab](#13-setting-up-on-gitlab)
14. [Running the Demo](#14-running-the-demo)
15. [File Reference](#15-file-reference)

---

## 1. What PHOENIX Is

PHOENIX is a **self-healing infrastructure agent** built on the GitLab Duo Agent Platform.

**The problem it solves**: Small engineering teams (4–12 developers) deploy code that passes all CI tests and works in staging, but then crashes in production due to missing resilience patterns — no timeouts on HTTP clients, no circuit breakers, notification failures that cascade into checkout crashes. The fix is typically 20 lines of code. But nobody writes it during sprints because resilience code is:
- Tedious to implement correctly
- Hard to test without intentionally breaking things
- Invisible until it's 2am and PagerDuty is screaming

**What PHOENIX does**: After every successful staging deployment, PHOENIX automatically:
1. Reads the deployed codebase and maps service dependencies
2. Identifies missing resilience patterns (no timeout, no circuit breaker, no retry)
3. Uses Claude to diagnose root causes and plan fixes
4. Generates production-quality code fixes with chaos regression tests
5. Validates fixes work by running the chaos scenario again
6. Opens a Merge Request with a full report + green impact estimate

**What PHOENIX does NOT do**: Auto-merge. It always waits for human review.

**One sentence**: Break it before production does. Fix it before humans have to.

---

## 2. How GitLab Duo Flows & Agents Work

### Agents
An **Agent** in GitLab Duo is a named AI assistant with:
- A **system prompt** defining its personality, rules, and expertise
- A **toolset** — specific GitLab tools it can call (read files, create MRs, search code, etc.)
- **Visibility** — public or private to your group

Agents are created in `Automate > Agents` and appear in the AI Catalog. They use Anthropic Claude under the hood (provided free by the platform).

### Flows
A **Flow** in GitLab Duo is an orchestration definition that:
- Chains multiple Agent components together
- Passes outputs from one component as inputs to the next
- Can be triggered by events (pipeline events, @mentions, assignments)
- Runs in an ephemeral GitLab CI/CD runner — no persistent servers

Flows are **not code you write and run yourself**. They are YAML definitions that GitLab interprets. The platform handles execution, authentication, and cleanup.

### How They Relate
```
Flow
 └── Component 1 (uses Agent-style prompt + toolset)
      └── Output passed to...
 └── Component 2 (uses Agent-style prompt + toolset)
      └── Output passed to...
 └── Component 3 ...
```

PHOENIX defines its own prompts inline in `phoenix_flow.yml` rather than referencing external agents. This means the flow is fully self-contained in one YAML file.

---

## 3. Critical: When Does The Flow Actually Run?

### The Short Answer
**A flow NEVER runs automatically just because code is pushed to a repo.**

### The Long Answer

Flows only run when:

1. **A trigger you configured fires** — and triggers are configured per-project through `Automate > Triggers`, not in your code.
2. **You manually run it** — through `Automate > Flows > Run`

A trigger can be set to fire on:
- `Mention` — when the flow's service account is @mentioned in an issue/MR comment
- `Assign` — when the service account is assigned to an issue/MR
- `Assign reviewer` — when the service account is assigned as reviewer
- `Pipeline events: succeeded/failed/created/started` — when a pipeline changes state

**None of these fire on their own just from a `git push`** — a pipeline event fires when a pipeline succeeds, but you still need to have set up the trigger first, pointing to the correct flow.

### Practical Implication for Your Demo

```
Day 1: git push  →  Nothing flow-related happens ✅
Day 2: Set up flow in GitLab UI  →  Nothing happens yet ✅
Day 2: Configure trigger: Mention  →  Nothing happens yet ✅
Day 2: Open issue, type @ai-phoenix-...  →  Flow runs! ✅
```

You have complete control. The flow only runs when you want it to.

---

## 4. The Safe Push Guide

### First Push Commands

```bash
# Navigate to your project
cd C:\Users\Daivik\Desktop\Hackathons\16951991

# Add remote (replace with your actual hackathon group URL)
git remote add origin https://gitlab.com/hackathon-group-2024/your-team/phoenix-agent.git

# Stage all files
git add .

# Commit — no special flags needed, flow won't run
git commit -m "feat: PHOENIX self-healing infrastructure agent

- GitLab Duo custom flow (4-component sequential pipeline)
- GitLab Duo custom agent with 14 tools
- Sample vulnerable FastAPI microservices (demo target)
- Toxiproxy chaos engine (local Docker, zero cost)
- 8 custom tools: chaos_inject, chaos_observe, resilience_scan,
  service_topology, fix_writer, test_writer, mr_creator, green_metrics
- Jinja2 resilience code templates (circuit breaker, retry, timeout)
- Green Impact calculator (transparent CO2 math)
- .gitlab-phoenix.yml user configuration
- .gitlab-ci.yml with PHOENIX CI stage"

# Push
git push -u origin main
```

### What Happens After Push
- **Pipeline**: Runs your `.gitlab-ci.yml` — the `build`, `test`, `deploy:staging`, and `phoenix:analyze` stages
- **Flows**: Nothing — no flow is configured yet
- **Agents**: Nothing — no agent trigger is configured yet
- **MRs**: Nothing created automatically

### About the `[skip ci]` Flag (Not Needed, But Available)
If you ever want to push without running the CI pipeline at all:
```bash
git commit -m "docs: update readme [skip ci]"
```
This skips CI entirely. But again — even with CI running, the PHOENIX flow won't auto-trigger without a configured trigger.

---

## 5. Full Architecture

### System Diagram (Text Version)

```
GITLAB PLATFORM
├── Repository (your code)
│   ├── agents/phoenix_agent.yml       ← Agent definition
│   ├── flows/phoenix_flow.yml         ← Flow definition
│   ├── .gitlab-phoenix.yml            ← User config
│   └── sample-app/                    ← Vulnerable services (demo target)
│
├── Automate > Flows
│   └── PHOENIX Self-Healing Flow      ← Created from phoenix_flow.yml
│       └── Trigger: @mention / pipeline:succeeded
│
├── Automate > Agents
│   └── PHOENIX Agent                  ← Created from phoenix_agent.yml
│
├── CI/CD Pipeline (on push)
│   ├── build ──────────────────────────────────┐
│   ├── test ───────────────────────────────────┤ Standard CI
│   ├── deploy:staging ─────────────────────────┘
│   └── PIPELINE SUCCEEDS → fires trigger → Flow runs
│
└── PHOENIX Flow Execution (in ephemeral runner)
    ├── Phase 1: Context Assembler
    │   └── Reads files, topology, config via GitLab tools
    ├── Phase 2: Chaos Runner
    │   └── Analyzes code for failure modes (Claude)
    ├── Phase 3: Failure Analyzer
    │   └── Root cause + remediation plan (Claude)
    └── Phase 4: Fix Generator
        └── Code + tests + MR (Claude + GitLab tools)
            ↓
            📋 Merge Request Created
```

---

## 6. The 4-Phase Flow Explained

### Phase 1: Context Assembler
**Tool usage**: `list_repository_tree`, `get_repository_file`, `gitlab_blob_search`, `get_commit_diff`

**What it does**:
- Maps service topology from `docker-compose.yml`
- Identifies which files changed in the recent deploy (`get_commit_diff`)
- Scans for existing resilience patterns (existing timeouts, retries, circuit breakers)
- Reads `.gitlab-phoenix.yml` for user-configured thresholds
- Detects language/framework (Python/FastAPI, Node/Express, etc.)

**Output**: A JSON context map:
```json
{
  "service_topology": {"payment-service": ["payment-gateway", "notification-service"]},
  "changed_files": ["sample-app/payment_service/main.py"],
  "existing_patterns": {},
  "frameworks": {"payment-service": "python-fastapi"},
  "thresholds": {"timeout_budget_ms": 8000, "max_acceptable_error_rate": 0.20}
}
```

### Phase 2: Chaos Runner
**Tool usage**: `read_file`, `get_repository_file`

**What it does**:
- Reads the actual service code
- Uses Claude reasoning to simulate what would happen under chaos:
  - Latency spike: 5000ms on payment gateway → connection pool exhaustion
  - Service kill: notification-service down → checkout crashes
  - Intermittent errors: 30% of notification calls fail → 28% checkout error rate
- Builds "failure signatures" — structured observations of how each service fails

**Output**: List of failure signatures:
```json
[
  {
    "service": "payment-service",
    "chaos_scenario": "downstream_latency_5000ms on payment-gateway",
    "failure_mode": "connection_pool_exhaustion",
    "error_rate_peak": "94%",
    "existing_timeout_config": null,
    "existing_circuit_breaker": null
  }
]
```

### Phase 3: Failure Analyzer
**Tool usage**: `read_file`, `gitlab_blob_search`

**What it does**:
- Claude takes the failure signatures and the codebase context
- Identifies the ROOT CAUSE of each failure (not just the symptom)
- Classifies severity: Critical / High / Medium / Low
- Selects the correct resilience pattern to apply
- Chooses specific parameter values based on failure timing
- Flags blast radius (which endpoints are affected)

**Output**: Remediation plan:
```json
{
  "id": "F001",
  "severity": "critical",
  "title": "Missing timeout on payment-service calls",
  "fix_type": "circuit_breaker_with_timeout",
  "file": "sample-app/payment_service/main.py",
  "parameters": {
    "connect_timeout_ms": 2000,
    "read_timeout_ms": 8000,
    "circuit_breaker_threshold": 5,
    "circuit_breaker_recovery_s": 30
  }
}
```

### Phase 4: Fix Generator
**Tool usage**: `read_file`, `create_commit`, `create_merge_request`, `create_issue_note`

**What it does**:
- Reads the existing code to understand the current implementation style
- Generates minimal, production-quality code fixes:
  - Circuit breaker with `@circuit` decorator + timeout via `httpx.Timeout`
  - Retry with `@retry` (tenacity) + exponential backoff
  - Graceful degradation for non-critical services
- Generates chaos regression tests using Toxiproxy harness
- Calculates 🌱 Green Impact Estimate
- Generates the full MR narrative (findings → changes → validation → green metrics)
- Creates a commit on `phoenix/resilience-[service]` branch
- Opens the Merge Request on GitLab

---

## 7. Anthropic Claude Integration (Free!)

### Key Fact
**No Anthropic API key is needed.** From the hackathon docs:
> "Agents run within GitLab have access to the Anthropic Models by default. You can't change this in this sandbox."

Every flow component running on the GitLab Duo platform has automatic access to Claude Sonnet. This means:
- No API key setup
- No billing
- No rate limit concerns (within the platform's limits)

### Three Distinct Claude Reasoning Steps

PHOENIX deliberately splits Claude's work into three **focused** steps instead of one big prompt. This produces better, more auditable results:

| Step | Phase | Claude's Role | What Claude Reads |
|------|-------|--------------|-------------------|
| A | Failure Analyzer | Senior SRE — interpret failure data | Failure signatures + codebase context |
| B | Failure Analyzer | Solutions Architect — plan the fix | Root causes + framework info |
| C | Fix Generator | Technical Writer — explain the MR | Everything: findings, fixes, validation, green metrics |

### Why Three Steps?
- **Separation of concerns**: Each step has a clear role. Claude doesn't have to simultaneously be an SRE, architect, and writer.
- **Better reasoning**: Each step gets richer context because it can reference the previous step's output.
- **Auditability**: If a fix is wrong, you can trace exactly which reasoning step produced the bad output.

---

## 8. Chaos Testing — Sandbox Architecture

### Option A: Code Analysis Mode (Default — No Docker Needed)
PHOENIX reads the code and uses Claude to **reason** about what would happen under chaos. This is more than just "looking" — Claude simulates:
- What happens when a 5-second latency is injected on a service with no timeout
- Which connection pool slots get occupied
- What the error rate looks like over time
- How quickly (or not) the service recovers

This approach works in any GitLab CI runner with no extra infrastructure.

### Option B: Live Chaos Mode (Production-Grade, Uses Docker)
For teams who want literal chaos injection:

```
Services route through Toxiproxy:

payment-service (:8000)
    ↓ (all traffic to payment-gateway goes through)
Toxiproxy (:18001) ——→ payment-gateway (:8001)
    ↓ (all traffic to notification goes through)
Toxiproxy (:18002) ——→ notification-service (:8002)

PHOENIX controls Toxiproxy via REST API:
POST /proxies/payment-gateway/toxics
{ "type": "latency", "attributes": { "latency": 5000 } }
```

**Toxiproxy** is open-source (by Shopify), runs as a Docker container, costs nothing. The PHOENIX chaos engine (`chaos/toxiproxy_client.py`) wraps the REST API with Python.

To run live:
```bash
cd sample-app
docker compose up -d       # Starts services + Toxiproxy
cd ..
python -m agent.main --project-root .   # Live chaos testing
```

---

## 9. The 8 Custom Tools

| Tool | File | What It Does |
|------|------|-------------|
| **chaos_inject** | `agent/tools/chaos_inject.py` | Wraps Toxiproxy REST API. Injects latency, kills services, triggers intermittent errors. Tracks sessions for log correlation. |
| **chaos_observe** | `agent/tools/chaos_observe.py` | Sends test requests during chaos window. Collects error rate, latency percentiles (p99), error type distribution, stack trace summaries. |
| **resilience_scan** | `agent/tools/resilience_scan.py` | Uses Python AST + regex to scan source files for existing resilience patterns. Detects: `timeout=`, `@circuit`, `@retry`, `httpx.Timeout`, tenacity, circuitbreaker library, etc. Also flags vulnerabilities: HTTP clients with no timeout configured. |
| **service_topology** | `agent/tools/service_topology.py` | Parses `docker-compose.yml` to build a service dependency graph. Detects service-to-service connections via `depends_on` and environment variables ending in `_URL`. Computes blast radius. |
| **fix_writer** | `agent/tools/fix_writer.py` | Generates resilience code using Jinja2 templates + parameters. Supports: circuit_breaker_with_timeout, retry, timeout, graceful_degradation. Python and Node.js. |
| **test_writer** | `agent/tools/test_writer.py` | Generates chaos regression tests with Toxiproxy harness. Tests cover: latency survival, circuit breaker activation, recovery time, graceful degradation. |
| **mr_creator** | `agent/tools/mr_creator.py` | Generates the full PHOENIX Resilience Report MR description. Includes: findings table, changes table, validation results, green impact section, "what was not fixed" section. |
| **green_metrics** | `agent/tools/green_metrics.py` | Calculates sustainability impact. Formula: `wasted_cpu = error_rate × daily_requests × avg_cpu_s × retry_multiplier`. Converts to kWh using server power draw, then to CO₂ using configurable grid intensity. |

---

## 10. Green Metrics — The Math

### Why Green Metrics?

The core PHOENIX insight: **resilience failures waste compute**. Every request that crashes due to a missing timeout:
- Fails after consuming CPU processing the request
- Gets retried by the client (often 3× by default), tripling the waste
- Blocks a connection pool slot while the timed-out request hangs
- May trigger a cascade causing more requests to fail

Fixing the code doesn't just improve availability — it eliminates this waste.

### The Calculation

```
Step 1: Wasted compute BEFORE fix
wasted_cpu_seconds_per_day =
    error_rate_before         # e.g. 0.94 (94% of requests fail)
  × daily_request_volume      # e.g. 50,000 requests/day
  × avg_cpu_time_per_request  # e.g. 0.012s
  × retry_multiplier          # e.g. 3.0 (clients retry failed requests)

= 0.94 × 50,000 × 0.012 × 3.0
= 1,692 CPU-seconds/day

Step 2: Wasted compute AFTER fix
After applying circuit breaker:
- error_rate_after: 0.03 (3% — mostly circuit-breaker fast-fails)
- fail-fast means virtually no CPU consumed per failure
wasted_cpu_seconds_after =
    0.03 × 50,000 × 0.012 × 0.1   # 0.1 = fail-fast uses ~10% CPU
= 1.8 CPU-seconds/day

Step 3: Energy savings
saved_kwh_per_day =
    (1692 - 1.8) CPU-sec
  × 150 Watts (avg server CPU power)
  / 3,600,000 (Watts-per-sec → kWh)
≈ 0.07 kWh/day

Step 4: Annual CO₂
annual_co2_kg =
    0.07 kWh/day × 365 days
  × 475 gCO₂/kWh (configurable grid carbon intensity)
  / 1000 (grams → kg)
≈ 12 kg CO₂/year

→ Equivalent: driving ~77 km less per year per service
```

### Configuration
All parameters are configurable in `.gitlab-phoenix.yml`:
```yaml
green_metrics:
  daily_request_volume: 50000       # Your actual daily request volume
  avg_request_cpu_ms: 12            # From your APM tool
  grid_carbon_intensity_gco2_per_kwh: 475  # From electricitymap.org for your region
```

---

## 11. The Generated MR Format

Every PHOENIX MR follows this structure:

```markdown
## 🦅 PHOENIX Resilience Report — payment-service v2.4.1

**Triggered by:** Pipeline #4821 | Deployment: 2026-03-25 12:00 UTC
**Services analyzed:** payment-service | **Chaos scenarios:** 2 | **Fixes generated:** 2 | **Validated:** 2/2 ✅

---

### What PHOENIX Found

#### 🔴 Finding 1: Missing timeout on payment-service calls (Critical)
**Scenario:** Latency spike 5000ms on payment-gateway
**Observed:** Error rate spiked to 94% within 18 seconds
**Root cause:** payment-service has no timeout on downstream calls...
**PHOENIX determined:** Add circuit breaker + timeout...
**Fix:** `sample-app/payment_service/main.py`

---

### What Changed

| File | Change type | Lines |
|------|------------|-------|
| `payment_service/main.py` | Add circuit_breaker_with_timeout | +26 / -4 |
| `tests/chaos/test_f001_resilience.py` | New chaos regression tests | +64 / 0 |

---

### Validation Results

| Scenario | Before fix | After fix | Pass? |
|----------|-----------|-----------|-------|
| Gateway latency 5000ms | 94% errors, no recovery | 3% errors, 8s recovery | ✅ |

---

### 🌱 Green Impact Estimate

| Metric | Value |
|--------|-------|
| Wasted compute (before) | ~1,692 CPU-seconds/day |
| Wasted compute (after) | ~2 CPU-seconds/day |
| Reduction | 100% |
| Energy saved | ~0.07 kWh/day |
| CO₂ avoided | ~12 kg/year |

---

### ⚠️ What PHOENIX Did NOT Fix

- **DB connection pool sizing:** Requires infra config change beyond code scope.
```

---

## 12. Category Prize: Green Agent

### Why PHOENIX Qualifies

The Green Agent Prize asks for: *"AI agent that advances sustainability in software development... help users measure, understand, and reduce the environmental impact of their development activities."*

PHOENIX qualifies uniquely because:

1. **It reduces emissions at the root cause** — not by measuring carbon after the fact, but by eliminating the code-level waste that generates it
2. **Every MR has quantified green impact** — transparent, auditable math per merge request
3. **The insight is novel**: Resilience failures are a sustainability problem. Failed requests waste compute. Fixing them is environmental engineering.
4. **It's proactive, not reactive**: It prevents waste from ever reaching production

### About Anthropic (No Extra Work Needed)
Claude is built into the GitLab Duo platform and used automatically by all flows. PHOENIX uses Claude in 3 distinct steps. You can mention this in the submission as qualifying for the Anthropic category as well — it's free and automatic.

---

## 13. Setting Up on GitLab

### Step 1: Push Code
```bash
git add .
git commit -m "feat: PHOENIX self-healing infrastructure agent"
git push origin main
```
Nothing flow-related runs from this push.

### Step 2: Create the Flow
1. Project → `Automate > Flows` → **New flow**
2. Name: `PHOENIX Self-Healing Flow`
3. Paste contents of `flows/phoenix_flow.yml`
4. Visibility: Public
5. Click **Create**

### Step 3: Enable the Flow
1. Find the flow → click **Enable**
2. Select your project
3. Triggers:
   - ✅ **Mention** (for @mention demo)
   - ✅ **Pipeline events: succeeded** (for auto-trigger)
4. Click **Enable**
5. Note the service account name: `ai-phoenix-self-healing-flow-[group]`

### Step 4: Create the Agent (Optional, for Agent Demo)
1. `Automate > Agents` → **New agent**
2. Name: `PHOENIX Agent`
3. Paste system prompt from `agents/phoenix_agent.yml`
4. Select tools listed in the file
5. Enable in your project

### Step 5: Trigger PHOENIX
Open a new issue and comment:
```
@ai-phoenix-self-healing-flow-[yourgroup]

Analyze the payment-service in this repository.
Look for missing resilience patterns and create a merge request with fixes.
```

---

## 14. Running the Demo

### Local Demo (No GitLab needed, instant)
```bash
cd 16951991
pip install httpx pyyaml jinja2
python -m agent.main --project-root . --demo
```
Produces `output/phoenix_mr_description.md` and code fixes in ~2 seconds.

### GitLab Platform Demo
1. Ensure flow is enabled with @mention trigger
2. Open issue → @mention the service account → wait 2-3 minutes
3. Show the generated MR

### Demo Order (3 Minutes)
1. **[0:00-0:30]** Show the vulnerable code (`payment_service/main.py` — no timeout)
2. **[0:30-1:00]** Explain PHOENIX's loop: Break → Observe → Understand → Fix → Prove
3. **[1:00-2:00]** Show the @mention trigger → flow running → MR appearing
4. **[2:00-2:30]** Walk through the MR: finding, fix code, validation results, green metrics
5. **[2:30-3:00]** "PHOENIX never auto-merges. Humans review. Resilience engineering, automated."

---

## 15. File Reference

| File | Purpose |
|------|---------|
| `agents/phoenix_agent.yml` | GitLab Duo Agent definition — system prompt + tools |
| `flows/phoenix_flow.yml` | GitLab Duo Flow — 4-component sequential pipeline |
| `.gitlab-phoenix.yml` | User configuration — chaos thresholds, green metrics |
| `.gitlab-ci.yml` | CI/CD pipeline — includes PHOENIX stage |
| `agent/main.py` | Python orchestrator — runs all 7 phases |
| `agent/phases/context_assembler.py` | Phase 1: topology + pattern scan |
| `agent/phases/chaos_runner.py` | Phase 2: chaos scenarios + observations |
| `agent/phases/claude_reasoner.py` | Phase 3–4: Claude reasoning (3 steps) |
| `agent/phases/code_writer.py` | Phase 5: code generation |
| `agent/phases/validator.py` | Phase 6: validation |
| `agent/phases/mr_creator.py` | Phase 7: MR assembly |
| `agent/tools/chaos_inject.py` | Toxiproxy chaos injection |
| `agent/tools/chaos_observe.py` | Metrics collection |
| `agent/tools/resilience_scan.py` | AST/regex pattern scanner |
| `agent/tools/service_topology.py` | Docker Compose parser |
| `agent/tools/fix_writer.py` | Code generation with templates |
| `agent/tools/test_writer.py` | Chaos regression test generator |
| `agent/tools/mr_creator.py` | MR description builder |
| `agent/tools/green_metrics.py` | CO₂ savings calculator |
| `agent/prompts/failure_interpretation.txt` | Claude prompt A: SRE failure analysis |
| `agent/prompts/remediation_planning.txt` | Claude prompt B: fix design |
| `agent/prompts/mr_narrative.txt` | Claude prompt C: MR writing |
| `chaos/toxiproxy_client.py` | Toxiproxy REST API Python client |
| `chaos/scenarios.py` | Chaos scenario definitions |
| `sample-app/payment_service/main.py` | Vulnerable FastAPI service (demo target) |
| `sample-app/docker-compose.yml` | Docker Compose with Toxiproxy |
| `ARCHITECTURE.md` | Mermaid diagrams |
| `DEMO_GUIDE.md` | 3-minute video script |
| `SETUP_AND_DEMO.md` | GitLab setup instructions |
| `HACKATHON_SUBMISSION.md` | Submission answers |
| `README.md` | Project overview |

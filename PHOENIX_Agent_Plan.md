# PHOENIX — The Self-Healing Infrastructure Agent
### GitLab Duo Agent Platform Hackathon Submission Plan

---

## Table of Contents

1. [The Pain — A Story Worth Telling](#1-the-pain--a-story-worth-telling)
2. [The Idea in One Sentence](#2-the-idea-in-one-sentence)
3. [Why This Wins — Differentiation Analysis](#3-why-this-wins--differentiation-analysis)
4. [Full System Architecture](#4-full-system-architecture)
5. [The Agent Flow — Step by Step](#5-the-agent-flow--step-by-step)
6. [GitLab Duo Platform Integration](#6-gitlab-duo-platform-integration-tools-triggers-context)
7. [Anthropic Claude Integration](#7-anthropic-claude-integration)
8. [Green Agent Angle — The Sustainability Case](#8-green-agent-angle--the-sustainability-case)
9. [Technical Implementation Plan](#9-technical-implementation-plan)
10. [Output Design — What the MR Looks Like](#10-output-design--what-the-mr-looks-like)
11. [Judging Criteria Alignment](#11-judging-criteria-alignment)
12. [Risks, Mitigations & Scope Guardrails](#12-risks-mitigations--scope-guardrails)

---

## 1. The Pain — A Story Worth Telling

**The team:** 4 engineers at a Series A SaaS company. No SRE. No dedicated DevOps. One person who "knows how the infra works."

**The scenario:** They deploy version 2.4.1 to staging on a Thursday afternoon. CI passes. Tests are green. They push to production Friday morning.

Friday at 11pm — their payment service goes down. Their checkout microservice has no timeout configured for the payment gateway. When the gateway slows down during peak load, every request threads pile up, pool exhausts, and the whole service dies. No retry. No circuit breaker. No fallback.

**The root cause** was knowable. The fix was ~20 lines of code. But nobody had time during the sprint to write resilience logic. It wasn't in any test because no test ever simulated "payment gateway is slow." The staging environment ran fine because it never saw real load patterns.

This isn't a hypothetical. This is **every small engineering team's production war story**. The industry calls this the "resilience gap" — the space between "it works in CI" and "it survives the real world." For small teams, that gap is enormous because:

- No dedicated chaos engineering practice
- Resilience patterns (circuit breakers, retries, timeouts, bulkheads) are well-understood but tedious to implement correctly per-service
- Nobody writes tests that simulate infrastructure degradation
- The one person who knows what retry logic should look like is also the one writing features

**PHOENIX closes this gap automatically, on every staging deployment, before it becomes a production incident.**

---

## 2. The Idea in One Sentence

> After every successful staging deployment, PHOENIX deliberately breaks the deployed services in a controlled sandbox, watches exactly how they fail, uses Claude to diagnose the missing resilience patterns, writes the fixes with tests, validates they work by re-running the chaos, and opens a Merge Request — all without human intervention.

---

## 3. Why This Wins — Differentiation Analysis

### What exists today and why it falls short

| Tool | What it does | Why it's insufficient |
|------|-------------|----------------------|
| **Chaos Monkey / Gremlin** | Injects failures | Breaks things, tells you nothing, fixes nothing. Requires a dedicated chaos engineering practice to interpret results. |
| **Dependabot** | Updates dependencies | Surface-level — fixes versions, not resilience architecture. |
| **SonarQube / GitLab SAST** | Static analysis | Finds code smells, not operational failure modes. Never runs the code. |
| **PagerDuty / Opsgenie** | Alerts on incidents | Reactive. Fires after production is down. |
| **Copilot / Claude Code** | Suggests code | Passive. Waits for you to ask. Has no idea your service just crashed under a simulated DB timeout. |
| **Runbooks** | Documents responses | Go stale immediately. Require human to act. |

### What PHOENIX does differently

PHOENIX is the **first agent that closes the full loop**: induce failure → observe failure mode → understand root cause → generate a contextually-aware fix → prove the fix works → ship it as a reviewable MR.

No existing tool does all five steps. The combination is the breakthrough.

### The "AI Paradox" this solves

The hackathon specifically mentions reducing manual toil in operations. The AI Paradox here is: AI can write code faster than ever, but the code it helps you write still lacks operational resilience because the AI has never seen the code *fail*. PHOENIX gives the AI failure data as context — it's not generating resilience patterns from documentation, it's generating them from observed crash signatures specific to your service.

---

## 4. Full System Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                    GITLAB CI/CD PIPELINE                        │
│                                                                 │
│   [Build] → [Unit Tests] → [Deploy to Staging] → [✅ SUCCESS]   │
│                                                         │        │
│                                            Triggers PHOENIX      │
└─────────────────────────────────────────────────────────────────┘
                                                  │
                                                  ▼
┌─────────────────────────────────────────────────────────────────┐
│                    PHOENIX AGENT (GitLab Duo)                   │
│                                                                 │
│  ┌─────────────┐   ┌──────────────┐   ┌─────────────────────┐  │
│  │  CONTEXT    │   │    TOOLS     │   │   CLAUDE (Anthropic) │  │
│  │  COLLECTOR  │   │  EXECUTOR    │   │   REASONING ENGINE   │  │
│  │             │   │              │   │                     │  │
│  │ • Git diff  │   │ • Chaos Injct│   │ • Log analysis      │  │
│  │ • Service   │   │ • Log reader │   │ • Root cause ID     │  │
│  │   topology  │   │ • Trace fetch│   │ • Pattern matching  │  │
│  │ • Dep graph │   │ • Code writer│   │ • Code generation   │  │
│  │ • Existing  │   │ • Test runner│   │ • MR description    │  │
│  │   patterns  │   │ • MR creator │   │ • Impact estimation │  │
│  └─────────────┘   └──────────────┘   └─────────────────────┘  │
└─────────────────────────────────────────────────────────────────┘
                                                  │
                                                  ▼
┌─────────────────────────────────────────────────────────────────┐
│                    STAGING SANDBOX (Isolated)                   │
│                                                                 │
│   [Service A] ←── chaos injected ──→ [Service B]               │
│       │                                    │                   │
│   Logs / Traces / Metrics collected in real-time               │
└─────────────────────────────────────────────────────────────────┘
                                                  │
                                                  ▼
┌─────────────────────────────────────────────────────────────────┐
│                      MERGE REQUEST                              │
│                                                                 │
│  Title: "PHOENIX: Add resilience patterns for payment-service"  │
│  Branch: phoenix/resilience-2024-01-15-a3f2                     │
│                                                                 │
│  ✓ Circuit breaker for PaymentGatewayClient                     │
│  ✓ Retry with exponential backoff on TransactionService         │
│  ✓ Timeout config on DB connection pool                         │
│  ✓ 3 new integration tests (chaos scenarios)                    │
│  ✓ Green impact: -38% estimated wasted compute from retries     │
└─────────────────────────────────────────────────────────────────┘
```

---

## 5. The Agent Flow — Step by Step

### Phase 0: Trigger

**GitLab Duo Trigger:** `pipeline:job:succeeded` event, specifically when the job name matches `deploy:staging` (configurable via `.gitlab-phoenix.yml`).

The agent wakes up with:
- The pipeline ID
- The commit SHA
- The list of changed services (from git diff on the MR)

---

### Phase 1: Context Assembly

Before touching anything, PHOENIX builds a context map. This is what makes the code generation *accurate* rather than generic.

**Tool calls in this phase:**

```
get_git_diff(commit_sha, base_sha)
  → Returns: changed files, new dependencies, modified service interfaces

get_service_topology()
  → Returns: which services call which (parsed from docker-compose / k8s manifests / service mesh config)

get_existing_resilience_patterns(codebase)
  → Returns: existing retry configs, circuit breaker instances, timeout settings
             (so the agent doesn't duplicate or conflict with existing patterns)

get_language_and_framework(changed_services)
  → Returns: Python/FastAPI, Node/Express, Java/Spring — drives which code templates to use
```

**Claude is given this context** as a structured prompt so that when it later generates code, it knows: the language, the existing patterns, the calling topology, and which services were actually changed.

---

### Phase 2: Chaos Injection

PHOENIX injects failures into the staging sandbox. The chaos suite is informed by the changed services — it doesn't chaos-test services that weren't touched.

**Chaos scenarios run (configurable, not all run every time):**

| Scenario | Simulates | Detection target |
|----------|-----------|-----------------|
| **Latency spike** | Downstream service slow (100ms → 5s) | Missing timeout / connection pool exhaustion |
| **Service kill** | Downstream service completely down | Missing circuit breaker / fallback |
| **Intermittent errors** | 30% of requests to dependency return 500 | Missing retry logic |
| **Database slow** | DB query latency spike | Missing query timeout / read replica fallback |
| **Memory pressure** | Container at 90% memory | Missing resource limits / backpressure |

**Tool:**
```
inject_chaos(service_name, scenario, duration_seconds, intensity)
  → Returns: chaos_session_id for log correlation
```

Implementation: uses [Toxiproxy](https://github.com/Shopify/toxiproxy) for network-level chaos (already Docker-friendly, no k8s required) for the sandbox environment. For k8s-based staging, uses `chaos-mesh` API calls.

---

### Phase 3: Observation & Data Collection

While chaos is active, PHOENIX watches everything.

**Tool calls:**
```
get_container_logs(service_name, since=chaos_start_time)
  → Returns: structured log lines with timestamps and severity

get_error_traces(chaos_session_id)
  → Returns: stack traces, error messages, request IDs

get_metrics_snapshot(services, window="chaos_duration")
  → Returns: error rates, p99 latency, request queue depth, connection pool usage

get_http_status_distribution(service_name, window)
  → Returns: count of 200s, 429s, 503s, 504s — the fingerprint of the failure
```

**What's collected is a Failure Signature** — a structured object that Claude will use:
```json
{
  "service": "payment-service",
  "chaos_scenario": "downstream_latency_5000ms",
  "failure_mode": "connection_pool_exhaustion",
  "error_pattern": "TimeoutException after 30000ms",
  "stack_trace_summary": "PaymentGatewayClient.charge() → HttpClient.execute() → SocketTimeoutException",
  "affected_endpoints": ["/api/v1/checkout", "/api/v1/subscription/renew"],
  "error_rate_peak": "94%",
  "recovery_time_seconds": null,
  "existing_timeout_config": null,
  "existing_retry_config": null
}
```

---

### Phase 4: Claude Reasoning — Root Cause + Pattern Selection

This is the intelligence core. Claude receives:

1. **The failure signatures** from Phase 3
2. **The context map** from Phase 1
3. **A curated library of resilience patterns** (part of the agent's system prompt / knowledge base) — not generic docs, but code templates parameterized by framework

**Claude's task in this phase (structured output):**
```
For each failure signature:
  1. Identify the root cause (missing timeout / missing circuit breaker / missing retry)
  2. Select the correct resilience pattern for this language + framework
  3. Identify the exact files and functions that need to change
  4. Determine the correct parameter values
     (timeout = what latency is acceptable? based on SLA context in .gitlab-phoenix.yml)
  5. Identify whether an existing pattern in the codebase should be extended or a new one added
  6. Flag if the fix requires a config change vs a code change
```

**Claude returns a structured remediation plan** — not code yet, just a plan that the Code Writer tool will execute. This separation is intentional: it keeps the reasoning step clean and auditable (the plan is written to the MR description so humans can read exactly what PHOENIX decided and why).

---

### Phase 5: Code Generation + Test Writing

The Code Writer tool takes Claude's remediation plan and writes the actual code changes.

**Tool:**
```
write_resilience_fix(
  file_path,
  fix_type,           // "circuit_breaker" | "retry" | "timeout" | "bulkhead"
  target_function,
  parameters,         // timeout_ms, max_retries, backoff_factor, failure_threshold
  framework           // "spring" | "fastapi" | "express" | "django" | ...
)
→ Returns: git diff of the change

write_chaos_test(
  service_name,
  scenario,           // what chaos scenario this test codifies
  expected_behavior   // what correct behavior looks like under this chaos
)
→ Returns: test file content
```

**Example generated fix (Python/FastAPI + httpx):**
```python
# BEFORE (what PHOENIX found)
async def charge_customer(payment_data: PaymentRequest):
    response = await http_client.post(
        f"{PAYMENT_GATEWAY_URL}/charge",
        json=payment_data.dict()
    )
    return response.json()

# AFTER (what PHOENIX generates)
from tenacity import retry, stop_after_attempt, wait_exponential
from circuitbreaker import circuit

@circuit(failure_threshold=5, recovery_timeout=30)
@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=1, max=10)
)
async def charge_customer(payment_data: PaymentRequest):
    try:
        response = await http_client.post(
            f"{PAYMENT_GATEWAY_URL}/charge",
            json=payment_data.dict(),
            timeout=httpx.Timeout(connect=2.0, read=8.0, write=5.0)  # Added
        )
        response.raise_for_status()
        return response.json()
    except httpx.TimeoutException:
        logger.warning("Payment gateway timeout", extra={"service": "payment-gateway"})
        raise  # Let circuit breaker count this
    except CircuitBreakerOpen:
        # Graceful degradation: return pending status, process async
        return {"status": "pending", "message": "Payment queued for processing"}
```

**And the corresponding chaos test:**
```python
# tests/chaos/test_payment_resilience.py (Generated by PHOENIX)
async def test_payment_service_survives_gateway_latency():
    """PHOENIX-generated: Verifies circuit breaker activates under 5s gateway latency."""
    async with toxiproxy_latency("payment-gateway", latency_ms=5000):
        # First 5 calls should retry and eventually fail
        for _ in range(5):
            result = await charge_customer(mock_payment_data())
            assert result["status"] in ["success", "pending"]
        
        # After threshold, circuit should be OPEN — fast fail, no cascade
        result = await charge_customer(mock_payment_data())
        assert result["status"] == "pending"  # Graceful degradation
        assert response_time_ms < 100  # Not waiting 5 seconds — fast fail
```

---

### Phase 6: Validation Loop

PHOENIX doesn't just write the fix — it proves it works.

1. The fix is applied to the sandbox environment
2. The same chaos scenario is re-injected
3. Metrics are collected again
4. Claude compares before/after failure signatures

**Pass criteria:**
- Error rate under chaos drops below configurable threshold (default: 20%)
- Service recovers within configurable window after chaos ends (default: 30s)
- No new error patterns introduced by the fix

If a fix fails validation, PHOENIX marks it as `⚠️ needs human review` in the MR and explains exactly what it expected vs what happened. It still opens the MR — with the fix attempt, the test, and the failure data — so a human can take over from an informed starting point.

---

### Phase 7: MR Creation

**Tool:**
```
create_merge_request(
  source_branch,
  target_branch,
  title,
  description,       // Rich markdown with findings, fixes, metrics
  labels,            // ["phoenix-generated", "resilience", "validated"]
  assignee           // From .gitlab-phoenix.yml config — who should review
)
```

The MR description is written by Claude. It tells the full story: what PHOENIX found, what chaos scenario exposed it, why this specific fix was chosen, what the before/after metrics look like, and what the green impact is.

---

## 6. GitLab Duo Platform Integration: Tools, Triggers, Context

This section addresses the judging criteria directly: *"Does the project leverage the GitLab Duo Agent Platform (Tools, Triggers, Context)?"*

### Trigger

```yaml
# .gitlab-phoenix.yml (user-configurable)
phoenix:
  trigger:
    type: pipeline_job_success
    job_name: "deploy:staging"
    branches:
      - main
      - "release/*"
  
  chaos_scenarios:
    - latency_spike
    - service_kill
    - intermittent_errors
  
  thresholds:
    acceptable_error_rate_under_chaos: 20
    recovery_time_seconds: 30
    timeout_budget_ms: 8000
  
  output:
    assignee: "@lead-engineer"
    labels: ["phoenix", "resilience"]
    auto_merge: false  # Always requires human approval
```

### Custom Tools (registered in GitLab Duo Agent Platform)

| Tool Name | Description | Implementation |
|-----------|-------------|----------------|
| `chaos_inject` | Injects a network/service failure scenario | Toxiproxy REST API calls |
| `chaos_observe` | Collects logs, metrics, traces during chaos window | GitLab-integrated log aggregation + optional Prometheus |
| `resilience_scan` | Reads codebase for existing resilience patterns | AST parsing + regex across source files |
| `service_topology` | Extracts service dependency graph | Parses docker-compose, k8s manifests, service mesh config |
| `fix_writer` | Writes resilience code changes to branch | Git operations + framework-specific code templates |
| `test_writer` | Writes chaos regression tests | Toxiproxy test harness templates per framework |
| `mr_creator` | Creates GitLab MR with full context | GitLab API |
| `green_metrics` | Calculates estimated compute savings from fix | Based on error rates × avg request cost |

### Context

PHOENIX uses the following as context passed to Claude:
- Full git diff of the deployment (what changed)
- Service topology (what calls what)
- Existing resilience patterns in codebase (no duplication)
- Language + framework detection (correct code generation)
- SLA budget from config (informs timeout values)
- Historical incident data from GitLab Issues (if labeled `incident`) — feeds patterns of past failures

---

## 7. Anthropic Claude Integration

Claude is used in **three distinct reasoning steps**, not one monolithic call. This is important for both quality and the Anthropic category prize story.

### Step A: Failure Interpretation (Analysis)

**Input:** Structured failure signatures from chaos observation
**Output:** Named root cause + severity + affected blast radius

Claude is better at this than rule-based pattern matching because:
- Stack traces are messy and language-specific
- The same failure can have different root causes depending on context
- Claude can correlate across multiple failure signatures (e.g., "both these failures trace back to a missing connection pool limit")

### Step B: Remediation Planning (Reasoning)

**Input:** Root cause analysis + codebase context
**Output:** Structured remediation plan with file paths, function names, and parameter recommendations

This is the step where Claude's code understanding is critical — it needs to fit the fix into the *existing* codebase idioms, not just produce a generic template.

**System prompt excerpt:**
```
You are a senior SRE reviewing failure data from a chaos engineering run.
Given the failure signatures and codebase context provided, produce a remediation plan.

For each failure:
- Name the exact missing resilience pattern
- Identify the exact insertion point in the code (file + function)
- Recommend specific parameter values based on the observed failure timing
- Flag any risks or edge cases in applying the fix

Return structured JSON. Do not write code yet — that is handled by the fix_writer tool.
The plan will be shown to human reviewers in the MR description, so explain your reasoning.
```

### Step C: MR Narrative (Communication)

**Input:** Full run summary (what was tested, what failed, what was fixed, validation results)
**Output:** The MR description — readable by a human engineer

This is where Claude turns raw data into a story. The MR description is what the engineer reads when they open their notifications. It needs to build trust, not just dump logs.

---

## 8. Green Agent Angle — The Sustainability Case

This is the angle that wins the Green Agent category prize and differentiates PHOENIX from pure resilience tools.

### The Insight

Failed requests waste compute. Every retry that eventually times out, every thread sitting blocked waiting for a dead service, every circuit that isn't open so requests keep hitting a wall — these all consume CPU, memory, and network bandwidth producing zero value.

Resilience engineering is, fundamentally, *efficiency engineering*.

### What PHOENIX Tracks

After each chaos run, PHOENIX calculates a **Green Impact Estimate**:

```
wasted_compute_before = 
    (error_rate × request_volume_per_day × avg_request_cpu_ms × retry_multiplier)

wasted_compute_after (projected) =
    (error_rate_with_circuit_breaker × request_volume_per_day × avg_request_cpu_ms)
    // Circuit breaker = near-zero compute on fail-fast path
    
green_savings = wasted_compute_before - wasted_compute_after
green_savings_kwh = green_savings × CPU_energy_factor
carbon_savings_gCO2 = green_savings_kwh × grid_carbon_intensity
```

The MR includes:

```
🌱 Green Impact Estimate
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Wasted compute (current):     ~4,200 CPU-seconds/day under degraded conditions
Wasted compute (after fix):   ~180 CPU-seconds/day (circuit breaker fast-fail)
Reduction:                    96%

Estimated energy savings:     ~0.8 kWh/day
CO₂ equivalent:               ~350g CO₂/day avoided (at avg grid intensity)

Over 1 year, this fix alone prevents the equivalent of:
  → ~128 kg CO₂ (driving ~800 km)
```

These numbers are estimates with clearly stated assumptions — no greenwashing, just honest math. But they make the impact visible and concrete, which is what the Green Agent prize is looking for.

### The Broader Sustainability Story

PHOENIX also flags when generated fixes introduce inefficiency:
- If a retry policy is set too aggressively (retry 10 times in 1 second = thundering herd)
- If a timeout is set too long (threads blocked longer than necessary)
- If a bulkhead is sized too large (unnecessary memory reservation)

This positions PHOENIX not just as a resilience agent but as a *sustainable engineering* agent — one that cares about the operational cost of the code it writes.

---

## 9. Technical Implementation Plan

### Repository Structure

```
phoenix-agent/
├── .gitlab-ci.yml                   # Agent's own CI, dogfooding PHOENIX
├── .gitlab-phoenix.yml.example      # User config template
│
├── agent/
│   ├── main.py                      # Entry point — wired to GitLab Duo trigger
│   ├── phases/
│   │   ├── context_assembler.py     # Phase 1
│   │   ├── chaos_runner.py          # Phase 2
│   │   ├── observer.py              # Phase 3
│   │   ├── claude_reasoner.py       # Phase 4 — Anthropic API calls
│   │   ├── code_writer.py           # Phase 5
│   │   ├── validator.py             # Phase 6
│   │   └── mr_creator.py            # Phase 7
│   │
│   ├── tools/                       # GitLab Duo Tool definitions
│   │   ├── chaos_inject.py
│   │   ├── chaos_observe.py
│   │   ├── resilience_scan.py
│   │   ├── service_topology.py
│   │   ├── fix_writer.py
│   │   ├── test_writer.py
│   │   ├── mr_creator.py
│   │   └── green_metrics.py
│   │
│   ├── templates/                   # Resilience code templates per framework
│   │   ├── python/
│   │   │   ├── circuit_breaker.py.j2
│   │   │   ├── retry.py.j2
│   │   │   └── timeout.py.j2
│   │   ├── node/
│   │   │   ├── circuit_breaker.js.j2
│   │   │   └── retry.js.j2
│   │   └── java/
│   │       └── resilience4j.java.j2
│   │
│   └── prompts/                     # Claude prompt templates
│       ├── failure_interpretation.txt
│       ├── remediation_planning.txt
│       └── mr_narrative.txt
│
├── chaos/
│   ├── toxiproxy_client.py          # Network-level chaos
│   ├── scenarios.py                 # Scenario definitions
│   └── docker-compose.chaos.yml     # Toxiproxy sidecar
│
└── tests/
    ├── unit/
    └── integration/
        └── test_full_flow.py        # End-to-end test on a sample service
```

### Technology Choices & Justification

| Component | Choice | Why |
|-----------|--------|-----|
| Chaos injection | Toxiproxy | Language-agnostic, Docker-native, REST-controllable, no k8s required |
| Code generation | Jinja2 templates + Claude | Templates ensure syntactic correctness; Claude fills in semantics |
| AST parsing | `ast` (Python), `@babel/parser` (JS), `javaparser` (Java) | Accurate insertion point detection, no regex fragility |
| Log collection | GitLab's built-in job logs + optional Prometheus/Loki | Works with zero external dependencies out of the box |
| Git operations | `gitpython` | Clean programmatic git ops for branch + commit |
| Green metrics | Custom calculation module | Transparent, auditable math — no black box |

### Framework Support (MVP vs. Stretch)

**MVP (demo-ready):**
- Python (FastAPI, Flask, aiohttp)
- Node.js (Express, Fastify)

**Stretch goals:**
- Java (Spring Boot with Resilience4j)
- Go (net/http with custom middleware)

### Configuration (`.gitlab-phoenix.yml`)

The user config is the installation story. It needs to be simple:

```yaml
# Minimum viable config — add this file, PHOENIX works
phoenix:
  trigger:
    job: "deploy:staging"
  output:
    assignee: "@your-team-lead"
```

```yaml
# Full config for power users
phoenix:
  trigger:
    job: "deploy:staging"
    branches: ["main", "release/*"]
  
  chaos:
    scenarios: [latency, kill, intermittent]
    latency_ms: 3000
    kill_duration_seconds: 30
    intermittent_error_rate: 0.3
    sandbox_namespace: "staging-chaos"
  
  thresholds:
    max_acceptable_error_rate: 0.20
    recovery_window_seconds: 30
    timeout_budget_ms: 5000
  
  frameworks:
    detect_auto: true
    # override: python-fastapi
  
  green_metrics:
    enabled: true
    grid_carbon_intensity_gco2_per_kwh: 475  # configurable by region
  
  output:
    assignee: "@platform-team"
    labels: ["phoenix", "resilience", "auto-generated"]
    auto_merge: false
    notify_slack: "#engineering-alerts"  # Optional
```

---

## 10. Output Design — What the MR Looks Like

The MR is the product. This is what the engineer sees. It needs to earn trust.

```markdown
## 🦅 PHOENIX Resilience Report — payment-service v2.4.1

**Triggered by:** Pipeline #4821 | Deployment: 2024-01-15 14:32 UTC
**Services analyzed:** `payment-service`, `notification-service`
**Chaos scenarios run:** 3 | **Failures detected:** 2 | **Fixes generated:** 2 | **Validated:** 2/2 ✅

---

### What PHOENIX Found

#### 🔴 Finding 1: Missing timeout on PaymentGatewayClient (Critical)
**Scenario:** Injected 5000ms latency on `payment-gateway` downstream
**Observed:** `payment-service` error rate spiked to 94% within 18 seconds
**Root cause:** `PaymentGatewayClient.charge()` has no timeout configured.
Under latency, connection pool exhausted after ~15 concurrent blocked requests,
causing all subsequent requests to fail immediately with `ConnectionPoolExhausted`.

**PHOENIX determined:** This needs a connection timeout (2s), read timeout (8s),
and a circuit breaker (opens after 5 failures, 30s recovery window) to allow
graceful degradation during gateway outages.

**Fix:** `src/clients/payment_gateway.py` — see diff below

---

#### 🟡 Finding 2: No retry on intermittent errors in NotificationService (Medium)
**Scenario:** 30% error injection on `notification-service` downstream
**Observed:** `checkout-service` propagated 503s to end-users on notification failures,
despite notifications being non-critical to the checkout flow
**Root cause:** No retry on the notification call, and no graceful degradation
(failure to notify should not fail checkout)

**Fix:** `src/services/checkout_service.py` — see diff below

---

### What Changed

| File | Change type | Lines |
|------|------------|-------|
| `src/clients/payment_gateway.py` | Add circuit breaker + timeout | +28 / -4 |
| `src/services/checkout_service.py` | Add retry + graceful degradation | +15 / -2 |
| `tests/chaos/test_payment_resilience.py` | New chaos regression tests | +67 / 0 |
| `requirements.txt` | Add tenacity, circuitbreaker | +2 / 0 |

---

### Validation Results

| Scenario | Before fix | After fix | Pass? |
|----------|-----------|-----------|-------|
| Gateway latency 5000ms | 94% errors, no recovery | 3% errors, 8s recovery | ✅ |
| Intermittent 30% errors | 28% user-visible errors | 0% user-visible errors | ✅ |

---

### 🌱 Green Impact Estimate

| Metric | Value |
|--------|-------|
| Wasted compute (current, degraded) | ~4,200 CPU-seconds/day |
| Wasted compute (after fix) | ~180 CPU-seconds/day |
| Reduction | **96%** |
| Estimated energy saved | ~0.8 kWh/day |
| CO₂ avoided (annual) | ~128 kg CO₂/year |

*Assumptions: 50k daily requests, avg 12ms CPU/request, grid intensity 475 gCO₂/kWh.
[How we calculate this →](link-to-docs)*

---

### ⚠️ What PHOENIX Did NOT Fix

- **DB connection pool sizing:** Observed pool exhaustion under memory pressure scenario,
  but this requires infrastructure-level config changes beyond code scope.
  Recommend: review `DATABASE_POOL_SIZE` env var (currently unset, defaulting to 5).

---

*Generated by PHOENIX Agent v0.1 | [View run logs](#) | [Configure PHOENIX](#) | [Report false positive](#)*
```

---

## 11. Judging Criteria Alignment

### Technological Implementation ⭐⭐⭐⭐⭐

- **GitLab Duo Agent Platform:** Custom Trigger (pipeline event), 8 custom Tools, rich Context assembly
- **Anthropic models:** Used in 3 distinct reasoning steps with structured outputs
- **Code quality:** Typed Python, Jinja2 templates for code generation, AST-based insertion (no regex hacks), full test coverage of the agent itself, validation loop to prevent bad MRs

### Design ⭐⭐⭐⭐⭐

- **Zero-friction install:** One config file, one job name — done
- **Human stays in control:** PHOENIX never auto-merges. It generates, explains, validates, then waits for human approval
- **Trust-building MR format:** Every decision is explained, every number has a source
- **Configurable thresholds:** Teams can tune what "acceptable" means for their SLA

### Potential Impact ⭐⭐⭐⭐⭐

- **Target community:** Every small engineering team that ships software without a dedicated SRE. That's most software teams on earth.
- **Bottleneck eliminated:** The resilience gap between CI and production — manual toil, tribal knowledge, forgotten edge cases
- **Quantifiable impact:** Each run produces validated, reviewed-quality resilience code. The alternative is a 2am incident.

### Quality of Idea ⭐⭐⭐⭐⭐

- **Existing solutions:** Chaos engineering tools exist (Gremlin, Chaos Monkey), AI coding tools exist, static analysis tools exist. None of them close the loop.
- **The combination is the invention:** Break → Observe → Understand → Fix → Prove. No tool does all five. PHOENIX is the first full-loop resilience automation.
- **The "AI Paradox" fit:** Directly addresses the hackathon's stated problem — reducing manual toil in operations.

### Category Prizes

| Category | Coverage |
|----------|----------|
| **Anthropic models** | Claude used for failure interpretation, remediation planning, and MR narrative — three distinct reasoning tasks, not one big prompt |
| **Green Agent** | Green Impact Estimate in every MR, sustainability-aware fix validation, compute waste calculation with transparent math |
| **GCP (stretch)** | Cloud Trace integration for distributed tracing, Cloud Monitoring for metrics ingestion — adds depth for GCP-native teams |

---

## 12. Risks, Mitigations & Scope Guardrails

### Risk: Chaos bleeds into real staging data

**Mitigation:** PHOENIX requires a `sandbox_namespace` config that is a *separate* deployment of the staging services specifically for chaos runs. It does not inject chaos into the primary staging environment.

### Risk: Generated code breaks something

**Mitigation:**
1. Code is never auto-merged — always requires human review
2. Validation loop must pass before MR is created
3. Fixes are isolated — one fix per failing scenario, separate commits
4. `⚠️ needs human review` flag on any fix that fails validation

### Risk: Claude generates incorrect parameter values (e.g., too-aggressive timeout)

**Mitigation:** Parameter recommendations are bounded by the `timeout_budget_ms` from config. Claude cannot recommend a timeout higher than the user's stated SLA budget. All parameter choices are explained in the MR.

### Risk: Too broad in scope for a hackathon

**Scope guardrails for MVP:**
- Support Python + Node.js only (covers ~60% of GitLab's user base)
- Three chaos scenarios (latency, kill, intermittent)
- Four resilience patterns (circuit breaker, retry, timeout, graceful degradation)
- One clear demo flow: a sample microservices repo that ships with PHOENIX for the judges to run

Everything else (Java, Go, memory chaos, bulkheads, GCP integration) is documented as roadmap.

### Demo Script for Judges

1. Clone the PHOENIX repo + a provided sample "vulnerable microservices" repo
2. Add `.gitlab-phoenix.yml` (3 lines)
3. Push a commit — triggers staging deployment
4. PHOENIX runs automatically (or judges trigger it manually via GitLab UI)
5. 3–4 minutes later: a real MR appears with real code, real test, real validation results, real green metrics
6. Judges can read the MR description, see the code diff, and understand exactly what PHOENIX found and why

**The demo is the product. PHOENIX tells its own story.**

---

*Document version 1.0 — Initial hackathon submission plan*
*Project codename: PHOENIX*
*Team focus: Small teams, solo founders, growing engineering orgs without dedicated SREs*

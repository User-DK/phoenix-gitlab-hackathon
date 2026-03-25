# 🦅 PHOENIX — The Self-Healing Infrastructure Agent

> After every successful staging deployment, PHOENIX deliberately breaks the deployed services in a controlled sandbox, watches exactly how they fail, uses Claude to diagnose the missing resilience patterns, writes the fixes with tests, validates they work by re-running the chaos, and opens a Merge Request — all without human intervention.

[![GitLab Duo Agent Platform](https://img.shields.io/badge/GitLab%20Duo-Agent%20Platform-orange)](https://about.gitlab.com/)
[![Anthropic Claude](https://img.shields.io/badge/Anthropic-Claude-purple)](https://www.anthropic.com/)
[![Green Agent](https://img.shields.io/badge/Green-Agent-brightgreen)](https://about.gitlab.com/)

---

## 🎯 The Problem

Small engineering teams (4-12 people) ship code that passes CI and works in staging — but dies in production under real-world conditions. The "resilience gap" between "it works in CI" and "it survives the real world" is enormous because:

- No dedicated chaos engineering practice
- Resilience patterns (circuit breakers, retries, timeouts) are tedious to implement per-service
- Nobody writes tests that simulate infrastructure degradation
- The one person who knows retry logic is also writing features

**PHOENIX closes this gap automatically, on every staging deployment, before it becomes a 2am production incident.**

---

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────┐
│                 GITLAB CI/CD PIPELINE                    │
│  [Build] → [Test] → [Deploy Staging] → [✅ SUCCESS]     │
│                                              │           │
│                                   Triggers PHOENIX       │
└──────────────────────────────────────────────────────────┘
                                              │
                                              ▼
┌──────────────────────────────────────────────────────────┐
│              PHOENIX AGENT (GitLab Duo)                   │
│                                                          │
│  Phase 1: Context Assembly (topology, patterns, config)  │
│  Phase 2: Chaos Injection (Toxiproxy sandbox)            │
│  Phase 3: Observation (logs, metrics, traces)            │
│  Phase 4: Claude Analysis (root cause + remediation)     │
│  Phase 5: Code Generation (fixes + tests)                │
│  Phase 6: Validation (re-run chaos, prove fix works)     │
│  Phase 7: MR Creation (rich report + green metrics)      │
└──────────────────────────────────────────────────────────┘
                                              │
                                              ▼
┌──────────────────────────────────────────────────────────┐
│                    MERGE REQUEST                          │
│  🦅 PHOENIX Resilience Report — payment-service v2.4.1   │
│  ✓ Circuit breaker for PaymentGatewayClient              │
│  ✓ Retry + graceful degradation on NotificationService   │
│  ✓ 2 chaos regression tests                              │
│  ✓ 🌱 96% reduction in wasted compute                    │
└──────────────────────────────────────────────────────────┘
```

---

## 🚀 Quick Start

### 1. Add PHOENIX config (3 lines minimum)

```yaml
# .gitlab-phoenix.yml
phoenix:
  trigger:
    job: "deploy:staging"
  output:
    assignee: "@your-team-lead"
```

### 2. Run PHOENIX (Demo Mode)

```bash
# No Docker required — uses simulated chaos results
pip install httpx pyyaml jinja2
python -m agent.main --project-root . --demo
```

### 3. Run PHOENIX (Live Mode with Docker)

```bash
# Start the sample vulnerable app + Toxiproxy sandbox
cd sample-app
docker compose up -d

# Run PHOENIX with live chaos injection
cd ..
python -m agent.main --project-root .
```

---

## 📁 Project Structure

```
phoenix-agent/
├── .gitlab-ci.yml                    # CI with PHOENIX stage
├── .gitlab-phoenix.yml               # User configuration
├── agents/
│   └── phoenix_agent.yml             # GitLab Duo Agent definition
├── flows/
│   └── phoenix_flow.yml              # GitLab Duo Flow (4-step orchestration)
├── agent/
│   ├── main.py                       # Entry point — orchestrates all phases
│   ├── phases/
│   │   ├── context_assembler.py      # Phase 1: Gather deployment context
│   │   ├── chaos_runner.py           # Phase 2: Run chaos scenarios
│   │   ├── claude_reasoner.py        # Phase 3-4: AI analysis
│   │   ├── code_writer.py            # Phase 5: Generate fixes
│   │   ├── validator.py              # Phase 6: Validate fixes
│   │   └── mr_creator.py             # Phase 7: Create MR
│   ├── tools/
│   │   ├── chaos_inject.py           # Toxiproxy chaos injection
│   │   ├── chaos_observe.py          # Metrics collection during chaos
│   │   ├── resilience_scan.py        # AST-based pattern scanner
│   │   ├── service_topology.py       # Docker Compose topology parser
│   │   ├── fix_writer.py             # Code generation with templates
│   │   ├── test_writer.py            # Chaos regression test generator
│   │   ├── mr_creator.py             # Rich MR description builder
│   │   └── green_metrics.py          # CO₂ savings calculator
│   ├── templates/python/             # Jinja2 resilience code templates
│   └── prompts/                      # Claude prompt templates
├── chaos/
│   ├── toxiproxy_client.py           # Toxiproxy REST API client
│   ├── scenarios.py                  # Chaos scenario definitions
│   └── docker-compose.chaos.yml      # Toxiproxy sidecar config
├── sample-app/                       # Vulnerable microservices (demo target)
│   ├── docker-compose.yml
│   ├── payment_service/main.py       # Payment service (NO resilience)
│   ├── payment_gateway/main.py       # Simulated payment processor
│   └── notification_service/main.py  # Notification service
└── output/                           # Generated MR descriptions, fixes, tests
```

---

## 🛡️ What PHOENIX Detects and Fixes

| Pattern | Detects | Generates |
|---------|---------|-----------|
| **Timeout** | HTTP clients with no timeout configured | `httpx.Timeout()` with connect/read/write |
| **Circuit Breaker** | Services that cascade-fail under latency | `@circuit` decorator with threshold + recovery |
| **Retry** | Single-attempt calls to flaky services | `@retry` with exponential backoff |
| **Graceful Degradation** | Non-critical failures that crash critical paths | Try/catch with fallback response |

---

## 🌱 Green Impact

Every PHOENIX MR includes a **Green Impact Estimate** — transparent math showing how much compute waste the fix prevents:

```
🌱 Green Impact Estimate
━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Wasted compute (current):     ~4,200 CPU-seconds/day
Wasted compute (after fix):   ~180 CPU-seconds/day
Reduction:                    96%
Estimated energy savings:     ~0.8 kWh/day
CO₂ equivalent:               ~128 kg CO₂/year avoided
```

---

## 🏆 GitLab Duo Integration

| Component | Integration |
|-----------|-------------|
| **Agent** | Custom agent with system prompt, 14 tools |
| **Flow** | 4-step orchestration (context → chaos → analysis → fix) |
| **Trigger** | `pipeline:job:succeeded` on `deploy:staging` |
| **Tools** | `read_file`, `create_merge_request`, `create_commit`, etc. |
| **Context** | Git diff, service topology, existing patterns |

---

## 📜 License

MIT License — See [LICENSE](LICENSE)

---

*Built for the GitLab Duo Agent Platform Hackathon*
*PHOENIX — Break it before production does. Fix it before humans have to.*


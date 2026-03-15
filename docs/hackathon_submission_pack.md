# BrandPilot Hackathon Submission Pack (Final)

Last updated: 2026-03-15

## 1) One-line pitch
BrandPilot is an AI marketing co-pilot that continuously scans competitor pages, reviews, mentions, and opportunities, then converts signals into prioritized actions teams can execute this week.

## 2) Live deployment links
- Frontend (public): `http://brandpilot-web-878182908092-us-east-1.s3-website-us-east-1.amazonaws.com`
- API base: `https://givev7ga9i.execute-api.us-east-1.amazonaws.com`
- Health check: `https://givev7ga9i.execute-api.us-east-1.amazonaws.com/health`
- System status: `https://givev7ga9i.execute-api.us-east-1.amazonaws.com/api/system/status`

## 3) What is real right now (no demo theatre)
- Agent mode: `live`
- Runtime path: Nova Act in AWS Lambda container workflow
- Storage: S3-backed runs (`runs/<run_id>.json`)
- Notifications: SNS enabled with cooldown guardrail
- Digest engine in production: deterministic/rule-based (Bedrock currently disabled in prod config)
- OAuth: framework implemented, providers currently not configured in prod

Current `/api/system/status` confirms:
- `agent_mode=live`
- `storage_backend=s3`
- `bedrock_enabled=false`
- `sns_enabled=true`
- `nova_act_configured=true`

## 4) Architecture (judge-friendly)
```mermaid
flowchart LR
    U[User in Web App] --> FE[React Frontend on S3 Website]
    FE --> API[API Gateway]
    API --> LAPI[Lambda API Container\nFastAPI + Mangum]
    LAPI --> ORCH[BrandPilot Orchestrator]

    ORCH --> A1[Competitor Scout]
    ORCH --> A2[Review Guardian]
    ORCH --> A3[Mention Tracker]
    ORCH --> A4[Opportunity Hunter]

    A1 --> EXT1[Public Web Signals]
    A2 --> EXT2[Public Reviews]
    A3 --> EXT3[Public Mentions]
    A4 --> EXT4[Opportunity Sources]

    ORCH --> DIGEST[Digest Compiler]
    DIGEST --> S3[(S3 Results Bucket)]
    DIGEST --> SNS[SNS Digest Topic]
    SNS --> EMAIL[Email Subscriber]

    SCH[Scheduler Lambda] --> ORCH
    S3 --> FE
```

## 5) Verified production run evidence
- Fresh live run:
  - `run_id`: `74857686-6aa1-4b76-a961-18ca1ff93c0d`
  - `duration_ms`: `66920`
  - `signals_total`: `1`
  - `digest_source`: `rule_based`
  - `sns_sent`: `true`
- Immediate follow-up run (anti-spam check):
  - `run_id`: `4f2dce08-81e4-4c8e-bcd7-a743b54cafb5`
  - `sns_sent`: `false`
  - `sns_reason`: `cooldown_active`

This confirms cooldown guardrails are active and duplicate burst sends are blocked.

## 6) 7-minute live demo flow (exact)
1. Open frontend link and show landing + dashboard consistency.
2. Open dev tools network tab and call:
   - `GET /api/system/status` (show `live`, `s3`, `nova_act_configured`).
3. Trigger scan:
   - Click `Run AI Scan` (or call `POST /api/run`).
4. Wait ~60-90 seconds; refresh dashboard run history.
5. Open latest digest and map each action to captured signals.
6. Show timeline/action planner:
   - Mark tasks complete, show board completion updates.
7. Show notifications reliability:
   - Explain cooldown behavior and operational safeguards.

## 7) Judge script (what to say)
Use [judge_demo_script.md](./judge_demo_script.md) directly during presentation.

## 8) Scoring alignment (what this project demonstrates)
- Innovation:
  - Multi-agent marketing intelligence to execution loop in one product.
- Technical depth:
  - Live agent runtime, serverless containers, S3 persistence, SNS, resilient digest pipeline.
- Real-world usefulness:
  - Immediate weekly action plan for non-technical business owners.
- Design and usability:
  - Unified landing/dashboard aesthetic, simplified action workflows, status clarity.
- Reliability:
  - Fallback-safe digest generation, notification cooldown, S3-backed run history.

## 9) Real vs fallback truth table
| Capability | Status in prod | Notes |
|---|---|---|
| Multi-agent run orchestration | Live | `agent_mode=live` |
| Run history persistence | Live | S3 object storage |
| Weekly digest generation | Live | Rule-based in prod currently |
| SNS email digest | Live | Cooldown enabled |
| Bedrock digest path | Implemented | Disabled in current prod config |
| OAuth social connectors | Implemented | Not configured with provider credentials |

## 10) What we fixed recently (important)
- Removed synthetic/ungrounded digest text patterns and ARC naming leakage.
- Added digest normalization and sanitization guardrails.
- Fixed S3 run listing so newest runs always appear reliably.
- Added SNS cooldown to prevent duplicate email bursts.
- Added in-app latest report snapshot panel for better visibility.

## 11) Operational commands for judges (optional)
```bash
# health
curl https://givev7ga9i.execute-api.us-east-1.amazonaws.com/health

# system status
curl https://givev7ga9i.execute-api.us-east-1.amazonaws.com/api/system/status

# trigger run
curl -X POST https://givev7ga9i.execute-api.us-east-1.amazonaws.com/api/run

# latest digest
curl https://givev7ga9i.execute-api.us-east-1.amazonaws.com/api/digest/latest

# recent runs
curl "https://givev7ga9i.execute-api.us-east-1.amazonaws.com/api/runs?limit=5"
```

## 12) Final submission checklist
- [x] Live public frontend URL
- [x] Live API URL
- [x] End-to-end run path verified
- [x] Digest quality guardrails in production
- [x] Notification anti-spam cooldown verified
- [x] Judge script prepared
- [x] Architecture and technical explanation ready

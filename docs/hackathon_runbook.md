# BrandPilot Hackathon Runbook

## 1) Pre-demo setup

1. Ensure stack is deployed in `us-east-1`.
2. Keep `AgentMode=mock` when Nova Act key access is geo-restricted.
3. Confirm at least one SNS subscription from email inbox.

## 2) Demo flow (5-7 minutes)

1. Open app and show the command-center sections:
   - Workspace Configuration
   - Run Timeline
   - Intelligence Digest
   - Signal Streams
   - Execution Telemetry
2. Trigger `Run Agent Fleet`.
3. Highlight:
   - parallel signal cards,
   - digest panel,
   - execution telemetry (mode, sources, runtime),
   - SNS delivery status.
4. Show `/api/system/status` for backend runtime transparency.

## 2.1) Judge transparency statement (say this clearly)

"This production deployment is running in `AgentMode=mock` because Nova Act live access is geo-restricted for this account/location. We kept the architecture production-grade and verifiable: Bedrock digest generation is live, results persist to S3, scheduler is active, and SNS digest delivery is confirmed."

## 3) Judge checklist proof points

- Multi-agent orchestration: `POST /api/run`
- Runtime reliability proof: `GET /api/runs`
- Dashboard intelligence output: `GET /api/dashboard/{persona}`
- Cloud persistence: S3 bucket from CloudFormation outputs
- Notifications: SNS topic + subscription
- LLM intelligence: Bedrock digest (`digest_source=bedrock`)
- Runtime honesty: `agent_runtime.mode` visible in UI and API response

## 4) Final verification command

```powershell
./infra/verify.ps1 -StackName brandpilot-prod -Region us-east-1 -ApiUrl https://givev7ga9i.execute-api.us-east-1.amazonaws.com
```

Generated report: `docs/hackathon_readiness_report.md`

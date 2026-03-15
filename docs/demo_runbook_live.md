# BrandPilot Live Demo Runbook

## A) 15 minutes before demo
1. Open frontend URL and confirm page loads.
2. Verify API health:
   - `GET /health`
   - `GET /api/system/status`
3. Confirm latest run appears in:
   - `GET /api/runs?limit=3`
4. Confirm latest digest resolves:
   - `GET /api/digest/latest`

## B) During demo
1. Show dashboard and quick orientation.
2. Trigger `Run AI Scan`.
3. While run executes, explain architecture and execution pipeline.
4. Refresh runs after ~60-90 seconds.
5. Open latest digest and action planner.

## C) Hard proof points to highlight
- Live mode, S3 storage, and runtime status from `/api/system/status`.
- New run ID appears after scan.
- Digest has actionable priorities from detected signals.
- Timeline/action board supports execution tracking.

## D) If run does not finish in time
1. Use latest completed run from `/api/runs?limit=1`.
2. Open `GET /api/digest/latest`.
3. Explain async queueing and that processing is intentionally decoupled for reliability.

## E) If SNS email is not visible immediately
- Explain SNS + email provider latency.
- Show run metadata:
  - `sns_sent=true` or `sns_reason=cooldown_active`.

## F) If asked about OAuth
Use this line:
"OAuth connector flows are implemented and ready. In production, each provider is activated by entering approved client credentials."

## G) If asked what is currently disabled
Use this line:
"Bedrock digest path is implemented, but production is currently running deterministic digest mode for predictable judging stability."

# Hackathon Readiness Report

- Generated at (UTC): 2026-03-14T14:12:46Z
- Stack: brandpilot-prod
- Region: us-east-1
- Stack status: UPDATE_COMPLETE
- API URL: https://givev7ga9i.execute-api.us-east-1.amazonaws.com

## Runtime

- Health status: ok
- API version: 1.1.0
- Environment: prod
- Agent mode: live
- Task sources: competitor_scout=live, review_guardian=live, mention_tracker=live, opportunity_hunter=live
- Digest source: bedrock
- Run duration (ms): 73700
- SNS publish in run: True

## Infrastructure

- Results bucket: brandpilot-prod-brandpilotresultsbucket-zwrgw0yvmmyo
- Digest topic ARN: arn:aws:sns:us-east-1:878182908092:brandpilot-digest-prod
- SNS subscriptions (confirmed): 2
- SNS subscriptions (pending): 1
- Bedrock enabled: True
- Bedrock model: us.amazon.nova-2-lite-v1:0
- Local scheduler hook enabled: False
- OAuth providers configured: 0/4
- OAuth providers connected: 0
- EventBridge rule: brandpilot-weekly-run-prod
- EventBridge state: ENABLED
- EventBridge schedule: cron(0 8 ? * MON *)
- Recent runs available: 5

## Notes

- If pending subscriptions are non-zero, confirm the SNS email link from inbox.
- If OAuth configured count is 0, set provider client IDs/secrets in stack parameters and redeploy.
- Live mode is supported with Nova Act SDK; if a task is live_fallback, inspect the task error field in dashboard metadata.


# Final Submission Checklist

Use this checklist before submitting to Devpost.

## Hard deadline

- Submission deadline: **March 16, 2026 at 5:00 PM PDT**.

## Judge-facing technical proof

- `docs/hackathon_readiness_report.md` generated and current.
- Live API health responds `ok`.
- `POST /api/run` works and returns `digest_source=bedrock`.
- `GET /api/runs?limit=5` shows recent execution history.
- EventBridge weekly schedule is enabled.
- Frontend production build succeeds.
- Backend tests pass.

## Required submission assets

- Public repo URL or private repo shared with:
  - `testing@devpost.com`
  - `Amazon-Nova-hackathon@amazon.com`
- YouTube demo video URL added in submission.
- Project description finalized (`docs/devpost_submission.md`).
- Demo narration finalized (`docs/demo_script.md`).

## Operational checks

- Confirm SNS email subscription from inbox (must not stay `PendingConfirmation`).
- Keep `AgentMode=mock` for stable demo if Nova Act key is geo-restricted.
- If Nova Act is available in your region/account, switch to `AgentMode=hybrid` or `live` and re-run verification.

## Security checks

- Rotate any IAM access key shared in chat or screenshots.
- Store new credentials only in local AWS config/secure secret storage.
- Do not commit secrets to repo.

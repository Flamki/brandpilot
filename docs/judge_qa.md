# Judge Q&A (Truthful Answers)

Use these short answers during demo judging.

## Q: Is this fully live Nova Act browsing right now?

A: "This production deployment is running in `AgentMode=mock` because Nova Act live website access is geo-restricted for this account/location."

## Q: Then what is live versus simulated?

A: "Live in AWS: API, scheduling, S3 persistence, Bedrock Nova 2 Lite digest generation, run history, and SNS digest delivery. Simulated in this deployment: browser-agent extraction payloads."

## Q: Why keep mock mode?

A: "For reliability and repeatable judging under regional constraints. The same architecture supports `hybrid` and `live` modes when Nova Act access is available."

## Q: How do you prove reliability?

A: "Run timeline, task telemetry, and consistent end-to-end execution in production. We can trigger a fresh run during judging and show digest + email delivery."

## Q: Is this still production-grade?

A: "Yes. Infrastructure, APIs, persistence, notifications, and runtime controls are production-oriented. Mode switching is explicit and transparent."

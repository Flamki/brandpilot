# BrandPilot Judge Demo Script (7 Minutes)

## 0:00 - 0:40 | Hook
"Small business teams lose revenue because they cannot monitor competitors, reviews, and market movement in real time. BrandPilot turns market noise into a weekly execution plan in minutes."

## 0:40 - 1:30 | What this is
"BrandPilot is an AI marketing co-pilot. It runs a four-agent intelligence fleet, compiles a digest, prioritizes actions, and pushes teams into timeline execution."

## 1:30 - 2:10 | Show it is real (not mocked)
Open:
- `GET /api/system/status`

Say:
- "Agent mode is `live`."
- "Storage is `s3`."
- "Nova runtime is configured."
- "SNS is enabled for digest delivery."

## 2:10 - 3:20 | Live scan
Trigger:
- Click `Run AI Scan` (or `POST /api/run`).

Say:
- "The scan is queued and processed by the backend agent fleet."
- "We aggregate competitor, review, mention, and opportunity signals in parallel."

## 3:20 - 4:20 | Show output quality
Open latest digest and recent runs.

Say:
- "This headline and action list are generated from captured signals, not static templates."
- "Each run has run ID, duration, signal count, and execution metadata."

## 4:20 - 5:20 | Execution workflow
Go to Action Planner / Timeline.

Say:
- "This is where insights become execution."
- "Team members can mark tasks done, prioritize, and run weekly digest updates."

## 5:20 - 6:00 | Reliability and guardrails
Say:
- "We added notification cooldown to avoid duplicate SNS bursts."
- "Digest generation has grounding and sanitization guardrails."
- "Run history is persisted in S3, and newest runs are correctly ordered."

## 6:00 - 7:00 | Close
"BrandPilot is production-oriented: live runtime, cloud persistence, operational notifications, and a UX that non-technical teams can use immediately. We are not demoing a mock; we are demoing a working system."

---

## Fast fallback lines (if internet is slow)
- "Run execution is asynchronous by design; we can inspect the latest completed run metadata while the next run finishes."
- "Here is the previous run ID with full execution telemetry and digest output."

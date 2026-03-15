# Devpost Submission Draft

## Category
UI Automation

## Title
BrandPilot - AI Marketing Co-Pilot Powered by Amazon Nova Act

## Description
BrandPilot is an AI marketing co-pilot that gives small businesses, influencers, studios, and growing companies the power of a full marketing agency at zero cost.

A fleet of parallel agents monitors competitors, tracks customer reviews, discovers brand mentions, hunts for grant and sponsorship opportunities, and compiles everything into a weekly intelligence digest. The product uses one clear command-center interface so judges can follow the full flow fast: configure -> run -> review digest -> act on signals.

Technical architecture: FastAPI + React frontend, parallel orchestration with ThreadPoolExecutor, Nova Act integration path (mock/hybrid/live runtime modes), S3 persistence, Bedrock Nova Lite digest generation, SNS notifications, EventBridge scheduling, and serverless deployment with AWS SAM.

Current deployment note (important for judges): the submitted production demo runs in `AgentMode=mock` because Nova Act live website access is geo-restricted for this account/location. Bedrock Nova 2 Lite digest generation, S3 persistence, scheduler, API, and SNS delivery are live in AWS and verified end to end.

## Hashtags
#AmazonNova #BrandPilot #NovaAct #UIAutomation

## Repository
<add your public repository URL>

## Demo Video
<add your YouTube demo URL>

## Blog Post
<add your builder.aws.com post URL>

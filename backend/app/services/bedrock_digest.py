from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass

from botocore.exceptions import BotoCoreError, ClientError

from app.config import Settings
from app.models import AgentOutput, Digest, OnboardingConfig
from app.services.aws_clients import create_boto3_session

logger = logging.getLogger(__name__)


@dataclass
class BedrockDigestService:
    settings: Settings

    def __post_init__(self) -> None:
        self.client = None
        if self.settings.bedrock_enabled:
            session = create_boto3_session(self.settings)
            self.client = session.client("bedrock-runtime")

    def generate(self, config: OnboardingConfig, output: AgentOutput, fallback: Digest) -> tuple[Digest, bool]:
        if not self.settings.bedrock_enabled:
            return fallback, False
        if self.client is None:
            return fallback, False

        prompt = self._build_prompt(config, output)

        try:
            response = self.client.converse(
                modelId=self.settings.bedrock_model_id,
                messages=[{"role": "user", "content": [{"text": prompt}]}],
                inferenceConfig={
                    "temperature": self.settings.bedrock_temperature,
                    "maxTokens": self.settings.bedrock_max_tokens,
                },
            )
            text = self._extract_text(response)
            if not text:
                return fallback, False
            parsed = self._parse_digest_json(text)
            if parsed is None:
                return fallback, False
            normalized = self._normalize_parsed_digest(parsed, config, output, fallback)
            if normalized is None:
                return fallback, False
            return (
                normalized,
                True,
            )
        except (ClientError, BotoCoreError, ValueError, KeyError, TypeError):
            logger.exception("Bedrock digest generation failed; falling back to deterministic digest")
            return fallback, False

    def _build_prompt(self, config: OnboardingConfig, output: AgentOutput) -> str:
        payload = {
            "business_name": config.business_name,
            "brand_name": config.brand_name,
            "industry": config.industry,
            "location": config.location,
            "target_persona": config.target_persona.value,
            "signals": output.model_dump(mode="json"),
        }

        return (
            "You are BrandPilot's intelligence compiler. "
            "Return only compact JSON with keys: headline (string), priorities (array of max 5 strings), "
            "opportunities (array of max 5 strings), risk_alerts (array of max 5 strings). "
            "Use ONLY facts present in the input JSON. "
            "Do NOT invent grants, amounts, deadlines, collaborations, or entities not in input. "
            "Never use the term ARC. Use business_name directly. "
            "Each line must be specific and execution-ready for the next 7 days. "
            "Input:\n"
            f"{json.dumps(payload, ensure_ascii=True)}"
        )

    @staticmethod
    def _extract_text(response: dict) -> str:
        output = response.get("output", {})
        message = output.get("message", {})
        content = message.get("content", [])
        text_chunks = [item.get("text", "") for item in content if isinstance(item, dict)]
        return "\n".join(chunk for chunk in text_chunks if chunk).strip()

    @staticmethod
    def _parse_digest_json(text: str) -> dict | None:
        candidate = text.strip()
        if candidate.startswith("```"):
            candidate = candidate.strip("`")
            if candidate.lower().startswith("json"):
                candidate = candidate[4:].strip()

        start = candidate.find("{")
        end = candidate.rfind("}")
        if start == -1 or end == -1 or end <= start:
            return None

        parsed = json.loads(candidate[start : end + 1])
        if not isinstance(parsed, dict):
            return None
        return parsed

    @staticmethod
    def _clean_text(value: str, business_name: str) -> str:
        cleaned = (
            value.replace("ARC by ", "")
            .replace("ARC", business_name)
            .replace("  ", " ")
            .strip(" -")
            .strip()
        )
        return re.sub(r"\s{2,}", " ", cleaned)

    @staticmethod
    def _sanitize_list(raw: object, business_name: str, limit: int = 5) -> list[str]:
        if not isinstance(raw, list):
            return []
        out: list[str] = []
        seen: set[str] = set()
        for item in raw:
            if not isinstance(item, str):
                continue
            cleaned = BedrockDigestService._clean_text(item, business_name)
            key = cleaned.lower()
            if not key or key in seen:
                continue
            seen.add(key)
            out.append(cleaned)
            if len(out) >= limit:
                break
        return out

    def _normalize_parsed_digest(
        self,
        parsed: dict,
        config: OnboardingConfig,
        output: AgentOutput,
        fallback: Digest,
    ) -> Digest | None:
        business_name = config.business_name
        headline = parsed.get("headline")
        cleaned_headline = (
            self._clean_text(headline, business_name) if isinstance(headline, str) and headline.strip() else fallback.headline
        )

        priorities = self._sanitize_list(parsed.get("priorities"), business_name) or fallback.priorities
        opportunities = self._sanitize_list(parsed.get("opportunities"), business_name) or fallback.opportunities
        risk_alerts = self._sanitize_list(parsed.get("risk_alerts"), business_name) or fallback.risk_alerts

        # Basic grounding guardrail:
        # if there are no opportunity signals in source data, reject outputs that invent monetary opportunities.
        if not output.opportunity_hunter:
            has_money_hint = any("$" in line for line in priorities + opportunities + risk_alerts)
            if has_money_hint:
                return None

        return Digest(
            generated_at=fallback.generated_at,
            headline=cleaned_headline,
            priorities=priorities[:5],
            opportunities=opportunities[:5],
            risk_alerts=risk_alerts[:5],
        )

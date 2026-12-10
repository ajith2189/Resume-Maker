"""LLM client interface: universal LiteLLM client and demo client."""

from __future__ import annotations

import json
import os
import time
from abc import ABC, abstractmethod
from typing import TypeVar

from pydantic import BaseModel

from resume_tailor.config import load_config, load_env, get_api_key, PROVIDERS
from resume_tailor.models import (
    ChatEditResult, CoverLetter, CoverLetterEditResult,
    Draft, DraftBullet, DraftExperience, DraftProject, DraftSummary,
    JobAnalysis, Requirement, ReviewChange, ReviewResult,
    Selection, ExperienceSelection, CoverageItem, SkillGroup,
    StepCost, Verification, VerificationIssue,
)

T = TypeVar("T", bound=BaseModel)


class BaseLLMClient(ABC):
    @abstractmethod
    def call(
        self,
        step_name: str,
        prompt: str,
        output_model: type[T],
    ) -> tuple[T, StepCost]:
        ...


class LiteLLMClient(BaseLLMClient):
    """Universal LLM client using LiteLLM. Works with any supported provider."""

    def __init__(self) -> None:
        load_env()
        self.cfg = load_config()

    def call(
        self,
        step_name: str,
        prompt: str,
        output_model: type[T],
    ) -> tuple[T, StepCost]:
        import litellm

        model = self.cfg.step_models.get(step_name, self.cfg.effective_model())
        prices = self.cfg.prices_per_million_tokens.get(model)

        kwargs: dict = {
            "model": model,
            "max_tokens": self.cfg.max_tokens,
            "messages": [{"role": "user", "content": prompt}],
            "response_format": output_model,
        }

        if self.cfg.provider == "custom" and self.cfg.custom_base_url:
            kwargs["api_base"] = self.cfg.custom_base_url

        api_key = get_api_key(self.cfg.provider)
        if api_key and api_key != "not-needed":
            kwargs["api_key"] = api_key

        if self.cfg.thinking and self.cfg.provider == "anthropic":
            kwargs["thinking"] = {"type": "adaptive"}

        last_err = None
        for attempt in range(3):
            try:
                response = litellm.completion(**kwargs)
                break
            except Exception as e:
                last_err = e
                err_str = str(e).lower()
                if any(word in err_str for word in ("rate", "overload", "529", "429", "too many")):
                    time.sleep(2 ** attempt)
                    continue
                raise
        else:
            raise last_err  # type: ignore[misc]

        raw_content = response.choices[0].message.content
        if isinstance(raw_content, str):
            try:
                parsed = json.loads(raw_content)
            except json.JSONDecodeError:
                import re
                json_match = re.search(r"\{[\s\S]*\}", raw_content)
                if json_match:
                    parsed = json.loads(json_match.group())
                else:
                    raise ValueError(f"Model returned non-JSON: {raw_content[:200]}")
            result = output_model.model_validate(parsed)
        else:
            result = output_model.model_validate(raw_content)

        input_tokens = getattr(response.usage, "prompt_tokens", 0) or 0
        output_tokens = getattr(response.usage, "completion_tokens", 0) or 0
        input_cost = input_tokens * prices.input / 1_000_000 if prices else 0
        output_cost = output_tokens * prices.output / 1_000_000 if prices else 0

        cost = StepCost(
            step=step_name,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            input_cost=input_cost,
            output_cost=output_cost,
            total_cost=input_cost + output_cost,
        )
        return result, cost


class DemoLLMClient(BaseLLMClient):
    """Returns pre-built sample outputs. Never calls any API."""

    def call(
        self,
        step_name: str,
        prompt: str,
        output_model: type[T],
    ) -> tuple[T, StepCost]:
        result = self._demo_output(step_name, output_model)
        cost = StepCost(step=step_name)
        return result, cost

    def _demo_output(self, step_name: str, output_model: type[T]) -> T:
        if output_model is JobAnalysis:
            return JobAnalysis(
                company="NovaLedger",
                role_title="Senior Python Backend Engineer",
                seniority="Senior",
                domain="Fintech / Payments",
                must_have=[
                    Requirement(requirement="5+ years backend Python", jd_quote="5+ years of professional backend development, strong Python"),
                    Requirement(requirement="Distributed systems experience", jd_quote="Experience with distributed systems, message queues and relational databases"),
                    Requirement(requirement="Cloud infrastructure (AWS)", jd_quote="Experience with cloud infrastructure (AWS preferred) and containers"),
                ],
                nice_to_have=[
                    Requirement(requirement="Go experience", jd_quote="Go experience"),
                    Requirement(requirement="Terraform", jd_quote="Infrastructure as code (Terraform)"),
                    Requirement(requirement="Team lead / mentoring", jd_quote="Experience in a team lead or mentoring role"),
                ],
                responsibilities=[
                    "Design and build high-throughput backend services in Python (FastAPI)",
                    "Own reliability and performance of payment processing APIs",
                    "Work with Kafka and PostgreSQL at scale",
                    "Improve observability, alerting and incident response",
                    "Mentor engineers and take part in hiring",
                ],
                keywords=["Python", "FastAPI", "Kafka", "PostgreSQL", "AWS", "Docker", "Kubernetes", "PCI DSS", "payments", "distributed systems"],
                tone="Professional fintech, hands-on engineering culture",
            )  # type: ignore[return-value]
        elif output_model is Selection:
            return Selection(
                summary_fact_ids=["sum-years", "sum-domain", "sum-lead"],
                experience=[
                    ExperienceSelection(job_id="acme", bullet_ids=["acme-retry", "acme-latency", "acme-lead", "acme-oncall", "acme-pci"], why="Strong payments/backend match"),
                    ExperienceSelection(job_id="datacorp", bullet_ids=["dc-etl", "dc-api", "dc-k8s"], why="Platform and scale experience"),
                    ExperienceSelection(job_id="webshop", bullet_ids=["ws-shop"], why="Early career, keep brief"),
                ],
                project_ids=["proj-budget"],
                skill_ids=["sk-python", "sk-go", "sk-sql", "sk-kafka", "sk-redis", "sk-fastapi", "sk-k8s", "sk-terraform", "sk-aws", "sk-grafana"],
                education_ids=["edu-tum"],
                extra_ids=["cert-aws", "lang-en", "lang-de"],
                coverage=[
                    CoverageItem(requirement="5+ years backend Python", matched_ids=["acme-latency", "dc-etl", "dc-api"], status="strong"),
                    CoverageItem(requirement="Distributed systems", matched_ids=["acme-retry", "dc-etl"], status="strong"),
                    CoverageItem(requirement="Cloud infrastructure", matched_ids=["dc-k8s"], status="strong"),
                ],
                missing_requirements=[],
            )  # type: ignore[return-value]
        elif output_model is Draft:
            return Draft(
                summary=DraftSummary(
                    text="Backend engineer with 6 years of experience in Python and Go, specializing in payments infrastructure and B2B SaaS platforms. Led a team of 4 engineers and built systems processing millions of transactions.",
                    source_ids=["sum-years", "sum-domain", "sum-lead"],
                ),
                experience=[
                    DraftExperience(job_id="acme", bullets=[
                        DraftBullet(text="Rewrote the payment retry service in Go, reducing failed charges by 18% and recovering approximately EUR 40k per month", source_ids=["acme-retry"]),
                        DraftBullet(text="Reduced p95 API latency from 480 ms to 120 ms by implementing Redis caching and resolving N+1 queries in the FastAPI backend", source_ids=["acme-latency"]),
                        DraftBullet(text="Led a team of 4 engineers for 18 months, conducting planning, code reviews, and 25+ hiring interviews", source_ids=["acme-lead"]),
                        DraftBullet(text="Established on-call runbooks and Grafana alerts, cutting mean incident resolution time from 2 hours to 1 hour", source_ids=["acme-oncall"]),
                        DraftBullet(text="Prepared the payments service for PCI DSS audit, passing with zero major findings", source_ids=["acme-pci"]),
                    ]),
                    DraftExperience(job_id="datacorp", bullets=[
                        DraftBullet(text="Built a Python ETL pipeline processing 50M events per day into the data warehouse using Airflow and BigQuery", source_ids=["dc-etl"]),
                        DraftBullet(text="Designed the public REST API serving 300+ customer integrations with Django and OpenAPI", source_ids=["dc-api"]),
                    ]),
                    DraftExperience(job_id="webshop", bullets=[
                        DraftBullet(text="Built product search and checkout for an e-commerce platform with 20k monthly users", source_ids=["ws-shop"]),
                    ]),
                ],
                projects=[
                    DraftProject(project_id="proj-budget", bullets=[
                        DraftBullet(text="Created an open-source Python CLI for personal budgeting with 1.2k GitHub stars and 15 contributors", source_ids=["proj-budget-1"]),
                    ]),
                ],
                skills=[
                    SkillGroup(group_name="Languages", skill_ids=["sk-python", "sk-go", "sk-sql"]),
                    SkillGroup(group_name="Data & Messaging", skill_ids=["sk-kafka", "sk-redis"]),
                    SkillGroup(group_name="Frameworks", skill_ids=["sk-fastapi"]),
                    SkillGroup(group_name="Cloud & DevOps", skill_ids=["sk-k8s", "sk-terraform", "sk-aws", "sk-grafana"]),
                ],
            )  # type: ignore[return-value]
        elif output_model is Verification:
            return Verification(issues=[], passed=True)  # type: ignore[return-value]
        elif output_model is ReviewResult:
            draft_result = self._demo_output("write", Draft)
            return ReviewResult(draft=draft_result, changes=[])  # type: ignore[return-value]
        elif output_model is CoverLetter:
            return CoverLetter(
                greeting="Dear Hiring Team,",
                paragraphs=[
                    "I am writing to express my strong interest in the Senior Python Backend Engineer position at NovaLedger. With 6 years of backend engineering experience specializing in payments infrastructure and distributed systems, I am excited about the opportunity to contribute to your fintech platform.",
                    "In my current role at Acme Pay, I rewrote the payment retry service in Go, reducing failed charges by 18% and recovering approximately EUR 40k per month. I also reduced p95 API latency from 480 ms to 120 ms through Redis caching and query optimization. These experiences directly align with NovaLedger's focus on high-throughput, reliable payment processing.",
                    "Beyond technical contributions, I led a team of 4 engineers for 18 months and prepared our payments service for PCI DSS audit with zero major findings. I am passionate about building reliable systems and mentoring fellow engineers.",
                    "I would welcome the opportunity to discuss how my experience in payments infrastructure and backend engineering can contribute to NovaLedger's mission. Thank you for considering my application.",
                ],
                closing="Sincerely,",
                source_ids=["acme-retry", "acme-latency", "acme-lead", "acme-pci", "sum-years", "sum-domain"],
            )  # type: ignore[return-value]
        elif output_model is ChatEditResult:
            draft_result = self._demo_output("write", Draft)
            return ChatEditResult(draft=draft_result, explanation="Applied the requested changes.", changes_made=["Updated as requested"])  # type: ignore[return-value]
        elif output_model is CoverLetterEditResult:
            cl_result = self._demo_output("cover_letter", CoverLetter)
            return CoverLetterEditResult(cover_letter=cl_result, explanation="Applied the requested changes.", changes_made=["Updated as requested"])  # type: ignore[return-value]
        else:
            return output_model()  # type: ignore[return-value]


def get_llm_client(demo: bool = False) -> BaseLLMClient | None:
    if demo:
        return DemoLLMClient()
    from resume_tailor.config import has_api_key
    if not has_api_key():
        return None
    return LiteLLMClient()

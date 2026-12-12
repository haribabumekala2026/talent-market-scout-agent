from typing import Literal, Optional

from pydantic import BaseModel, Field


class SearchPlan(BaseModel):
    role: str
    location: str
    country: str
    job_titles: list[str]
    keywords: list[str]
    days_back: int = Field(default=30, ge=1)
    target_jobs: int = Field(default=50, ge=1)


class SkillFrequency(BaseModel):
    skill: str
    count: int = Field(ge=0)
    percentage: float = Field(ge=0, le=100)


class Employer(BaseModel):
    company: str
    job_count: int = Field(ge=0)


class SalaryAnalysis(BaseModel):
    currency: str
    period: str
    median_salary: Optional[float] = None
    lower_quartile: Optional[float] = None
    upper_quartile: Optional[float] = None
    salary_disclosure_percentage: float = Field(
        ge=0, le=100
    )
    sample_size: int = Field(ge=0)


class MarketInsight(BaseModel):
    insight: str
    evidence: str
    evidence_count: int = Field(ge=0)
    confidence: Literal["High", "Medium", "Low"]
    confidence_reason: str


class Recommendation(BaseModel):
    recommended_job_title: str
    salary_min: Optional[float] = None
    salary_max: Optional[float] = None
    required_skills: list[str]
    reason: str


class RunNotes(BaseModel):
    clarification_questions: list[str]
    clarification_answers: dict[str, str]
    assumptions: list[str]
    jobs_analyzed: int = Field(ge=0)
    limitations: list[str]


class MarketReport(BaseModel):
    role: str
    location: str
    summary: str
    total_jobs: int = Field(ge=0)
    top_employers: list[Employer]
    top_skills: list[SkillFrequency]
    salary_analysis: SalaryAnalysis
    market_insights: list[MarketInsight]
    recommendation: Recommendation
    hiring_outlook: Literal[
        "Favourable",
        "Competitive",
        "Hard to fill"
    ]
    outlook_reason: str
    run_notes: RunNotes
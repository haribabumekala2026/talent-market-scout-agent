from typing import TypedDict, Any


class AgentState(TypedDict, total=False):
    role: str
    location: str
    seniority: str
    remote: bool
    currency: str

    clarification_questions: list[str]
    clarification_answers: dict[str, str]

    search_plan: dict[str, Any]
    jobs: list[dict[str, Any]]
    filtered_jobs: list[dict[str, Any]]

    retry_count: int
    analysis: dict[str, Any]

    final_report: dict[str, Any]
    markdown_report: str

    errors: list[str]
    assumptions: list[str]
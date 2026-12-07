"""Request and response models. JSON uses camelCase for the TypeScript frontend."""
from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel


class ApiModel(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, protected_namespaces=())


ReviewStatus = Literal["unreviewed", "agree", "disagree", "uncertain"]


# --- Profile --------------------------------------------------------------
class Profile(ApiModel):
    id: str
    email: str | None = None
    full_name: str | None = None
    role: str | None = None
    institution: str | None = None
    preferences: dict[str, Any] = Field(default_factory=dict)
    created_at: str | None = None


class ProfileUpdate(ApiModel):
    full_name: str | None = Field(None, max_length=120)
    role: str | None = Field(None, max_length=80)
    institution: str | None = Field(None, max_length=160)
    preferences: dict[str, Any] | None = None


# --- Modules / models -----------------------------------------------------
class ModelSummary(ApiModel):
    name: str
    version: str
    framework: str
    labels: list[str]
    input_size: tuple[int, int]
    decision_threshold: float | None
    supports_gradcam: bool
    released_at: str | None = None
    test_metrics: dict[str, float] = Field(default_factory=dict)
    object_assessed: str | None = None
    safety_controls: list[str] = Field(default_factory=list)


class Deployment(ApiModel):
    state: Literal["deployed", "not_deployed", "error"]
    error: str | None = None


class ModuleInfo(ApiModel):
    key: str
    title: str
    modality: str
    description: str
    stage: Literal["live", "development"]
    labels: list[str]
    deployment: Deployment
    model: ModelSummary | None = None


# --- Analyses -------------------------------------------------------------
class ClassProbability(ApiModel):
    label: str
    probability: float


class ImageMeta(ApiModel):
    name: str
    size: int
    width: int
    height: int
    mime_type: str


OutputStatus = Literal["result_available", "unable_to_assess"]


class AnalysisSummary(ApiModel):
    id: str
    reference: str
    module: str
    status: str
    output_status: OutputStatus = "result_available"
    predicted_label: str | None
    confidence: float | None
    model_name: str | None
    model_version: str | None
    review_status: ReviewStatus
    created_at: str


class Analysis(AnalysisSummary):
    status_reasons: list[str] = Field(default_factory=list)
    result_text: str | None = None
    score_kind: Literal["calibrated_probability", "model_score"] = "model_score"
    object_assessed: str | None = None
    model_card_versions: dict[str, str | None] = Field(default_factory=dict)
    probabilities: list[ClassProbability] = Field(default_factory=list)
    threshold: float | None = None
    preprocessing: dict[str, Any] = Field(default_factory=dict)
    processing_ms: int | None = None
    image: ImageMeta | None = None
    image_url: str | None = None
    gradcam_url: str | None = None
    notes: str | None = None
    reviewer_comment: str | None = None
    updated_at: str | None = None


class AnalysisPage(ApiModel):
    items: list[AnalysisSummary]
    total: int
    limit: int
    offset: int


class AnalysisUpdate(ApiModel):
    review_status: ReviewStatus | None = None
    reviewer_comment: str | None = Field(None, max_length=2000)
    notes: str | None = Field(None, max_length=2000)


# --- Dashboard ------------------------------------------------------------
class DailyCount(ApiModel):
    date: str
    count: int


class Dashboard(ApiModel):
    total_analyses: int
    analyses_this_week: int
    by_module: dict[str, int]
    by_label: dict[str, int]
    by_review_status: dict[str, int]
    by_output_status: dict[str, int] = Field(default_factory=dict)
    daily: list[DailyCount]
    mean_confidence: float | None
    recent: list[AnalysisSummary]


# --- Notifications --------------------------------------------------------
class Notification(ApiModel):
    id: str
    kind: str
    title: str
    body: str | None = None
    link: str | None = None
    read_at: str | None = None
    created_at: str


class NotificationList(ApiModel):
    items: list[Notification]
    unread: int


class MarkRead(ApiModel):
    ids: list[str] | None = None


# --- Assistant ------------------------------------------------------------
class AssistantStatus(ApiModel):
    enabled: bool
    model: str | None = None


class ConversationCreate(ApiModel):
    title: str | None = Field(None, max_length=120)
    analysis_id: str | None = None


class Conversation(ApiModel):
    id: str
    title: str
    analysis_id: str | None = None
    created_at: str
    updated_at: str | None = None


class ChatMessage(ApiModel):
    id: str
    role: Literal["user", "assistant"]
    content: str
    created_at: str


class ChatRequest(ApiModel):
    content: str = Field(min_length=1, max_length=8000)

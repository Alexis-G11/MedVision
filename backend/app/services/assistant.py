"""MedVision research assistant backed by Claude (Anthropic Messages API)."""
from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Protocol

from ..ml.registry import MODULES, ModelRegistry

SYSTEM_PROMPT = """You are the MedVision AI research assistant, built into a medical-imaging research platform.

The platform currently has these analysis modules:
{modules}

What you help with:
- Explaining analysis results on this platform: what a predicted label, model probability, decision threshold and Grad-CAM overlay mean, and what they do not mean.
- Explaining machine-learning concepts used here (CNNs, preprocessing, normalisation, patient-level splits, evaluation metrics, calibration, explainability).
- Helping the user write research notes, methodology text and reviewer comments.
- Navigating the platform (Dashboard, New analysis, module workspaces, History, Reports, Model performance, Settings).

Rules you always follow:
- Outputs on this platform are research results, not diagnoses. Never present a model output as a confirmed diagnosis or as a substitute for qualified microscopy or clinical review. Say so plainly when it matters.
- Model probability is not diagnostic certainty. A confident prediction can be wrong.
- Grad-CAM shows which regions influenced the model; it does not prove the model reasoned correctly.
- Do not give treatment or dosing advice for individual patients. Direct those questions to a qualified clinician.
- Only state facts about a specific analysis or model that appear in the context below. If something is not in the context, say you do not have it.
- Be concise and precise. Use short paragraphs and lists where they help.
{context}"""


def describe_modules(registry: ModelRegistry) -> str:
    lines = []
    for key, spec in MODULES.items():
        loaded = registry.get(key)
        if spec.stage == "development":
            state = "in development (not accepting analyses)"
        elif loaded and loaded.card:
            state = f"live, model {loaded.card.name} v{loaded.card.version}, labels {', '.join(loaded.card.labels)}"
        else:
            state = "live, model not yet deployed on the server"
        lines.append(f"- {spec.title} ({spec.modality}): {state}")
    return "\n".join(lines)


def describe_analysis(row: dict, registry: ModelRegistry) -> str:
    probs = ", ".join(f"{k}: {v:.3f}" for k, v in (row.get("probabilities") or {}).items())
    parts = [
        "\nThe user has linked this conversation to one of their analyses:",
        f"- Reference: {row.get('reference')}",
        f"- Module: {row.get('module')}",
        f"- Output status: {row.get('output_status') or 'result_available'}"
        + (f" (reasons: {'; '.join(row.get('status_reasons') or [])})" if row.get("status_reasons") else ""),
        f"- Object assessed: {(row.get('inference_details') or {}).get('object_assessed') or 'image'}",
        f"- Predicted label: {row.get('predicted_label')} (model probability {row.get('confidence'):.3f})" if row.get("confidence") is not None else "",
        f"- Class probabilities: {probs}" if probs else "",
        f"- Decision threshold: {row.get('threshold')}" if row.get("threshold") is not None else "",
        f"- Model: {row.get('model_name')} v{row.get('model_version')}",
        f"- Preprocessing: {row.get('preprocessing')}",
        f"- Grad-CAM available: {'yes' if row.get('gradcam_path') else 'no'}",
        f"- Review status: {row.get('review_status')}; reviewer comment: {row.get('reviewer_comment') or 'none'}",
        f"- Notes: {row.get('notes') or 'none'}",
    ]
    loaded = registry.get(row.get("module", ""))
    if loaded and loaded.card and loaded.card.version == row.get("model_version"):
        card = loaded.card
        if card.evaluation and card.evaluation.metrics:
            parts.append(f"- Published test-set metrics for this model: {card.evaluation.metrics}")
        if card.limitations:
            parts.append(f"- Documented model limitations: {'; '.join(card.limitations)}")
    return "\n".join(p for p in parts if p)


class ChatBackend(Protocol):
    def stream(self, system: str, messages: list[dict]) -> AsyncIterator[str]: ...


class AnthropicBackend:
    def __init__(self, api_key: str, model: str, max_tokens: int) -> None:
        from anthropic import AsyncAnthropic  # noqa: PLC0415

        self._client = AsyncAnthropic(api_key=api_key)
        self.model = model
        self._max_tokens = max_tokens

    async def stream(self, system: str, messages: list[dict]) -> AsyncIterator[str]:
        async with self._client.messages.stream(
            model=self.model, max_tokens=self._max_tokens, system=system, messages=messages
        ) as stream:
            async for text in stream.text_stream:
                yield text

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, status

from ..auth import CurrentUser, get_current_user
from ..config import get_settings
from ..deps import get_registry
from ..ml.registry import LoadedModel, ModelRegistry
from ..schemas import Deployment, ModelSummary, ModuleInfo

router = APIRouter(prefix="/api", tags=["system"])


@router.get("/health")
async def health() -> dict:
    return {"status": "ok"}


@router.get("/health/ready")
async def ready(request: Request) -> dict:
    db = getattr(request.app.state, "db", None)
    registry: ModelRegistry = request.app.state.registry
    database_ok = bool(db and await db.ping())
    return {
        "status": "ok" if database_ok else "degraded",
        "database": database_ok,
        "assistant": bool(get_settings().anthropic_api_key),
        "models": {key: m.state for key, m in registry.models.items()},
    }


def module_info(loaded: LoadedModel) -> ModuleInfo:
    spec, card = loaded.spec, loaded.card
    summary = None
    if card is not None and loaded.predictor is not None:
        controls = []
        if card.quality_gate:
            controls.append("Input quality checks (size, background, contrast, sharpness, colour) before the model runs")
        if card.ood:
            controls.append("Out-of-distribution check: images unlike the validation data are not assessed")
        if card.calibration:
            controls.append(f"Scores calibrated on validation data (temperature {card.calibration.temperature:.2f})")
        if card.abstention:
            controls.append(f"Scores between {card.abstention.low:.2f} and {card.abstention.high:.2f} return \"unable to assess\"")
        summary = ModelSummary(
            object_assessed=card.wording.object_assessed if card.wording else None,
            safety_controls=controls,
            name=card.name,
            version=card.version,
            framework=card.framework,
            labels=card.labels,
            input_size=card.preprocessing.input_size,
            decision_threshold=card.decision_threshold if card.output == "sigmoid_logit" else None,
            supports_gradcam=loaded.supports_explanations,
            released_at=card.released_at,
            test_metrics=card.evaluation.metrics if card.evaluation else {},
        )
    return ModuleInfo(
        key=spec.key,
        title=spec.title,
        modality=spec.modality,
        description=spec.description,
        stage=spec.stage,
        labels=card.labels if card else list(spec.planned_labels),
        deployment=Deployment(state=loaded.state, error=loaded.error),
        model=summary,
    )


@router.get("/modules", response_model=list[ModuleInfo], response_model_by_alias=True)
async def list_modules(
    _: CurrentUser = Depends(get_current_user), registry: ModelRegistry = Depends(get_registry)
) -> list[ModuleInfo]:
    return [module_info(m) for m in registry.models.values()]


@router.get("/modules/{key}/model-card")
async def model_card(
    key: str, _: CurrentUser = Depends(get_current_user), registry: ModelRegistry = Depends(get_registry)
) -> dict:
    loaded = registry.get(key)
    if loaded is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Unknown module.")
    if loaded.card is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No model has been deployed for this module yet.")
    return loaded.card.model_dump(mode="json")

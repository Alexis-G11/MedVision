from __future__ import annotations

import csv
import io
import mimetypes
import secrets
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query as Q, Response, UploadFile, status
from fastapi.concurrency import run_in_threadpool

from ..auth import CurrentUser, get_current_user
from ..config import Settings, get_settings
from ..deps import audit, get_db, get_registry, get_storage, notify, rate_limiter
from ..ml.preprocessing import InvalidImage, decode_image
from ..ml.registry import MODULES, ModelRegistry
from ..schemas import Analysis, AnalysisPage, AnalysisSummary, AnalysisUpdate, ClassProbability, ImageMeta
from ..services.database import Database, Filter, Query, eq
from ..services.reports import build_analysis_pdf
from ..services.storage import Storage

router = APIRouter(prefix="/api/analyses", tags=["analyses"])

_REF_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
SUMMARY_COLUMNS = "id,reference,module,status,output_status,predicted_label,confidence,model_name,model_version,review_status,created_at"


def new_reference() -> str:
    stamp = datetime.now(timezone.utc).strftime("%y%m%d")
    return f"MV-{stamp}-{''.join(secrets.choice(_REF_ALPHABET) for _ in range(5))}"


def to_summary(row: dict) -> AnalysisSummary:
    return AnalysisSummary.model_validate({**row, "review_status": row.get("review_status") or "unreviewed",
                                           "output_status": row.get("output_status") or "result_available"})


async def to_analysis(row: dict, storage: Storage, settings: Settings) -> Analysis:
    probabilities = sorted(
        (ClassProbability(label=k, probability=v) for k, v in (row.get("probabilities") or {}).items()),
        key=lambda p: -p.probability,
    )
    meta = row.get("image_meta") or None
    details = row.get("inference_details") or {}
    return Analysis.model_validate(
        {
            **row,
            "review_status": row.get("review_status") or "unreviewed",
            "output_status": row.get("output_status") or "result_available",
            "status_reasons": row.get("status_reasons") or [],
            "result_text": details.get("result_text"),
            "score_kind": details.get("score_kind", "model_score"),
            "object_assessed": details.get("object_assessed"),
            "model_card_versions": details.get("versions", {}),
            "probabilities": probabilities,
            "image": ImageMeta.model_validate(meta) if meta else None,
            "image_url": await storage.signed_url(row["image_path"], settings.signed_url_ttl_seconds) if row.get("image_path") else None,
            "gradcam_url": await storage.signed_url(row["gradcam_path"], settings.signed_url_ttl_seconds) if row.get("gradcam_path") else None,
        }
    )


async def get_owned(db: Database, user: CurrentUser, analysis_id: str) -> dict:
    try:
        uuid.UUID(analysis_id)
    except ValueError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Analysis not found.") from exc
    rows, _ = await db.select("analyses", Query(filters=[eq("id", analysis_id), eq("user_id", user.id)], limit=1, order_by=None))
    if not rows:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Analysis not found.")
    return rows[0]


@router.post("", response_model=Analysis, response_model_by_alias=True, status_code=status.HTTP_201_CREATED)
async def create_analysis(
    module: str = Form(...),
    file: UploadFile = File(...),
    notes: str | None = Form(None, max_length=2000),
    user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db),
    storage: Storage = Depends(get_storage),
    registry: ModelRegistry = Depends(get_registry),
    settings: Settings = Depends(get_settings),
) -> Analysis:
    spec = MODULES.get(module)
    if spec is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Unknown analysis module.")
    if spec.stage != "live":
        raise HTTPException(status.HTTP_409_CONFLICT, f"{spec.title} is in development and not accepting analyses yet.")
    loaded = registry.get(module)
    if loaded is None or loaded.state != "deployed" or loaded.card is None:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            f"No {spec.title} model is deployed on the server yet." if (loaded is None or loaded.state == "not_deployed")
            else f"The {spec.title} model failed to load: {loaded.error}",
        )
    rate_limiter.check("analyze", user.id, settings.analyze_rate_per_minute)

    content_type = (file.content_type or "").lower()
    if content_type not in settings.allowed_image_types:
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, "Upload a PNG, JPEG, BMP, TIFF or WebP image.")
    max_bytes = settings.max_upload_mb * 1024 * 1024
    data = await file.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, f"Images must be {settings.max_upload_mb} MB or smaller.")
    try:
        decoded = decode_image(data)
    except InvalidImage as exc:
        raise HTTPException(422, str(exc)) from exc

    try:
        output = await run_in_threadpool(loaded.run, decoded.image, True)
    except Exception as exc:
        raise HTTPException(status.HTTP_500_INTERNAL_SERVER_ERROR, "The model could not process this image.") from exc

    analysis_id = str(uuid.uuid4())
    extension = mimetypes.guess_extension(content_type) or ".img"
    image_path = f"{user.id}/{analysis_id}/original{extension}"
    await storage.upload(image_path, data, content_type)
    gradcam_path = None
    if output.gradcam_png:
        gradcam_path = f"{user.id}/{analysis_id}/gradcam.png"
        await storage.upload(gradcam_path, output.gradcam_png, "image/png")

    card = loaded.card
    pre = card.preprocessing
    available = output.status == "result_available"
    row = await db.insert(
        "analyses",
        {
            "id": analysis_id,
            "user_id": user.id,
            "reference": new_reference(),
            "module": module,
            "status": "completed",
            "output_status": output.status,
            "status_reasons": output.reasons,
            "predicted_label": output.label if available else None,
            "confidence": output.confidence if available else None,
            "probabilities": output.probabilities,
            "threshold": output.threshold,
            "model_name": card.name,
            "model_version": card.version,
            "preprocessing": {
                "resize": f"{pre.input_size[1]}×{pre.input_size[0]} ({pre.interpolation})",
                "colorMode": pre.color_mode,
                "normalization": "channel-wise mean/std" if pre.mean else f"divide by {pre.scale:g}",
            },
            "processing_ms": output.processing_ms,
            "inference_details": {
                "result_text": output.result_text,
                "score_kind": output.score_kind,
                "raw_score": output.raw_score,
                "object_assessed": card.wording.object_assessed if card.wording else None,
                "versions": {"model": card.version, "preprocessing": card.preprocessing_version,
                             "threshold": card.threshold_version, "weights_sha256": card.weights_sha256},
                "checks": {k: v for k, v in output.checks.items() if k != "quality_gate"}
                | ({"quality_gate_passed": output.checks["quality_gate"]["passed"]} if "quality_gate" in output.checks else {}),
            },
            "image_path": image_path,
            "gradcam_path": gradcam_path,
            "image_meta": {
                "name": (file.filename or "image")[:200],
                "size": len(data),
                "width": decoded.width,
                "height": decoded.height,
                "mime_type": content_type,
            },
            "notes": (notes or "").strip() or None,
            "review_status": "unreviewed",
        },
    )
    headline = output.label if available else "Unable to assess"
    await notify(db, user.id, "analysis", f"{spec.title}: {headline}", f"Reference {row['reference']}", f"/results/{analysis_id}")
    await audit(db, user, "analysis.create", "analysis", analysis_id,
                {"module": module, "model_version": card.version, "output_status": output.status})
    return await to_analysis(row, storage, settings)


@router.get("", response_model=AnalysisPage, response_model_by_alias=True)
async def list_analyses(
    q: str | None = Q(None, max_length=80),
    module: str | None = None,
    label: str | None = None,
    review_status: str | None = Q(None, alias="reviewStatus"),
    limit: int = Q(20, ge=1, le=100),
    offset: int = Q(0, ge=0),
    user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db),
) -> AnalysisPage:
    filters: list[Filter] = [eq("user_id", user.id)]
    if module:
        filters.append(eq("module", module))
    if label:
        filters.append(eq("predicted_label", label))
    if review_status:
        filters.append(eq("review_status", review_status))
    rows, total = await db.select(
        "analyses",
        Query(filters=filters, search_columns=["reference", "predicted_label", "notes"], search_term=q,
              limit=limit, offset=offset, columns=SUMMARY_COLUMNS),
    )
    return AnalysisPage(items=[to_summary(r) for r in rows], total=total, limit=limit, offset=offset)


@router.get("/export.csv")
async def export_csv(user: CurrentUser = Depends(get_current_user), db: Database = Depends(get_db)) -> Response:
    rows, _ = await db.select(
        "analyses",
        Query(filters=[eq("user_id", user.id)], limit=10000,
              columns=SUMMARY_COLUMNS + ",probabilities,threshold,processing_ms,reviewer_comment,notes,status_reasons"),
    )
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["reference", "created_at", "module", "output_status", "status_reasons", "predicted_label", "confidence",
                     "threshold", "model", "model_version", "review_status", "reviewer_comment", "notes", "processing_ms", "probabilities"])
    for r in rows:
        writer.writerow([r["reference"], r["created_at"], r["module"], r.get("output_status") or "result_available",
                         " | ".join(r.get("status_reasons") or []), r.get("predicted_label"), r.get("confidence"), r.get("threshold"),
                         r.get("model_name"), r.get("model_version"), r.get("review_status"), r.get("reviewer_comment"), r.get("notes"),
                         r.get("processing_ms"), r.get("probabilities")])
    await audit(db, user, "analysis.export", "analysis", None, {"rows": len(rows)})
    return Response(buffer.getvalue(), media_type="text/csv",
                    headers={"Content-Disposition": 'attachment; filename="medvision-analyses.csv"'})


@router.get("/{analysis_id}", response_model=Analysis, response_model_by_alias=True)
async def get_analysis(
    analysis_id: str,
    user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db),
    storage: Storage = Depends(get_storage),
    settings: Settings = Depends(get_settings),
) -> Analysis:
    return await to_analysis(await get_owned(db, user, analysis_id), storage, settings)


@router.patch("/{analysis_id}", response_model=Analysis, response_model_by_alias=True)
async def update_analysis(
    analysis_id: str,
    body: AnalysisUpdate,
    user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db),
    storage: Storage = Depends(get_storage),
    settings: Settings = Depends(get_settings),
) -> Analysis:
    await get_owned(db, user, analysis_id)
    changes = body.model_dump(exclude_unset=True, by_alias=False)
    if changes:
        changes["updated_at"] = datetime.now(timezone.utc).isoformat()
        rows = await db.update("analyses", [eq("id", analysis_id), eq("user_id", user.id)], changes)
        await audit(db, user, "analysis.update", "analysis", analysis_id, {k: v for k, v in changes.items() if k == "review_status"})
        row = rows[0]
    else:
        row = await get_owned(db, user, analysis_id)
    return await to_analysis(row, storage, settings)


@router.delete("/{analysis_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_analysis(
    analysis_id: str,
    user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db),
    storage: Storage = Depends(get_storage),
) -> Response:
    row = await get_owned(db, user, analysis_id)
    await db.delete("analyses", [eq("id", analysis_id), eq("user_id", user.id)])
    await storage.remove([p for p in (row.get("image_path"), row.get("gradcam_path")) if p])
    await audit(db, user, "analysis.delete", "analysis", analysis_id, {"reference": row.get("reference")})
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{analysis_id}/report.pdf")
async def analysis_report(
    analysis_id: str,
    user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db),
    storage: Storage = Depends(get_storage),
    registry: ModelRegistry = Depends(get_registry),
) -> Response:
    row = await get_owned(db, user, analysis_id)

    async def fetch(path: str | None) -> bytes | None:
        if not path:
            return None
        try:
            return await storage.download(path)
        except HTTPException:
            return None

    loaded = registry.get(row["module"])
    card = loaded.card if loaded and loaded.card and loaded.card.version == row.get("model_version") else None
    pdf = await run_in_threadpool(
        build_analysis_pdf,
        row,
        MODULES[row["module"]].title if row["module"] in MODULES else row["module"],
        card,
        await fetch(row.get("image_path")),
        await fetch(row.get("gradcam_path")),
        user.email,
    )
    await audit(db, user, "report.download", "analysis", analysis_id)
    return Response(pdf, media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="{row["reference"]}.pdf"'})

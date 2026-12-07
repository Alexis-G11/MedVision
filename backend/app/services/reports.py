"""PDF analysis reports (ReportLab)."""
from __future__ import annotations

import io
from datetime import datetime, timezone

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from ..ml.model_card import ModelCard

INK = colors.HexColor("#0F1C2E")
MUTED = colors.HexColor("#5B6B7F")
RULE = colors.HexColor("#D9E1EA")
BLUE = colors.HexColor("#2446A8")

REVIEW_TEXT = {
    "unreviewed": "Not yet reviewed",
    "agree": "Reviewer agrees with the model output",
    "disagree": "Reviewer disagrees with the model output",
    "uncertain": "Reviewer marked the case as uncertain",
}


def _styles() -> dict[str, ParagraphStyle]:
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle("t", parent=base["Title"], fontName="Helvetica-Bold", fontSize=18, textColor=INK, alignment=TA_LEFT, spaceAfter=2),
        "sub": ParagraphStyle("s", parent=base["Normal"], fontSize=9, textColor=MUTED, spaceAfter=10),
        "h": ParagraphStyle("h", parent=base["Heading2"], fontName="Helvetica-Bold", fontSize=11.5, textColor=INK, spaceBefore=12, spaceAfter=6),
        "body": ParagraphStyle("b", parent=base["Normal"], fontSize=9.5, leading=13.5, textColor=INK),
        "small": ParagraphStyle("sm", parent=base["Normal"], fontSize=8.5, leading=12, textColor=MUTED),
        "result": ParagraphStyle("r", parent=base["Normal"], fontName="Helvetica-Bold", fontSize=15, textColor=BLUE, spaceAfter=4),
    }


def _kv_table(rows: list[tuple[str, str]]) -> Table:
    table = Table(rows, colWidths=[48 * mm, 122 * mm])
    table.setStyle(
        TableStyle(
            [
                ("FONT", (0, 0), (0, -1), "Helvetica", 9),
                ("FONT", (1, 0), (1, -1), "Helvetica", 9),
                ("TEXTCOLOR", (0, 0), (0, -1), MUTED),
                ("TEXTCOLOR", (1, 0), (1, -1), INK),
                ("LINEBELOW", (0, 0), (-1, -1), 0.4, RULE),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    return table


def _fit_image(data: bytes, max_w: float, max_h: float) -> Image | None:
    try:
        img = Image(io.BytesIO(data))
    except Exception:
        return None
    ratio = min(max_w / img.imageWidth, max_h / img.imageHeight)
    img.drawWidth, img.drawHeight = img.imageWidth * ratio, img.imageHeight * ratio
    return img


def _fmt_date(value: str | None) -> str:
    if not value:
        return "—"
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).strftime("%d %b %Y, %H:%M UTC")
    except ValueError:
        return value


def build_analysis_pdf(
    analysis: dict,
    module_title: str,
    card: ModelCard | None,
    image_bytes: bytes | None,
    gradcam_bytes: bytes | None,
    author: str | None,
) -> bytes:
    s = _styles()
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer, pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm, topMargin=18 * mm, bottomMargin=18 * mm,
        title=f"MedVision AI analysis {analysis['reference']}", author=author or "MedVision AI",
    )
    story: list = [
        Paragraph("MedVision AI analysis report", s["title"]),
        Paragraph(f"{module_title} &nbsp;|&nbsp; Reference {analysis['reference']} &nbsp;|&nbsp; Generated {datetime.now(timezone.utc).strftime('%d %b %Y, %H:%M UTC')}", s["sub"]),
    ]

    details = analysis.get("inference_details") or {}
    story.append(Paragraph("RESEARCH USE ONLY. Not a medical diagnosis. Not for clinical decisions.", s["small"]))
    story.append(Paragraph("Model output", s["h"]))
    if (analysis.get("output_status") or "result_available") != "result_available":
        story.append(Paragraph("Unable to assess", s["result"]))
        for reason in analysis.get("status_reasons") or []:
            story.append(Paragraph(f"• {reason}", s["body"]))
        probs = {}
    else:
        label = analysis.get("predicted_label") or "—"
        confidence = analysis.get("confidence")
        kind = "calibrated probability" if details.get("score_kind") == "calibrated_probability" else "model score (not a calibrated probability)"
        story.append(Paragraph(f"{label} ({confidence * 100:.1f}% {kind})" if confidence is not None else label, s["result"]))
        if details.get("result_text"):
            story.append(Paragraph(details["result_text"], s["body"]))
        probs = analysis.get("probabilities") or {}
    rows = [(k, f"{v * 100:.2f}%") for k, v in sorted(probs.items(), key=lambda kv: -kv[1])]
    if analysis.get("threshold") is not None:
        rows.append(("Decision threshold", f"{analysis['threshold']:.2f}"))
    if rows:
        story.append(_kv_table(rows))

    images = [img for img in (
        _fit_image(image_bytes, 78 * mm, 70 * mm) if image_bytes else None,
        _fit_image(gradcam_bytes, 78 * mm, 70 * mm) if gradcam_bytes else None,
    ) if img is not None]
    if images:
        story.append(Paragraph("Images", s["h"]))
        captions = ["Submitted image", "Grad-CAM overlay (regions that most influenced the output)"][: len(images)]
        grid = Table([images, [Paragraph(c, s["small"]) for c in captions]], colWidths=[85 * mm] * len(images))
        grid.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0)]))
        story.append(grid)

    image_meta = analysis.get("image_meta") or {}
    story.append(Paragraph("Analysis details", s["h"]))
    story.append(_kv_table([
        ("Analysed", _fmt_date(analysis.get("created_at"))),
        ("Model", f"{analysis.get('model_name') or '—'} v{analysis.get('model_version') or '—'}"),
        ("Object assessed", details.get("object_assessed") or "—"),
        ("Versions", ", ".join(f"{k}: {v}" for k, v in (details.get("versions") or {}).items() if v and k != "weights_sha256") or "—"),
        ("Processing time", f"{analysis.get('processing_ms')} ms" if analysis.get("processing_ms") is not None else "—"),
        ("Input image", f"{image_meta.get('name', '—')} ({image_meta.get('width', '?')} × {image_meta.get('height', '?')} px)"),
        ("Preprocessing", ", ".join(f"{k}: {v}" for k, v in (analysis.get("preprocessing") or {}).items()) or "—"),
    ]))

    story.append(Paragraph("Review", s["h"]))
    story.append(_kv_table([
        ("Status", REVIEW_TEXT.get(analysis.get("review_status") or "unreviewed", "—")),
        ("Reviewer comment", analysis.get("reviewer_comment") or "—"),
        ("Notes", analysis.get("notes") or "—"),
    ]))

    if card is not None and card.evaluation and card.evaluation.metrics:
        story.append(Paragraph("Published model evaluation", s["h"]))
        metric_rows = [(k.replace("_", " ").capitalize(), f"{v:.4f}") for k, v in card.evaluation.metrics.items()]
        if card.evaluation.n_images:
            metric_rows.insert(0, ("Test images", str(card.evaluation.n_images)))
        story.append(_kv_table(metric_rows))

    story.append(Paragraph("Limitations", s["h"]))
    limitations = list(card.limitations) if card else []
    limitations.insert(0, "This is a research output, not a diagnosis. Model probability is not diagnostic certainty. "
                          "A qualified professional must interpret the image with the full clinical picture.")
    for item in limitations:
        story.append(Paragraph(f"• {item}", s["body"]))
        story.append(Spacer(1, 2))

    doc.build(story)
    return buffer.getvalue()

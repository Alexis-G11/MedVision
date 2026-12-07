"""Choose the final model between two training rounds, using VALIDATION evidence only.

The rule below was written BEFORE round 2 was trained (pre-registered), so the choice cannot be
tuned to the results. The test set is never touched here.

A candidate replaces the baseline only if ALL of these hold:
  1. Discrimination kept:  clean validation AUROC >= baseline AUROC - 0.003.
  2. Safety floor:        on every condition the system answers for at least 20% of images
                          (clean + each perturbation), answered sensitivity >= 0.95 and answered
                          specificity >= 0.85; on clean images answered sensitivity >= 0.97.
  3. Usefulness:          clean coverage >= 0.85, and mean coverage over the perturbations is at
                          least 0.05 higher than the baseline's (the reason round 2 exists).
  4. Explanations:        mean heatmap attention on the black background <= max(0.20, baseline + 0.05).
Otherwise the baseline is kept. If the chosen model fails the safety floor, nothing is chosen and a
person must decide (the finalize script refuses to continue).
"""
from __future__ import annotations

from pathlib import Path

from ..common.repro import now_iso, read_json, write_json
from . import data as D

MIN_COVERAGE_TO_COUNT = 0.20
FLOOR_SENSITIVITY = 0.95
FLOOR_SPECIFICITY = 0.85
CLEAN_SENSITIVITY = 0.97
CLEAN_COVERAGE = 0.85
AUROC_TOLERANCE = 0.003
COVERAGE_GAIN = 0.05
CAM_LIMIT = 0.20
CAM_TOLERANCE = 0.05


def round_summary(cfg: dict) -> dict:
    out = D.output_dir(cfg)
    rob = read_json(out / "robustness.json")
    if "system" not in rob["none"]:
        raise SystemExit(f"{out / 'robustness.json'} was made by the old robustness step. Run robustness again for this round.")
    cam = read_json(out / "cam_audit.json")
    shares = [v for v in cam["mean_attention_on_black_background"].values() if v is not None]
    conditions = {}
    for name, r in rob.items():
        sysm = r["system"]
        conditions[name] = {"coverage": sysm["coverage"], "sensitivity": sysm.get("sensitivity"),
                            "specificity": sysm.get("specificity"), "auroc_all_cases": r["all_cases"]["auroc"],
                            "gate_rejected": r["quality_gate_rejected"]}
    counted = {k: v for k, v in conditions.items()
               if v["coverage"] >= MIN_COVERAGE_TO_COUNT and v["sensitivity"] is not None}
    degraded = [v["coverage"] for k, v in conditions.items() if k != "none"]
    return {
        "output_dir": str(out),
        "model_version": cfg["model_version"],
        "clean_auroc": conditions["none"]["auroc_all_cases"],
        "clean": conditions["none"],
        "mean_coverage_perturbed": sum(degraded) / len(degraded),
        "worst_sensitivity": min(v["sensitivity"] for v in counted.values()) if counted else None,
        "worst_specificity": min(v["specificity"] for v in counted.values()) if counted else None,
        "conditions_counted": sorted(counted),
        "cam_background_attention": max(shares) if shares else None,
        "conditions": conditions,
    }


def _floor(s: dict) -> list[str]:
    fails = []
    if s["clean"]["sensitivity"] is None or s["clean"]["sensitivity"] < CLEAN_SENSITIVITY:
        fails.append(f"clean answered sensitivity below {CLEAN_SENSITIVITY}")
    if s["worst_sensitivity"] is None or s["worst_sensitivity"] < FLOOR_SENSITIVITY:
        fails.append(f"worst answered sensitivity below {FLOOR_SENSITIVITY}")
    if s["worst_specificity"] is None or s["worst_specificity"] < FLOOR_SPECIFICITY:
        fails.append(f"worst answered specificity below {FLOOR_SPECIFICITY}")
    return fails


def compare(candidate_cfg: dict, baseline_cfg: dict, candidate_path: str, baseline_path: str) -> dict:
    c, b = round_summary(candidate_cfg), round_summary(baseline_cfg)
    checks = {
        "1_discrimination_kept": c["clean_auroc"] >= b["clean_auroc"] - AUROC_TOLERANCE,
        "2_safety_floor": not _floor(c),
        "3_usefulness": c["clean"]["coverage"] >= CLEAN_COVERAGE
                        and c["mean_coverage_perturbed"] >= b["mean_coverage_perturbed"] + COVERAGE_GAIN,
        "4_explanations": c["cam_background_attention"] is not None
                          and c["cam_background_attention"] <= max(CAM_LIMIT, (b["cam_background_attention"] or 0) + CAM_TOLERANCE),
    }
    if all(checks.values()):
        chosen, chosen_path, why = "candidate", candidate_path, "Candidate met all four pre-registered conditions."
    else:
        chosen, chosen_path = "baseline", baseline_path
        why = "Candidate failed: " + ", ".join(k for k, ok in checks.items() if not ok) + ". Baseline kept."
    chosen_summary = c if chosen == "candidate" else b
    floor_fails = _floor(chosen_summary)
    decision = {
        "decided_at": now_iso(),
        "rule": __doc__,
        "candidate": c, "baseline": b, "checks": checks,
        "chosen": chosen, "chosen_config": chosen_path, "reason": why,
        "chosen_meets_safety_floor": not floor_fails,
        "chosen_floor_failures": floor_fails,
        "needs_human_decision": bool(floor_fails),
    }
    root = D.output_dir(candidate_cfg).parent
    write_json(root / "model_selection.json", decision)
    (root / "model_selection.md").write_text(_markdown(decision))
    return decision


def _pct(v) -> str:
    return "n/a" if v is None else f"{100 * v:.1f}%"


def _markdown(d: dict) -> str:
    c, b = d["candidate"], d["baseline"]
    lines = [
        "# Malaria model selection (validation only)", "",
        f"Decided {d['decided_at']}. **Chosen: {d['chosen']}** ({d['chosen_config']}). {d['reason']}", "",
        "| Measure | Baseline (round 1) | Candidate (round 2) |", "|---|---|---|",
        f"| Clean AUROC | {b['clean_auroc']:.4f} | {c['clean_auroc']:.4f} |",
        f"| Clean coverage (answered) | {_pct(b['clean']['coverage'])} | {_pct(c['clean']['coverage'])} |",
        f"| Clean answered sensitivity | {_pct(b['clean']['sensitivity'])} | {_pct(c['clean']['sensitivity'])} |",
        f"| Clean answered specificity | {_pct(b['clean']['specificity'])} | {_pct(c['clean']['specificity'])} |",
        f"| Mean coverage, perturbed images | {_pct(b['mean_coverage_perturbed'])} | {_pct(c['mean_coverage_perturbed'])} |",
        f"| Worst answered sensitivity | {_pct(b['worst_sensitivity'])} | {_pct(c['worst_sensitivity'])} |",
        f"| Worst answered specificity | {_pct(b['worst_specificity'])} | {_pct(c['worst_specificity'])} |",
        f"| Heatmap attention on background | {_pct(b['cam_background_attention'])} | {_pct(c['cam_background_attention'])} |",
        "", "## Per condition: coverage / answered sensitivity / answered specificity", "",
        "| Condition | Baseline | Candidate |", "|---|---|---|",
    ]
    for name in c["conditions"]:
        cb, cc = b["conditions"].get(name, {}), c["conditions"][name]
        lines.append(f"| {name} | {_pct(cb.get('coverage'))} / {_pct(cb.get('sensitivity'))} / {_pct(cb.get('specificity'))} "
                     f"| {_pct(cc['coverage'])} / {_pct(cc['sensitivity'])} / {_pct(cc['specificity'])} |")
    lines += ["", "## Checks", ""] + [f"- {k}: {'pass' if v else 'FAIL'}" for k, v in d["checks"].items()]
    if d["needs_human_decision"]:
        lines += ["", "**The chosen model fails the safety floor: " + "; ".join(d["chosen_floor_failures"])
                  + ". Do not run evaluate-test; a person must decide.**"]
    return "\n".join(lines) + "\n"

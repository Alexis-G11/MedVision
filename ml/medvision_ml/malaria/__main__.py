"""Command line: python -m medvision_ml.malaria <step> --config configs/malaria.json"""
from __future__ import annotations

import argparse
import json
import logging
import sys

from . import steps
from .data import load_config


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="python -m medvision_ml.malaria", description=steps.__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("step", choices=["verify", "resize-study", "train", "fit-safety", "robustness", "cam-audit",
                                         "evaluate-test", "export", "compare"])
    parser.add_argument("--config", default="configs/malaria.json")
    parser.add_argument("--confirm", action="store_true", help="evaluate-test: confirm unsealing the test set")
    parser.add_argument("--baseline", default="configs/malaria.json", help="compare: config of the baseline round")
    parser.add_argument("--reason", help="evaluate-test: why the test set is being evaluated again")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", datefmt="%H:%M:%S")
    cfg = load_config(args.config)

    if args.step == "verify":
        result = steps.verify(cfg)
    elif args.step == "resize-study":
        result = {"figure": str(steps.resize_study(cfg))}
    elif args.step == "train":
        result = steps.train(cfg)
        result = {k: result[k] for k in ("best_epoch", "best_val_loss", "epochs_run", "best_checkpoint_sha256")}
    elif args.step == "fit-safety":
        r = steps.fit_safety(cfg)
        result = {k: r[k] for k in ("temperature", "threshold", "abstention", "ood", "quality_gate_validation_pass_rate",
                                    "validation_metrics_calibrated", "validation_ci_95")}
    elif args.step == "robustness":
        r = steps.robustness(cfg)
        result = {k: {"sensitivity": v["all_cases"]["sensitivity"], "specificity": v["all_cases"]["specificity"],
                      "auroc": v["all_cases"]["auroc"], "abstained_uncertain": v["abstained_uncertain"],
                      "abstained_ood": v["abstained_ood"], "quality_gate_rejected": v["quality_gate_rejected"],
                      "system": v["system"]} for k, v in r.items()}
    elif args.step == "cam-audit":
        result = steps.cam_audit(cfg)
    elif args.step == "evaluate-test":
        r = steps.evaluate_test(cfg, args.confirm, args.reason)
        result = {k: r[k] for k in ("n_images", "n_patients", "all_cases", "all_cases_ci_95", "abstention")}
    elif args.step == "compare":
        from .selection import compare
        d = compare(cfg, load_config(args.baseline), args.config, args.baseline)
        result = {k: d[k] for k in ("chosen", "chosen_config", "reason", "checks", "chosen_meets_safety_floor",
                                    "chosen_floor_failures")}
    else:
        result = {"exported_to": str(steps.export(cfg))}
    json.dump(result, sys.stdout, indent=2, default=str)
    print()


if __name__ == "__main__":
    main()

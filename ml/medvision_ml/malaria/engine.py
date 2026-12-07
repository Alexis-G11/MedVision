"""PyTorch plumbing: dataset, loaders, batched inference, checkpoint I/O."""
from __future__ import annotations

from pathlib import Path
from typing import Callable

import numpy as np
import torch
from PIL import Image
from torch.utils.data import DataLoader, Dataset

from ..common.backend_bridge import Preprocessing, preprocess
from .data import Record, augment, load_image
from .model import MalariaCellCNN


class CellDataset(Dataset):
    def __init__(self, records: list[Record], pre: Preprocessing, aug: dict | None = None, seed: int = 0,
                 perturb: Callable[[Image.Image], Image.Image] | None = None) -> None:
        self.records = records
        self.pre = pre
        self.aug = aug
        self.seed = seed
        self.perturb = perturb
        self.epoch = 0

    def __len__(self) -> int:
        return len(self.records)

    def __getitem__(self, i: int):
        r = self.records[i]
        image = load_image(r.path)
        if self.aug:
            # Fresh, reproducible randomness per epoch: worker seeds change every epoch (derived from the
            # loader's seeded generator); without workers we fall back to the epoch counter.
            info = torch.utils.data.get_worker_info()
            stream = int(info.seed % 2**32) if info is not None else self.epoch
            rng = np.random.default_rng((self.seed, stream, i))
            image = augment(image, rng, self.aug)
        if self.perturb is not None:
            image = self.perturb(image)
        x = preprocess(image, self.pre)[0]
        return torch.from_numpy(x), torch.tensor(float(r.label))


def make_loader(ds: Dataset, batch_size: int, shuffle: bool, workers: int, seed: int) -> DataLoader:
    g = torch.Generator()
    g.manual_seed(seed)
    # persistent_workers stays False so each epoch's workers receive new seeds (new augmentations).
    return DataLoader(ds, batch_size=batch_size, shuffle=shuffle, num_workers=workers, generator=g, drop_last=False)


@torch.inference_mode()
def predict(model: MalariaCellCNN, loader: DataLoader) -> dict[str, np.ndarray]:
    """Logits, pooled features (for OOD) and labels, in dataset order."""
    model.eval()
    logits, feats, labels = [], [], []
    for x, y in loader:
        logit, fmap = model.forward_with_features(x)
        logits.append(logit.squeeze(1).numpy())
        feats.append(fmap.mean(dim=(2, 3)).numpy())
        labels.append(y.numpy())
    return {"logits": np.concatenate(logits), "features": np.concatenate(feats), "labels": np.concatenate(labels).astype(int)}


def cam_for(model: MalariaCellCNN, x: torch.Tensor) -> np.ndarray:
    """Class activation map for the positive class, normalised to [0, 1], at feature-map resolution."""
    model.eval()
    with torch.inference_mode():
        _, fmap = model.forward_with_features(x)
    w = model.classifier.weight[0].detach()
    cam = torch.relu((w[None, :, None, None] * fmap).sum(1)).numpy()
    peak = cam.reshape(cam.shape[0], -1).max(axis=1)[:, None, None]
    return np.where(peak > 0, cam / np.maximum(peak, 1e-12), 0.0)


def save_checkpoint(path: Path, model: MalariaCellCNN, cfg: dict, norm: dict, epoch: int, metrics: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    torch.save({"model_state_dict": model.state_dict(), "model_config": cfg["model"], "norm": norm,
                "epoch": epoch, "metrics": metrics, "input_size": cfg["preprocessing"]["input_size"]}, path)


def load_checkpoint(path: Path) -> tuple[MalariaCellCNN, dict]:
    ckpt = torch.load(path, map_location="cpu", weights_only=False)
    mc = ckpt["model_config"]
    model = MalariaCellCNN(tuple(mc["widths"]), mc["dropout"])
    model.load_state_dict(ckpt["model_state_dict"])
    model.eval()
    return model, ckpt

"""MalariaCellCNN: a compact CNN designed so its explanation map is exact, not approximate.

Architecture
  4 stages of [Conv3x3 -> BatchNorm -> ReLU] x 2; the first three stages end with 2x2 max-pooling.
  The last stage keeps its spatial map (the "feature map") and is followed by
  global average pooling -> dropout -> a single linear output (one logit).

Why this design
  * Small (~1.2 M parameters): trains on a laptop CPU and is hard to overfit badly on ~19k images.
  * Ending with conv -> GAP -> linear means Grad-CAM equals Class Activation Mapping (CAM):
    the heatmap is sum_k w_k * A_k, computable from a single forward pass. That lets production use
    the lightweight ONNX runtime and still produce explanation maps.
  * One logit + BCEWithLogitsLoss: the mathematically matched pair for a two-class problem.
"""
from __future__ import annotations

import torch
from torch import nn


def conv_bn_relu(cin: int, cout: int) -> list[nn.Module]:
    return [nn.Conv2d(cin, cout, 3, padding=1, bias=False), nn.BatchNorm2d(cout), nn.ReLU(inplace=True)]


class MalariaCellCNN(nn.Module):
    def __init__(self, widths: tuple[int, ...] = (32, 64, 128, 256), dropout: float = 0.3, in_channels: int = 3) -> None:
        super().__init__()
        layers: list[nn.Module] = []
        cin = in_channels
        for i, w in enumerate(widths):
            layers += conv_bn_relu(cin, w) + conv_bn_relu(w, w)
            if i < len(widths) - 1:
                layers.append(nn.MaxPool2d(2))
            cin = w
        self.features = nn.Sequential(*layers)
        self.pool = nn.AdaptiveAvgPool2d(1)
        self.dropout = nn.Dropout(dropout)
        self.classifier = nn.Linear(cin, 1)
        for m in self.modules():
            if isinstance(m, nn.Conv2d):
                nn.init.kaiming_normal_(m.weight, mode="fan_out", nonlinearity="relu")

    def forward_with_features(self, x: torch.Tensor) -> tuple[torch.Tensor, torch.Tensor]:
        fmap = self.features(x)                      # [B, C, h, w]
        pooled = self.pool(fmap).flatten(1)          # [B, C]
        logit = self.classifier(self.dropout(pooled))  # [B, 1]
        return logit, fmap

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.forward_with_features(x)[0]


class ExportWrapper(nn.Module):
    """ONNX graph with two outputs: the logit and the final feature map (for CAM and OOD in production)."""

    def __init__(self, model: MalariaCellCNN) -> None:
        super().__init__()
        self.model = model

    def forward(self, x: torch.Tensor) -> tuple[torch.Tensor, torch.Tensor]:
        return self.model.forward_with_features(x)


def count_parameters(model: nn.Module) -> int:
    return sum(p.numel() for p in model.parameters() if p.requires_grad)

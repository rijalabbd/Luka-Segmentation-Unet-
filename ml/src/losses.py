from typing import Tuple

import torch
import torch.nn as nn


class DiceLoss(nn.Module):
    """Soft Dice loss computed from raw segmentation logits."""

    def __init__(self, smooth: float = 1e-5):
        super().__init__()
        self.smooth = smooth

    def forward(self, logits: torch.Tensor, targets: torch.Tensor) -> torch.Tensor:
        probs = torch.sigmoid(logits).contiguous().view(-1)
        targets_flat = targets.contiguous().view(-1)
        intersection = (probs * targets_flat).sum()
        dice = (2.0 * intersection + self.smooth) / (
            probs.sum() + targets_flat.sum() + self.smooth
        )
        return 1.0 - dice


class BCEDiceLoss(nn.Module):
    """Combined BCEWithLogitsLoss and Soft DiceLoss returning (total, bce, dice)."""

    def __init__(
        self, bce_weight: float = 1.0, dice_weight: float = 1.0, smooth: float = 1e-5
    ):
        super().__init__()
        self.bce = nn.BCEWithLogitsLoss()
        self.dice = DiceLoss(smooth=smooth)
        self.bce_weight = bce_weight
        self.dice_weight = dice_weight

    def forward(
        self, logits: torch.Tensor, targets: torch.Tensor
    ) -> Tuple[torch.Tensor, torch.Tensor, torch.Tensor]:
        bce_val = self.bce(logits, targets)
        dice_val = self.dice(logits, targets)
        total_val = self.bce_weight * bce_val + self.dice_weight * dice_val
        return total_val, bce_val, dice_val

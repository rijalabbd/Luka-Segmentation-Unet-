from pathlib import Path
import sys

import torch
import torch.nn as nn
import torch.nn.functional as F
import torchvision.models as tv_models
from torchvision.models import ResNeXt50_32X4D_Weights

try:
    from unet_model import DecoderBlock, ResNet34UNet
except ImportError:
    repo_root = Path(__file__).resolve().parents[2]
    if str(repo_root) not in sys.path:
        sys.path.insert(0, str(repo_root))
    from backend.app.services.unet_model import DecoderBlock, ResNet34UNet


class DoubleConv(nn.Module):
    """(Conv2D -> BatchNorm -> ReLU) * 2"""

    def __init__(self, in_channels: int, out_channels: int):
        super().__init__()
        self.net = nn.Sequential(
            nn.Conv2d(in_channels, out_channels, kernel_size=3, padding=1, bias=False),
            nn.BatchNorm2d(out_channels),
            nn.ReLU(inplace=True),
            nn.Conv2d(out_channels, out_channels, kernel_size=3, padding=1, bias=False),
            nn.BatchNorm2d(out_channels),
            nn.ReLU(inplace=True),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.net(x)


class DownBlock(nn.Module):
    """Downscaling with MaxPool then DoubleConv"""

    def __init__(self, in_channels: int, out_channels: int):
        super().__init__()
        self.net = nn.Sequential(nn.MaxPool2d(2), DoubleConv(in_channels, out_channels))

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.net(x)


class UpBlock(nn.Module):
    """Upscaling with ConvTranspose2d followed by DoubleConv with skip connection"""

    def __init__(self, in_channels: int, out_channels: int):
        super().__init__()
        self.up = nn.ConvTranspose2d(
            in_channels, in_channels // 2, kernel_size=2, stride=2
        )
        self.conv = DoubleConv(in_channels, out_channels)

    def forward(self, x1: torch.Tensor, x2: torch.Tensor) -> torch.Tensor:
        x1 = self.up(x1)
        diff_y = x2.size(2) - x1.size(2)
        diff_x = x2.size(3) - x1.size(3)
        if diff_y != 0 or diff_x != 0:
            x1 = F.pad(
                x1,
                [diff_x // 2, diff_x - diff_x // 2, diff_y // 2, diff_y - diff_y // 2],
            )
        return self.conv(torch.cat([x2, x1], dim=1))


class LightweightUNet(nn.Module):
    """Standard U-Net (base_channels=32, 7.76M parameters) from Exp 1."""

    def __init__(
        self, in_channels: int = 3, out_channels: int = 1, base_channels: int = 32
    ):
        super().__init__()
        b = base_channels
        self.inc = DoubleConv(in_channels, b)
        self.down1 = DownBlock(b, b * 2)
        self.down2 = DownBlock(b * 2, b * 4)
        self.down3 = DownBlock(b * 4, b * 8)
        self.down4 = DownBlock(b * 8, b * 16)

        self.up1 = UpBlock(b * 16, b * 8)
        self.up2 = UpBlock(b * 8, b * 4)
        self.up3 = UpBlock(b * 4, b * 2)
        self.up4 = UpBlock(b * 2, b)
        self.outc = nn.Conv2d(b, out_channels, kernel_size=1)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        x1 = self.inc(x)
        x2 = self.down1(x1)
        x3 = self.down2(x2)
        x4 = self.down3(x3)
        x5 = self.down4(x4)
        x = self.up1(x5, x4)
        x = self.up2(x, x3)
        x = self.up3(x, x2)
        x = self.up4(x, x1)
        return self.outc(x)


class ResNeXt50UNet(nn.Module):
    """U-Net with ResNeXt-50 (32x4d) encoder producing raw binary logits (1, 256, 256)."""

    def __init__(self, in_channels: int = 3, out_channels: int = 1, pretrained: bool = False):
        super().__init__()
        weights = ResNeXt50_32X4D_Weights.DEFAULT if pretrained else None
        self.encoder = tv_models.resnext50_32x4d(weights=weights)

        self.enc0 = nn.Sequential(self.encoder.conv1, self.encoder.bn1, self.encoder.relu)
        self.maxpool = self.encoder.maxpool
        self.enc1 = self.encoder.layer1
        self.enc2 = self.encoder.layer2
        self.enc3 = self.encoder.layer3
        self.enc4 = self.encoder.layer4

        self.dec4 = DecoderBlock(in_channels=2048, skip_channels=1024, out_channels=512)
        self.dec3 = DecoderBlock(in_channels=512, skip_channels=512, out_channels=256)
        self.dec2 = DecoderBlock(in_channels=256, skip_channels=256, out_channels=128)
        self.dec1 = DecoderBlock(in_channels=128, skip_channels=64, out_channels=64)

        self.final_up = nn.ConvTranspose2d(64, 32, kernel_size=2, stride=2)
        self.final_conv = nn.Sequential(
            nn.Conv2d(32, 32, kernel_size=3, padding=1, bias=False),
            nn.BatchNorm2d(32),
            nn.ReLU(inplace=True),
        )
        self.outc = nn.Conv2d(32, out_channels, kernel_size=1)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        s0 = self.enc0(x)
        mp = self.maxpool(s0)
        s1 = self.enc1(mp)
        s2 = self.enc2(s1)
        s3 = self.enc3(s2)
        b = self.enc4(s3)

        d4 = self.dec4(b, s3)
        d3 = self.dec3(d4, s2)
        d2 = self.dec2(d3, s1)
        d1 = self.dec1(d2, s0)

        f = self.final_up(d1)
        f = self.final_conv(f)
        return self.outc(f)


def build_model(arch: str) -> nn.Module:
    if arch == "unet_scratch":
        return LightweightUNet(in_channels=3, out_channels=1, base_channels=32)
    if arch == "resnet34_random":
        return ResNet34UNet(in_channels=3, out_channels=1, pretrained=False)
    if arch == "resnet34_pretrained":
        return ResNet34UNet(in_channels=3, out_channels=1, pretrained=True)
    if arch == "resnext50_random":
        return ResNeXt50UNet(in_channels=3, out_channels=1, pretrained=False)
    if arch == "resnext50_pretrained":
        return ResNeXt50UNet(in_channels=3, out_channels=1, pretrained=True)
    raise ValueError(f"Unsupported architecture: {arch}")


def count_parameters(model: nn.Module) -> int:
    return sum(p.numel() for p in model.parameters())

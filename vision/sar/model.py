"""CPU inference for Selim Seferbekov's xView3 ResNet-34 checkpoint.

Architecture adapted from zoo/unet.py at 558c15a979f889851b86a797518268944866e820
in https://github.com/selimsef/xview3_solution (Apache-2.0, see LICENSE).
This implementation uses one checkpoint, omits training methods and emits
only the two maps needed for vessel detection.
"""

import hashlib
from pathlib import Path

import numpy as np
import timm
import torch
from numpy._core.multiarray import scalar
from torch import nn

CHECKPOINT_URL = (
    "https://github.com/selimsef/xview3_solution/releases/download/weights/"
    "val_only_TimmUnet_resnet34_77_xview"
)
CHECKPOINT_SHA256 = "e8996b174d0e8f352a6e4a9f7bf84f3cf5dbcb418498b4cead403aa687b8fda8"


class DecoderStage(nn.Module):
    def __init__(self, in_channels, out_channels, final=False):
        super().__init__()
        layers = [
            nn.Upsample(scale_factor=2),
            nn.Conv2d(in_channels, out_channels, 3, padding=1),
            nn.SiLU(),
        ]
        if final:
            layers.append(nn.Conv2d(out_channels, 1, 1))
        self.layer = nn.Sequential(*layers)

    def forward(self, features):
        return self.layer(features)


class Bottleneck(nn.Module):
    def __init__(self, in_channels, out_channels):
        super().__init__()
        self.seq = nn.Sequential(nn.Conv2d(in_channels, out_channels, 3, padding=1), nn.SiLU())

    def forward(self, decoded, skip):
        return self.seq(torch.cat((decoded, skip), dim=1))


class XView3ResNet34(nn.Module):
    def __init__(self):
        super().__init__()
        self.encoder = timm.create_model("resnet34", features_only=True, in_chans=2, pretrained=False)
        self.decoder_stages = nn.ModuleList(
            DecoderStage(source, target) for source, target in ((96, 48), (176, 96), (192, 176), (512, 192))
        )
        self.bottlenecks = nn.ModuleList(
            Bottleneck(source, target) for source, target in ((448, 192), (304, 176), (160, 96), (112, 48))
        )
        self.center_mask = DecoderStage(48, 32, final=True)
        self.vessel_mask = DecoderStage(48, 32, final=True)

    def forward(self, channels):
        *skips, features = self.encoder(channels)
        for decoder, bottleneck, skip in zip(reversed(self.decoder_stages), self.bottlenecks, reversed(skips)):
            features = bottleneck(decoder(features), skip)
        return self.center_mask(features)[0, 0], self.vessel_mask(features)[0, 0].sigmoid()


def load_checkpoint(path: Path):
    if not path.is_file():
        raise ValueError(f"Checkpoint missing. Download {CHECKPOINT_URL} to {path}")
    with path.open("rb") as file:
        if hashlib.file_digest(file, "sha256").hexdigest() != CHECKPOINT_SHA256:
            raise ValueError("Checkpoint SHA-256 does not match the pinned xView3 release")
        file.seek(0)
        # The release includes a NumPy float64 validation metric alongside the state dict.
        metric_types = [(scalar, "numpy.core.multiarray.scalar"), np.dtype, np.dtypes.Float64DType]
        with torch.serialization.safe_globals(metric_types):
            checkpoint = torch.load(file, map_location="cpu", weights_only=True)
    model = XView3ResNet34()
    state = {key.removeprefix("module."): value for key, value in checkpoint["state_dict"].items()}
    # This crop prototype uses only the center and vessel heads.
    unused_heads = ("object_mask.", "conf_mask.", "fishing_mask.", "length_mask.")
    model.load_state_dict({key: value for key, value in state.items() if not key.startswith(unused_heads)})
    return model.eval()

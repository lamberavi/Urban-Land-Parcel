"""
PyTorch U-Net Segmentation Model Architecture for Urban Cadastral Feature Extraction
Supports building footprint segmentation, road extraction, and land-use segmentation.
"""
try:
    import torch
    import torch.nn as nn
    HAS_TORCH = True
except ImportError:
    HAS_TORCH = False

if HAS_TORCH:
    class DoubleConv(nn.Module):
        def __init__(self, in_channels, out_channels):
            super().__init__()
            self.net = nn.Sequential(
                nn.Conv2d(in_channels, out_channels, kernel_size=3, padding=1, bias=False),
                nn.BatchNorm2d(out_channels),
                nn.ReLU(inplace=True),
                nn.Conv2d(out_channels, out_channels, kernel_size=3, padding=1, bias=False),
                nn.BatchNorm2d(out_channels),
                nn.ReLU(inplace=True),
            )

        def forward(self, x):
            return self.net(x)

    class UNet(nn.Module):
        """
        Lightweight U-Net architecture for fast drone tile segmentation on CPU or GPU.
        """
        def __init__(self, in_channels=3, num_classes=1, features=[32, 64, 128, 256]):
            super().__init__()
            self.downs = nn.ModuleList()
            self.ups = nn.ModuleList()
            self.pool = nn.MaxPool2d(kernel_size=2, stride=2)

            # Down part of UNet
            curr_in = in_channels
            for feature in features:
                self.downs.append(DoubleConv(curr_in, feature))
                curr_in = feature

            # Bottleneck
            self.bottleneck = DoubleConv(features[-1], features[-1] * 2)

            # Up part of UNet
            for feature in reversed(features):
                self.ups.append(
                    nn.ConvTranspose2d(feature * 2, feature, kernel_size=2, stride=2)
                )
                self.ups.append(DoubleConv(feature * 2, feature))

            self.final_conv = nn.Conv2d(features[0], num_classes, kernel_size=1)

        def forward(self, x):
            skip_connections = []
            for down in self.downs:
                x = down(x)
                skip_connections.append(x)
                x = self.pool(x)

            x = self.bottleneck(x)
            skip_connections = skip_connections[::-1]

            for idx in range(0, len(self.ups), 2):
                x = self.ups[idx](x)
                skip = skip_connections[idx // 2]
                if x.shape != skip.shape:
                    x = nn.functional.interpolate(x, size=skip.shape[2:])
                concat_skip = torch.cat((skip, x), dim=1)
                x = self.ups[idx + 1](concat_skip)

            return self.final_conv(x)
else:
    class UNet:
        def __init__(self, *args, **kwargs):
            pass


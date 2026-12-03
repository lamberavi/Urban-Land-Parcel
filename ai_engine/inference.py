import os
import logging
from django.conf import settings

logger = logging.getLogger(__name__)

# Configurable Model Weight Paths
WEIGHTS_DIR = os.path.join(settings.BASE_DIR, 'ai_engine', 'models', 'weights')
BUILDING_MODEL_PATH = os.path.join(WEIGHTS_DIR, 'building_unet_v1.pth')
ROAD_MODEL_PATH = os.path.join(WEIGHTS_DIR, 'road_unet_v1.pth')
LANDUSE_MODEL_PATH = os.path.join(WEIGHTS_DIR, 'landuse_deeplab_v1.pth')

def get_device():
    """
    Returns available PyTorch device ('cuda' or 'cpu').
    """
    try:
        import torch
        if torch.cuda.is_available():
            return torch.device('cuda')
    except ImportError:
        pass
    return 'cpu'

def load_model_weights(model, weights_path):
    """
    Attempts to load pretrained weights for a given PyTorch model.
    Returns (model, is_loaded, message)
    """
    if not os.path.exists(weights_path):
        msg = f"Model weights not found at '{weights_path}'. Feature extraction will utilize adaptive computer vision segmentation."
        logger.warning(msg)
        return model, False, msg

    try:
        import torch
        device = get_device()
        state_dict = torch.load(weights_path, map_location=device)
        model.load_state_dict(state_dict)
        model.to(device)
        model.eval()
        return model, True, f"Successfully loaded weights from {weights_path} onto {device}."
    except Exception as e:
        msg = f"Failed to load weights from {weights_path}: {e}"
        logger.error(msg)
        return model, False, msg


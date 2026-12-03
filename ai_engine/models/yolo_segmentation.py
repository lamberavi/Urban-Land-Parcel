"""
YOLO Segmentation Model Wrapper for Cadastral Feature Extraction.
Provides unified interface for Ultralytics YOLOv8-Seg or custom PyTorch segmentation heads.
"""
import os
import logging
import numpy as np

logger = logging.getLogger(__name__)

class YOLOSegmentationModel:
    """
    Wrapper for YOLOv8-segmentation inference on drone imagery.
    Falls back gracefully to native PyTorch UNet / DeepLab if ultralytics is not in environment.
    """
    def __init__(self, model_path=None, conf_threshold=0.35):
        self.conf_threshold = conf_threshold
        self.model = None
        self.use_ultralytics = False

        if model_path and os.path.exists(model_path):
            try:
                from ultralytics import YOLO
                self.model = YOLO(model_path)
                self.use_ultralytics = True
                logger.info(f"Loaded Ultralytics YOLO segmentation model from {model_path}")
            except Exception as e:
                logger.warning(f"Could not load Ultralytics YOLO model: {e}")

    def predict(self, image_np):
        """
        Runs instance segmentation on an RGB numpy image tile.
        Returns: list of dicts: {'mask': 2D np.array, 'confidence': float, 'class_id': int}
        """
        if self.use_ultralytics and self.model:
            results = self.model.predict(image_np, conf=self.conf_threshold, verbose=False)
            outputs = []
            for r in results:
                if r.masks is not None:
                    for i, mask in enumerate(r.masks.data):
                        conf = float(r.boxes.conf[i]) if r.boxes is not None else 0.8
                        cls_id = int(r.boxes.cls[i]) if r.boxes is not None else 0
                        outputs.append({
                            'mask': mask.cpu().numpy().astype(np.uint8),
                            'confidence': conf,
                            'class_id': cls_id
                        })
            return outputs
        
        # When ultralytics weights are not directly supplied, returns empty to trigger U-Net engine
        return []


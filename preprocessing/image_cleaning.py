import numpy as np
import cv2

def clean_raster_array(array, nodata_val=None):
    """
    Cleans raw raster bands: handles NoData values, NaN/Inf,
    and performs min-max radiometric normalization to 8-bit [0, 255].
    """
    cleaned = np.array(array, dtype=np.float32)
    
    # Handle NaN and Inf
    cleaned = np.nan_to_num(cleaned, nan=0.0, posinf=255.0, neginf=0.0)
    
    # Handle NoData mask
    if nodata_val is not None:
        mask = (cleaned == nodata_val)
        cleaned[mask] = 0.0

    # If already uint8
    if cleaned.max() <= 255.0 and cleaned.min() >= 0.0 and array.dtype == np.uint8:
        return cleaned.astype(np.uint8)

    # 2% - 98% percentile radiometric stretching for high-contrast drone imagery
    valid_pixels = cleaned[cleaned > 0] if np.any(cleaned > 0) else cleaned
    if valid_pixels.size > 0:
        p2 = np.percentile(valid_pixels, 2)
        p98 = np.percentile(valid_pixels, 98)
        if p98 > p2:
            cleaned = np.clip((cleaned - p2) / (p98 - p2) * 255.0, 0, 255)
        else:
            cleaned = np.clip(cleaned, 0, 255)
    else:
        cleaned = np.clip(cleaned, 0, 255)

    return cleaned.astype(np.uint8)

def enhance_drone_imagery(image_rgb):
    """
    Enhances drone imagery using CLAHE (Contrast Limited Adaptive Histogram Equalization)
    for sharper building edges, cadastral boundaries, and road definition.
    """
    if len(image_rgb.shape) == 2:
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
        return clahe.apply(image_rgb)
    elif len(image_rgb.shape) == 3 and image_rgb.shape[2] >= 3:
        # Convert to LAB color space and equalize L channel
        lab = cv2.cvtColor(image_rgb[:, :, :3], cv2.COLOR_RGB2LAB)
        l, a, b = cv2.split(lab)
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
        cl = clahe.apply(l)
        enhanced_lab = cv2.merge((cl, a, b))
        return cv2.cvtColor(enhanced_lab, cv2.COLOR_LAB2RGB)
    return image_rgb


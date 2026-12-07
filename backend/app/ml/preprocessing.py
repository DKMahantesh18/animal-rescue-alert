import io
from PIL import Image
import torch
from torchvision import transforms

def get_inference_transforms():
    """
    Returns the standard PyTorch image transformation pipeline matching training normalization.
    """
    return transforms.Compose([
        transforms.Resize((224, 224)),
        transforms.ToTensor(),
        transforms.Normalize(
            mean=[0.485, 0.456, 0.406],
            std=[0.229, 0.224, 0.225]
        )
    ])

def preprocess_image_bytes(image_bytes: bytes) -> torch.Tensor:
    """
    Reads raw image bytes, converts to RGB PIL Image, applies PyTorch transforms,
    and returns a batch tensor of shape (1, 3, 224, 224).
    """
    try:
        image = Image.open(io.BytesIO(image_bytes)).convert("RGB")
        transform = get_inference_transforms()
        tensor = transform(image)
        return tensor.unsqueeze(0)  # Add batch dimension -> (1, 3, 224, 224)
    except Exception as e:
        raise ValueError(f"Failed to preprocess image bytes for PyTorch model: {str(e)}")

# Backward compatibility helper
def load_and_preprocess_image(image_bytes: bytes):
    return preprocess_image_bytes(image_bytes)

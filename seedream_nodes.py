import base64
import io
import json
from datetime import datetime
from pathlib import Path

import httpx
import numpy as np
import torch
from PIL import Image
from nodes import SaveImage


ROOT_DIR = Path(__file__).resolve().parent
CONFIG_PATH = ROOT_DIR / "config.local.json"
DEFAULT_BASE_URL = "https://ark.cn-beijing.volces.com/api/v3"
PRO_MODEL = "doubao-seedream-5-0-pro-260628"
FLASH_MODEL = "doubao-seedream-5-0-flash-260915"
SEEDREAM_55_MODEL = "doubao-seedream-5-5-261028"
SIZE_PRESETS = ("1K", "1.5K", "2K")
NODE_CATEGORY = "ComfyUI-Seedream"


def load_config():
    if not CONFIG_PATH.exists():
        raise ValueError(
            "Missing config.local.json. Copy config.example.json to "
            "config.local.json and add your Ark API key."
        )
    try:
        data = json.loads(CONFIG_PATH.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"Unable to read config.local.json: {exc}") from exc
    api_key = str(data.get("api_key") or "").strip()
    if not api_key:
        raise ValueError("api_key is required in config.local.json.")
    if data.get("pro_model") == "doubao-seedream-5-0-260128":
        data["pro_model"] = PRO_MODEL
    if not data.get("flash_model"):
        data["flash_model"] = data.get("lite_model") or FLASH_MODEL
    if data["flash_model"] == "doubao-seedream-5-0-lite-260128":
        data["flash_model"] = FLASH_MODEL
    return data


def image_batch_to_data_urls(images, limit):
    if images is None:
        return None
    if len(images) > limit:
        raise ValueError(f"This model accepts at most {limit} reference images.")

    data_urls = []
    for image in images:
        pixels = image.detach().cpu().numpy()
        pixels = np.clip(pixels * 255.0, 0, 255).astype(np.uint8)
        pil_image = Image.fromarray(pixels).convert("RGB")
        buffer = io.BytesIO()
        pil_image.save(buffer, format="PNG")
        encoded = base64.b64encode(buffer.getvalue()).decode("ascii")
        data_urls.append(f"data:image/png;base64,{encoded}")
    return data_urls


def normalize_size(size):
    value = str(size or "").strip()
    preset = value.upper()
    if preset in SIZE_PRESETS:
        return preset

    dimensions = value.lower().split("x")
    if len(dimensions) == 2 and all(part.isdigit() and int(part) > 0 for part in dimensions):
        return f"{int(dimensions[0])}x{int(dimensions[1])}"

    raise ValueError(
        f"Unsupported size '{value}'. Seedream 5.0 Pro/Flash and 5.5 accept 1K, 1.5K, 2K, "
        "or an explicit WIDTHxHEIGHT value. Update old 3K/4K workflows to a supported size."
    )


def decode_response_images(response_data):
    tensors = []
    failures = []
    if response_data.get("error"):
        error = response_data["error"]
        failures.append(f"{error.get('code', 'Error')}: {error.get('message', '')}")
    for item in response_data.get("data") or []:
        if item.get("error"):
            error = item["error"]
            failures.append(f"{error.get('code', 'Error')}: {error.get('message', '')}")
            continue

        encoded = item.get("b64_json")
        if encoded:
            raw_image = base64.b64decode(encoded)
        elif item.get("url"):
            with httpx.Client(follow_redirects=True, timeout=120) as client:
                download = client.get(item["url"])
                download.raise_for_status()
                raw_image = download.content
        else:
            continue

        with Image.open(io.BytesIO(raw_image)) as pil_image:
            pixels = np.asarray(pil_image.convert("RGB"), dtype=np.float32) / 255.0
        tensors.append(torch.from_numpy(pixels).unsqueeze(0))

    if not tensors:
        detail = "; ".join(failures) or "The API response contained no image data."
        raise ValueError(detail)

    first_size = tensors[0].shape[1:3]
    if any(tensor.shape[1:3] != first_size for tensor in tensors[1:]):
        raise ValueError("Generated images have different sizes and cannot form one ComfyUI batch.")
    return torch.cat(tensors, dim=0)


def build_payload(
    model,
    prompt,
    size,
    output_format,
    images=None,
):
    prompt = str(prompt or "").strip()
    if not prompt:
        raise ValueError("prompt is required.")

    size = normalize_size(size)

    payload = {
        "model": model,
        "prompt": prompt,
        "size": size,
        "output_format": output_format,
        "response_format": "b64_json",
        "watermark": False,
    }
    if images:
        payload["image"] = images[0] if len(images) == 1 else images
    return payload


def request_images(payload):
    config = load_config()
    base_url = str(config.get("base_url") or DEFAULT_BASE_URL).rstrip("/")
    headers = {
        "Authorization": f"Bearer {str(config['api_key']).strip()}",
        "Content-Type": "application/json",
    }
    try:
        with httpx.Client(timeout=600, follow_redirects=True) as client:
            response = client.post(f"{base_url}/images/generations", headers=headers, json=payload)
            response.raise_for_status()
    except httpx.HTTPStatusError as exc:
        try:
            error = exc.response.json().get("error", {})
            detail = f"{error.get('code', exc.response.status_code)}: {error.get('message', exc.response.text)}"
        except (ValueError, AttributeError):
            detail = f"HTTP {exc.response.status_code}: {exc.response.text}"
        raise ValueError(f"Seedream API request failed: {detail}") from exc
    except httpx.HTTPError as exc:
        raise ValueError(f"Seedream API request failed: {exc}") from exc
    return decode_response_images(response.json())


class Seedream50ProNode:
    MODEL = PRO_MODEL
    MODEL_CONFIG_KEY = "pro_model"
    RETURN_TYPES = ("IMAGE",)
    RETURN_NAMES = ("images",)
    FUNCTION = "generate"
    CATEGORY = NODE_CATEGORY

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "prompt": ("STRING", {"multiline": True, "default": ""}),
                "size": (list(SIZE_PRESETS), {"default": "2K"}),
                "output_format": (["png", "jpeg"], {"default": "png"}),
            },
            "optional": {"image": ("IMAGE",)},
        }

    def generate(self, prompt, size, output_format, image=None):
        config = load_config()
        reference_images = image_batch_to_data_urls(image, limit=10)
        payload = build_payload(
            str(config.get(self.MODEL_CONFIG_KEY) or self.MODEL),
            prompt,
            size,
            output_format,
            images=reference_images,
        )
        payload["optimize_prompt_options"] = {"mode": "standard"}
        return (request_images(payload),)


class Seedream50FlashNode(Seedream50ProNode):
    MODEL = FLASH_MODEL
    MODEL_CONFIG_KEY = "flash_model"


class Seedream55Node(Seedream50ProNode):
    def generate(self, prompt, size, output_format, image=None):
        references = image_batch_to_data_urls(image, limit=10)
        payload = build_payload(SEEDREAM_55_MODEL, prompt, size, output_format, images=references)
        payload["background"] = "opaque"
        return (request_images(payload),)


class Seedream50LiteNode(Seedream50FlashNode):
    DEPRECATED = True
    DESCRIPTION = "Legacy Lite workflows use Seedream 5.0 Flash. Disable group generation and web search, or use the Flash node."

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "prompt": ("STRING", {"multiline": True, "default": ""}),
                "size": (list(SIZE_PRESETS), {"default": "2K"}),
                "output_format": (["png", "jpeg"], {"default": "png"}),
                "sequential_mode": (["disabled", "auto"], {"default": "disabled"}),
                "max_images": ("INT", {"default": 1, "min": 1, "max": 15, "step": 1}),
                "web_search": ("BOOLEAN", {"default": False}),
            },
            "optional": {"image": ("IMAGE",)},
        }

    def generate(
        self,
        prompt,
        size,
        output_format,
        sequential_mode,
        max_images,
        web_search,
        image=None,
    ):
        if sequential_mode != "disabled" or web_search:
            raise ValueError(
                "Seedream 5.0 Lite is no longer available; this legacy node now uses Flash. "
                "Flash supports single-image generation without web search. "
                "Set sequential_mode=disabled and web_search=false, or use the Seedream 5.0 Flash node."
            )
        return super().generate(prompt, size, output_format, image=image)


class SeedreamSaveImageNode(SaveImage):
    CATEGORY = NODE_CATEGORY

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {"images": ("IMAGE",)},
            "hidden": {"prompt": "PROMPT", "extra_pnginfo": "EXTRA_PNGINFO"},
        }

    def save_images(self, images, prompt=None, extra_pnginfo=None):
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        return super().save_images(
            images,
            filename_prefix=f"seedream_{timestamp}",
            prompt=prompt,
            extra_pnginfo=extra_pnginfo,
        )


NODE_CLASS_MAPPINGS = {
    "ComfyUI-Seedream 5.5": Seedream55Node,
    "ComfyUI-Seedream 5.0 Pro": Seedream50ProNode,
    "ComfyUI-Seedream 5.0 Flash": Seedream50FlashNode,
    "ComfyUI-Seedream 5.0 Lite": Seedream50LiteNode,
    "ComfyUI-Seedream Save Image": SeedreamSaveImageNode,
}

NODE_DISPLAY_NAME_MAPPINGS = {key: key for key in NODE_CLASS_MAPPINGS}

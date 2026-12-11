#!/usr/bin/env python3
"""Generate pastel green & white editorial assets for Aruna Psicologia via local ComfyUI API."""

import json
import os
import time
import urllib.parse
import urllib.request
from pathlib import Path

COMFY_URL = "http://127.0.0.1:8188"
OUTPUT_DIR = Path(__file__).resolve().parent.parent / "assets" / "images"

ASSETS = [
    {
        "filename": "hero-consultorio.png",
        "width": 1024,
        "height": 640,
        "seed": 4201,
        "prompt": (
            "Editorial interior photography of a serene minimalist psychology therapy room, "
            "soft morning natural sunlight streaming through sheer white linen curtains, "
            "comfortable cream boucle armchair, sage pastel green accent cushions, "
            "white ceramic vases with eucalyptus branches and indoor plants, "
            "pale oak wood floor, airy pastel sage green and pure white color palette, "
            "calm healing atmosphere, architectural digest style, ultra clean, soft shadows, photorealistic, 8k"
        ),
    },
    {
        "filename": "sobre-espaco.png",
        "width": 768,
        "height": 960,
        "seed": 4202,
        "prompt": (
            "Minimalist calm lifestyle still life photography in a bright psychology studio, "
            "a ceramic cup of herbal tea, a linen-bound journal and wooden pen on a light oak side table, "
            "soft sage green eucalyptus leaves in a matte white vase, gentle dappled morning sunlight on a "
            "pale pastel green wall, peaceful welcoming therapeutic mood, soft focus background, editorial photography"
        ),
    },
    {
        "filename": "terapia-online.png",
        "width": 896,
        "height": 640,
        "seed": 4203,
        "prompt": (
            "Bright serene home corner set up for comfortable online therapy session, "
            "sleek laptop on a clean light wood desk next to a ceramic mug and small potted sage plant, "
            "soft white and pastel mint green interior, natural daylight from window, "
            "calm peaceful atmosphere, minimalist Scandinavian aesthetic, editorial photography, soft shadows"
        ),
    },
    {
        "filename": "textura-botanica.png",
        "width": 768,
        "height": 768,
        "seed": 4204,
        "prompt": (
            "Minimalist delicate botanical watercolor illustration of soft eucalyptus and olive leaves "
            "in very pale pastel sage green and mint tones on a pure clean white background, "
            "airy negative space, fine art stationery aesthetic, gentle organic brushstrokes, no text"
        ),
    },
]


def build_workflow(prompt: str, width: int, height: int, seed: int, prefix: str) -> dict:
    return {
        "1": {
            "class_type": "UNETLoader",
            "inputs": {
                "unet_name": "z_image_turbo_fp8_e4m3fn.safetensors",
                "weight_dtype": "fp8_e4m3fn",
            },
        },
        "2": {
            "class_type": "CLIPLoader",
            "inputs": {
                "clip_name": "qwen_3_4b_fp8_mixed.safetensors",
                "type": "lumina2",
            },
        },
        "3": {
            "class_type": "VAELoader",
            "inputs": {
                "vae_name": "ae.safetensors",
            },
        },
        "4": {
            "class_type": "CLIPTextEncode",
            "inputs": {
                "text": prompt,
                "clip": ["2", 0],
            },
        },
        "5": {
            "class_type": "CLIPTextEncode",
            "inputs": {
                "text": "text, watermark, logo, dark moody, cluttered, harsh contrast, blurry, distorted, people, faces",
                "clip": ["2", 0],
            },
        },
        "6": {
            "class_type": "EmptySD3LatentImage",
            "inputs": {
                "width": width,
                "height": height,
                "batch_size": 1,
            },
        },
        "7": {
            "class_type": "KSampler",
            "inputs": {
                "seed": seed,
                "steps": 8,
                "cfg": 1.0,
                "sampler_name": "euler",
                "scheduler": "simple",
                "denoise": 1.0,
                "model": ["1", 0],
                "positive": ["4", 0],
                "negative": ["5", 0],
                "latent_image": ["6", 0],
            },
        },
        "8": {
            "class_type": "VAEDecode",
            "inputs": {
                "samples": ["7", 0],
                "vae": ["3", 0],
            },
        },
        "9": {
            "class_type": "SaveImage",
            "inputs": {
                "filename_prefix": prefix,
                "images": ["8", 0],
            },
        },
    }


def post_json(url: str, data: dict) -> dict:
    req = urllib.request.Request(
        url,
        data=json.dumps(data).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def get_json(url: str) -> dict:
    with urllib.request.urlopen(url, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def generate_asset(asset: dict) -> None:
    prefix = f"aruna_{asset['filename'].replace('.png', '')}"
    workflow = build_workflow(
        prompt=asset["prompt"],
        width=asset["width"],
        height=asset["height"],
        seed=asset["seed"],
        prefix=prefix,
    )
    print(f"Queueing {asset['filename']} ({asset['width']}x{asset['height']})...")
    res = post_json(f"{COMFY_URL}/prompt", {"prompt": workflow})
    prompt_id = res["prompt_id"]

    while True:
        history = get_json(f"{COMFY_URL}/history/{prompt_id}")
        if prompt_id in history:
            status = history[prompt_id].get("status", {})
            if status.get("status_str") == "error":
                raise RuntimeError(f"ComfyUI execution error for {asset['filename']}: {status}")
            outputs = history[prompt_id].get("outputs", {})
            if "9" in outputs and outputs["9"].get("images"):
                img_info = outputs["9"]["images"][0]
                params = urllib.parse.urlencode(
                    {
                        "filename": img_info["filename"],
                        "subfolder": img_info.get("subfolder", ""),
                        "type": img_info.get("type", "output"),
                    }
                )
                img_url = f"{COMFY_URL}/view?{params}"
                dest = OUTPUT_DIR / asset["filename"]
                urllib.request.urlretrieve(img_url, dest)
                size_kb = os.path.getsize(dest) / 1024
                print(f"  Saved {dest} ({size_kb:.1f} KB)")
                return
        time.sleep(1.0)


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    for asset in ASSETS:
        generate_asset(asset)
    print("All assets generated successfully.")


if __name__ == "__main__":
    main()

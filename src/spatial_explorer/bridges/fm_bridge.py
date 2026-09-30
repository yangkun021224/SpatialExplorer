"""Foundation Model (FM) bridge for Phase 0 H&E pathology models.

All 10 FMs load from local weights in `tools/<FM>/` — no HF hub network.
Each loader returns a dict:
    {"status": "ok", "model": <nn.Module>, "device": "cuda|cpu",
     "dtype": torch.dtype, "embed_dim": int, "note": str}
or
    {"status": "fail", "error": "<msg>", "model": None}

Never raises. Follows the SpatialExplorer Phase 4 "never raises" contract.

Usage:
    from spatial_explorer.bridges.fm_bridge import load_uni2h
    r = load_uni2h(device="cuda", dtype="fp16")
    if r["status"] == "ok":
        model = r["model"]
        # forward pass on a (N, 3, 224, 224) fp16 tensor
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any

FM_WEIGHTS_DIR = Path(os.environ.get(
    "SPATIAL_EXPLORER_FM_DIR",
    str(Path(__file__).resolve().parents[3] / "tools"),   # <repo>/tools
))

# Disable HF hub network by default (weights are local)
os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")


def _ok(model, **kw) -> dict[str, Any]:
    return {"status": "ok", "model": model, **kw}


def _fail(e: Exception | str, stage: str = "") -> dict[str, Any]:
    if isinstance(e, Exception):
        msg = f"{type(e).__name__}: {str(e)[:250]}"
    else:
        msg = str(e)[:300]
    return {"status": "fail", "error": f"[{stage}] {msg}" if stage else msg,
            "model": None}


def _torch_device_dtype(device: str, dtype: str):
    import torch
    if device == "cuda" and not torch.cuda.is_available():
        device = "cpu"
    if dtype == "fp16":
        t = torch.float16 if device == "cuda" else torch.float32
    elif dtype == "bf16":
        t = torch.bfloat16 if device == "cuda" else torch.float32
    else:
        t = torch.float32
    return device, t


# ─────────────────────────────────────────────────────────────────
# 1) UNI2-h — ViT-G/14 via timm, custom patch/depth
# ─────────────────────────────────────────────────────────────────
def load_uni2h(device: str = "cuda", dtype: str = "fp16") -> dict[str, Any]:
    try:
        import timm, torch
        dev, t = _torch_device_dtype(device, dtype)
        kwargs = dict(
            img_size=224, patch_size=14, depth=24, num_heads=24,
            init_values=1e-5, embed_dim=1536, mlp_ratio=2.66667 * 2,
            num_classes=0, no_embed_class=True,
            mlp_layer=timm.layers.SwiGLUPacked, act_layer=torch.nn.SiLU,
            reg_tokens=8, dynamic_img_size=True,
        )
        model = timm.create_model("vit_giant_patch14_224", pretrained=False, **kwargs)
        sd = torch.load(
            FM_WEIGHTS_DIR / "UNI2-h" / "pytorch_model.bin",
            map_location="cpu",
        )
        model.load_state_dict(sd, strict=True)
        model = model.eval().to(t).to(dev)
        return _ok(model, device=dev, dtype=t, embed_dim=1536,
                   note="UNI2-h ViT-G/14 via timm (MahmoodLab)")
    except Exception as e:
        return _fail(e, "uni2h")


# ─────────────────────────────────────────────────────────────────
# 2) Virchow2 — ViT-H/14 + 4 reg tokens via timm
# ─────────────────────────────────────────────────────────────────
def load_virchow2(device: str = "cuda", dtype: str = "fp16") -> dict[str, Any]:
    try:
        import timm, torch
        from timm.layers import SwiGLUPacked
        dev, t = _torch_device_dtype(device, dtype)
        model = timm.create_model(
            "vit_huge_patch14_224",
            pretrained=False,
            img_size=224, init_values=1e-5, num_classes=0,
            reg_tokens=4, mlp_ratio=5.3375, global_pool="",
            dynamic_img_size=True,
            mlp_layer=SwiGLUPacked, act_layer=torch.nn.SiLU,
        )
        try:
            from safetensors.torch import load_file
            sd = load_file(str(FM_WEIGHTS_DIR / "Virchow2" / "model.safetensors"))
        except Exception:
            sd = torch.load(
                FM_WEIGHTS_DIR / "Virchow2" / "pytorch_model.bin",
                map_location="cpu",
            )
        model.load_state_dict(sd, strict=True)
        model = model.eval().to(t).to(dev)
        return _ok(model, device=dev, dtype=t, embed_dim=1280,
                   note="Virchow2 ViT-H/14 (Paige AI)")
    except Exception as e:
        return _fail(e, "virchow2")


# ─────────────────────────────────────────────────────────────────
# 3) Hibou-L — DINOv2 + registers via HF Transformers
# ─────────────────────────────────────────────────────────────────
def load_hibou_l(device: str = "cuda", dtype: str = "fp16") -> dict[str, Any]:
    try:
        import torch
        from transformers import AutoModel, AutoImageProcessor
        dev, t = _torch_device_dtype(device, dtype)
        path = str(FM_WEIGHTS_DIR / "Hibou-L")
        processor = AutoImageProcessor.from_pretrained(path, trust_remote_code=True)
        model = AutoModel.from_pretrained(path, trust_remote_code=True).eval().to(t).to(dev)
        return _ok(model, device=dev, dtype=t, embed_dim=1024,
                   processor=processor, note="Hibou-L DINOv2-L + registers (HistAI)")
    except Exception as e:
        return _fail(e, "hibou_l")


# ─────────────────────────────────────────────────────────────────
# 4) H-Optimus-0 — ViT-Giant DINOv2 via timm
# ─────────────────────────────────────────────────────────────────
def load_h_optimus_0(device: str = "cuda", dtype: str = "fp16") -> dict[str, Any]:
    try:
        import timm, torch
        dev, t = _torch_device_dtype(device, dtype)
        model = timm.create_model(
            "vit_giant_patch14_reg4_dinov2",
            pretrained=False, num_classes=0, img_size=224,
        )
        sd = torch.load(
            FM_WEIGHTS_DIR / "H-optimus-0" / "pytorch_model.bin",
            map_location="cpu",
        )
        model.load_state_dict(sd, strict=False)
        model = model.eval().to(t).to(dev)
        return _ok(model, device=dev, dtype=t, embed_dim=1536,
                   note="H-Optimus-0 ViT-Giant (Bioptimus)")
    except Exception as e:
        return _fail(e, "h_optimus_0")


# ─────────────────────────────────────────────────────────────────
# 5) PLIP — CLIP ViT-L/14 via HF CLIPModel
# ─────────────────────────────────────────────────────────────────
def load_plip(device: str = "cuda", dtype: str = "fp16") -> dict[str, Any]:
    try:
        import torch
        from transformers import CLIPModel, CLIPProcessor
        dev, t = _torch_device_dtype(device, dtype)
        path = str(FM_WEIGHTS_DIR / "PLIP")
        model = CLIPModel.from_pretrained(path).eval().to(t).to(dev)
        processor = CLIPProcessor.from_pretrained(path)
        return _ok(model, device=dev, dtype=t, embed_dim=512,
                   processor=processor, note="PLIP CLIP ViT-L/14 (Lu et al.)")
    except Exception as e:
        return _fail(e, "plip")


# ─────────────────────────────────────────────────────────────────
# 6) QuiltNet-B-16 — open_clip CLIP ViT-B/16
# ─────────────────────────────────────────────────────────────────
def load_quiltnet_b16(device: str = "cuda", dtype: str = "fp16") -> dict[str, Any]:
    try:
        import open_clip, torch
        dev, t = _torch_device_dtype(device, dtype)
        weights_path = str(FM_WEIGHTS_DIR / "QuiltNet-B-16" / "open_clip_pytorch_model.bin")
        model, _, preprocess = open_clip.create_model_and_transforms(
            "ViT-B-16", pretrained=weights_path,
        )
        tokenizer = open_clip.get_tokenizer("ViT-B-16")
        model = model.eval().to(t).to(dev)
        return _ok(model, device=dev, dtype=t, embed_dim=512,
                   preprocess=preprocess, tokenizer=tokenizer,
                   note="QuiltNet-B-16 CLIP ViT-B/16 (Ikezogwo et al.)")
    except Exception as e:
        return _fail(e, "quiltnet_b16")


# ─────────────────────────────────────────────────────────────────
# 7) CONCH v1.5 — vision tower (used standalone or by TITAN)
# ─────────────────────────────────────────────────────────────────
def load_conch_v1_5(device: str = "cuda", dtype: str = "fp16") -> dict[str, Any]:
    try:
        import sys, torch
        dev, t = _torch_device_dtype(device, dtype)
        titan_path = str(FM_WEIGHTS_DIR / "TITAN")
        if titan_path not in sys.path:
            sys.path.insert(0, titan_path)

        try:
            from conch_v1_5 import build_conch_v1_5  # provided by TITAN repo
        except ImportError as e:
            return _fail(
                f"conch_v1_5 module not importable from TITAN/: {e}. "
                f"Verify TITAN/conch_v1_5.py is present.",
                "conch_v1_5",
            )
        model = build_conch_v1_5()
        sd = torch.load(
            FM_WEIGHTS_DIR / "Conchv1_5" / "pytorch_model_vision.bin",
            map_location="cpu",
        )
        model.load_state_dict(sd, strict=False)
        model = model.eval().to(t).to(dev)
        return _ok(model, device=dev, dtype=t,
                   note="CONCH v1.5 vision tower (MahmoodLab)")
    except Exception as e:
        return _fail(e, "conch_v1_5")


# ─────────────────────────────────────────────────────────────────
# 8) TITAN — whole-slide encoder via HF AutoModel
# ─────────────────────────────────────────────────────────────────
def load_titan(device: str = "cuda", dtype: str = "fp16") -> dict[str, Any]:
    try:
        import torch
        from transformers import AutoModel
        dev, t = _torch_device_dtype(device, dtype)
        path = str(FM_WEIGHTS_DIR / "TITAN")
        titan = AutoModel.from_pretrained(path, trust_remote_code=True).eval().to(t).to(dev)
        return _ok(titan, device=dev, dtype=t,
                   note="TITAN slide encoder (MahmoodLab, Nat Medicine 2025)")
    except Exception as e:
        return _fail(e, "titan")


# ─────────────────────────────────────────────────────────────────
# 9) Loki — OmiCLIP multimodal (spatial omics + H&E)
# ─────────────────────────────────────────────────────────────────
def load_loki(device: str = "cuda", dtype: str = "fp16") -> dict[str, Any]:
    try:
        import sys, torch
        dev, t = _torch_device_dtype(device, dtype)
        loki_src = FM_WEIGHTS_DIR / "Loki" / "src"
        if str(loki_src) not in sys.path:
            sys.path.insert(0, str(loki_src))
        ckpt = torch.load(
            FM_WEIGHTS_DIR / "Loki" / "checkpoint.pt",
            map_location="cpu",
        )
        # Loki is a 5-function platform; we return the checkpoint dict for downstream use
        return _ok(None, device=dev, dtype=t, checkpoint=ckpt,
                   note="Loki OmiCLIP platform checkpoint (Weill Cornell)")
    except Exception as e:
        return _fail(e, "loki")


# ─────────────────────────────────────────────────────────────────
# 10) LazySlide — WSI analysis framework (pip package, no local weights)
# ─────────────────────────────────────────────────────────────────
def load_lazyslide() -> dict[str, Any]:
    try:
        import lazyslide as ls
        return _ok(ls, device="n/a", dtype="n/a",
                   note=f"LazySlide WSI framework v{getattr(ls, '__version__', '?')}")
    except Exception as e:
        return _fail(e, "lazyslide")


# ─────────────────────────────────────────────────────────────────
# Registry for tools.json entries
# ─────────────────────────────────────────────────────────────────
FM_LOADERS = {
    "fm_uni2h":        load_uni2h,
    "fm_virchow2":     load_virchow2,
    "fm_hibou_l":      load_hibou_l,
    "fm_h_optimus_0":  load_h_optimus_0,
    "fm_plip":         load_plip,
    "fm_quiltnet_b16": load_quiltnet_b16,
    "fm_conch_v1_5":   load_conch_v1_5,
    "fm_titan":        load_titan,
    "fm_loki":         load_loki,
    "fm_lazyslide":    load_lazyslide,
}

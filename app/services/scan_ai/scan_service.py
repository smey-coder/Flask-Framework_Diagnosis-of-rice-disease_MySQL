"""
ScanAI service: ONNX inference សម្រាប់រូបភាពស្លឹកស្រូវ
ទីតាំង: app/services/scan_ai/scan_service.py
"""
import io
import os
import re
import json
import time
import logging
import threading
import unicodedata
import onnxruntime as ort

import numpy as np
from PIL import Image, ImageOps, UnidentifiedImageError

from app.services.scan_ai import knowledge as kb

log = logging.getLogger("scan_ai")

# ---------------------------------------------------------------- paths
BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
MODEL_DIR = os.path.join(BASE_DIR, "ai_models")
MODEL_PATH = os.path.join(MODEL_DIR, "rice_disease_model.onnx")
CLASS_NAMES_PATH = os.path.join(MODEL_DIR, "class_names.json")

# ---------------------------------------------------------------- settings
MIN_CONFIDENCE = 0.60          # ក្រោមនេះ = "មិនច្បាស់"
SIMILAR_MIN_PROB = 0.05        # ជំងឺស្រដៀង: យកតែ >= 5%
ALLOWED_MODES = ("fast", "balanced", "accurate")
DEFAULT_MODE = "balanced"
MAX_FILES = 5                  # ចំនួនរូបអតិបរមាក្នុងមួយ request
MAX_PIXELS = 40_000_000        # បដិសេធរូបធំខុសធម្មតា (ការពារ memory)
MAX_SIDE = 2048                # បង្រួមរូបធំមុនដំណើរការ TTA
RETRY_AFTER_SEC = 30           # សាកល្បងផ្ទុកម្តងទៀត បើបរាជ័យ
SHOW_ERROR_DETAIL = os.environ.get("SCAN_AI_DEBUG") == "1"
INTRA_THREADS = int(os.environ.get("SCAN_AI_THREADS", "0") or 0)  # 0 = លំនាំដើម

RESAMPLE = getattr(Image, "Resampling", Image).BILINEAR

PUBLIC_LOAD_ERROR = "ប្រព័ន្ធ AI មិនទាន់អាចដំណើរការបាន សូមទាក់ទងអ្នកគ្រប់គ្រង"
PUBLIC_BUSY = "ប្រព័ន្ធ AI កំពុងត្រៀមខ្លួន សូមរង់ចាំបន្តិចហើយសាកល្បងម្តងទៀត"

# ---------------------------------------------------------------- state
_lock = threading.Lock()
_started = False
_ready = False
_error = None
_last_try = 0.0
_device = "CPU (ONNX)"
_session = None
_input_name = None
_class_names = []
_img_size = 224
_unmapped = 0


class ImageInputError(Exception):
    """កំហុសដែលមានសារសុវត្ថិភាព អាចបង្ហាញដល់អ្នកប្រើ។"""


# ---------------------------------------------------------------- helpers
def _norm(s) -> str:
    return unicodedata.normalize("NFC", str(s or ""))


def _clean_label(raw_label: str) -> str:
    """'01_ជំងឺប្លាស - Rice Blas' -> 'ជំងឺប្លាស - Rice Blas'"""
    s = _norm(raw_label)
    s = re.sub(r"^\d+[_\-\s]*", "", s)
    s = s.replace("_", " ")
    return re.sub(r"\s+", " ", s).strip(" -")


def _lookup_knowledge(raw_label: str):
    raw = _norm(raw_label)
    key = kb.folder_to_key(raw)
    item = kb.KNOW.get(key) if key else None
    if item:
        return {
            "key": key,
            "name": item["name"],
            "agent": item.get("agent", ""),
            "sym": list(item.get("sym", [])),
            "is_healthy": bool(item.get("is_healthy")),
        }
    return {"key": None, "name": _clean_label(raw),
            "agent": "", "sym": [], "is_healthy": False}


# ---------------------------------------------------------------- model loading
def _load_worker():
    global _ready, _error, _session, _input_name, _class_names, _img_size, _unmapped
    try:
        if not os.path.exists(MODEL_PATH):
            raise FileNotFoundError(f"រកមិនឃើញ Model: {MODEL_PATH}")
        if not os.path.exists(CLASS_NAMES_PATH):
            raise FileNotFoundError(f"រកមិនឃើញ class_names.json ក្នុង {MODEL_DIR}")

        

        opts = ort.SessionOptions()
        if INTRA_THREADS > 0:
            opts.intra_op_num_threads = INTRA_THREADS
        session = ort.InferenceSession(
            MODEL_PATH, sess_options=opts, providers=["CPUExecutionProvider"]
        )
        inp = session.get_inputs()[0]
        shape = list(inp.shape)

        # រំពឹង NHWC: [batch, H, W, 3]
        if len(shape) != 4 or shape[3] != 3:
            raise ValueError(f"ទ្រង់ទ្រាយ input មិនត្រូវ (រំពឹង [N,H,W,3]): {shape}")
        img_size = int(shape[1]) if isinstance(shape[1], int) and shape[1] > 3 else 224

        with open(CLASS_NAMES_PATH, "r", encoding="utf-8") as f:
            cn = json.load(f)
        if isinstance(cn, dict):
            class_names = [cn[k] for k in sorted(cn, key=lambda x: int(x))]
        else:
            class_names = list(cn)
        class_names = [str(c) for c in class_names]

        # Warmup ហើយផ្ទៀងផ្ទាត់ចំនួនថ្នាក់ = ចំនួន output របស់ម៉ូដែល
        dummy = np.zeros((1, img_size, img_size, 3), dtype=np.float32)
        out = session.run(None, {inp.name: dummy})[0]
        if out.shape[-1] != len(class_names):
            raise ValueError(
                f"ម៉ូដែលមាន {out.shape[-1]} output តែ class_names មាន {len(class_names)} "
                f"(ពីរ file មិនមកពី train តែមួយ)"
            )

        unmapped = [c for c in class_names if kb.folder_to_key(_norm(c)) is None]
        for c in unmapped:
            log.warning("[ScanAI] class មិនមានក្នុង knowledge.KNOW: %s", c)

        with _lock:
            _session = session
            _input_name = inp.name
            _class_names = class_names
            _img_size = img_size
            _unmapped = len(unmapped)
            _error = None
            _ready = True
        log.info("[ScanAI] Loaded ONNX | IMG_SIZE=%s | classes=%s | unmapped=%s",
                 img_size, len(class_names), len(unmapped))
    except Exception as e:
        with _lock:
            _error = str(e)
            _ready = False
        log.exception("[ScanAI] Load error")


def start_loader():
    """ចាប់ផ្តើមផ្ទុកម៉ូដែលក្នុង thread (ម្តងតែប៉ុណ្ណោះ; សាកល្បងម្តងទៀតបើបរាជ័យយូរ)។"""
    global _started, _last_try, _error
    with _lock:
        if _started:
            retry = _error and not _ready and (time.time() - _last_try) > RETRY_AFTER_SEC
            if not retry:
                return
            _error = None
        _started = True
        _last_try = time.time()
        threading.Thread(target=_load_worker, daemon=True).start()


def get_status():
    err = None
    if _error:
        err = _error if SHOW_ERROR_DETAIL else PUBLIC_LOAD_ERROR
    return {
        "ready": _ready,
        "error": err,
        "device": _device,
        "classes": len(_class_names),
        "unmapped": _unmapped,
    }


# ---------------------------------------------------------------- image prep
def _prepare_image(raw: bytes) -> Image.Image:
    if not raw:
        raise ImageInputError("ឯកសារទទេ")
    try:
        img = Image.open(io.BytesIO(raw))
        w, h = img.size
        if w * h > MAX_PIXELS:
            raise ImageInputError("រូបភាពធំពេក សូមបង្រួមទំហំ")
        img = ImageOps.exif_transpose(img).convert("RGB")
    except ImageInputError:
        raise
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
        raise ImageInputError("ឯកសារមិនមែនជារូបភាពត្រឹមត្រូវ")
    if max(img.size) > MAX_SIDE:
        img.thumbnail((MAX_SIDE, MAX_SIDE), RESAMPLE)
    return img


def _build_tta_views(img: Image.Image, mode: str):
    views = [img]
    if mode in ("balanced", "accurate"):
        views.append(ImageOps.mirror(img))
    if mode == "accurate":
        w, h = img.size
        mx, my = int(w * 0.08), int(h * 0.08)
        if w - 2 * mx > 32 and h - 2 * my > 32:
            crop = img.crop((mx, my, w - mx, h - my))
            views.append(crop)
            views.append(ImageOps.mirror(crop))
    return views


def _to_probs(preds) -> np.ndarray:
    """ធានាថាជួរនីមួយៗជា probability (softmax បើម៉ូដែលចេញ logits)។"""
    p = np.asarray(preds, dtype=np.float64)
    if p.min() < 0 or not np.allclose(p.sum(axis=1), 1.0, atol=1e-2):
        e = np.exp(p - p.max(axis=1, keepdims=True))
        p = e / e.sum(axis=1, keepdims=True)
    return p


def _group_by_disease(ranked):
    """រួម probability នៃ class ច្រើនដែលជាជំងឺតែមួយ (ឧ. Sheath Rot ពីរ folder)។"""
    groups = {}
    for raw, p in ranked:               # ranked តម្រៀបធំ->តូច ដូច្នេះ raw ដំបូងជា class ល្អបំផុត
        info = _lookup_knowledge(raw)
        gk = info["key"] or f"raw:{raw}"
        g = groups.get(gk)
        if g is None:
            groups[gk] = {"raw": raw, "info": info, "prob": float(p)}
        else:
            g["prob"] += float(p)
    return sorted(groups.values(), key=lambda g: g["prob"], reverse=True)


# ---------------------------------------------------------------- prediction
def _predict_single(img: Image.Image, mode: str):
    t0 = time.perf_counter()
    views = _build_tta_views(img, mode)

    batch = np.stack(
        [np.array(v.resize((_img_size, _img_size), RESAMPLE), dtype=np.float32)
         for v in views],
        axis=0,
    )
    preds = _session.run(None, {_input_name: batch})[0]
    probs = _to_probs(preds).mean(axis=0)

    ranked = sorted(zip(_class_names, probs.tolist()), key=lambda t: t[1], reverse=True)
    groups = _group_by_disease(ranked)
    top = groups[0]
    top_info = top["info"]
    elapsed_ms = (time.perf_counter() - t0) * 1000.0

    ranking = [
        {"name": g["info"]["name"], "key": g["info"]["key"], "prob": g["prob"]}
        for g in groups[:5]
    ]

    similar = []
    for g in groups[1:4]:
        if g["prob"] < SIMILAR_MIN_PROB:
            continue
        info = g["info"]
        similar.append({
            "name": info["name"],
            "key": info["key"],
            "prob": g["prob"],
            "sym": info["sym"],
            "note": kb.similar_note(top_info["key"], info["key"]) or "",
        })

    conf = float(top["prob"])
    return {
        "ok": True,
        "key": top_info["key"],
        "is_healthy": top_info["is_healthy"],
        "name": top_info["name"],
        "raw_label": top["raw"],
        "agent": top_info["agent"],
        "conf": conf,
        "uncertain": conf < MIN_CONFIDENCE,
        "ms": round(elapsed_ms, 1),
        "views": len(views),
        "cached": False,
        "sym": top_info["sym"],
        "ranking": ranking,
        "similar": similar,
    }


def diagnose_images(files, mode=DEFAULT_MODE):
    """ត្រឡប់ (results, error_message, http_status)។"""
    mode = mode if mode in ALLOWED_MODES else DEFAULT_MODE
    start_loader()

    if _error and not _ready:
        return None, (_error if SHOW_ERROR_DETAIL else PUBLIC_LOAD_ERROR), 500
    if not _ready or _session is None:
        return None, PUBLIC_BUSY, 503

    files = list(files or [])
    if not files:
        return None, "សូមជ្រើសរើសរូបភាពយ៉ាងតិច ១ សន្លឹក", 400
    if len(files) > MAX_FILES:
        return None, f"អនុញ្ញាតអតិបរមា {MAX_FILES} សន្លឹកក្នុងមួយដង", 400

    results = []
    for f in files:
        try:
            img = _prepare_image(f.read())
            results.append(_predict_single(img, mode))
        except ImageInputError as e:
            results.append({"ok": False, "error": str(e)})
        except Exception:
            log.exception("[ScanAI] predict failed")
            results.append({"ok": False, "error": "មិនអាចវិភាគរូបភាពនេះបាន"})

    return results, None, 200
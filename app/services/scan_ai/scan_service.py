import io
import os
import json
import time
import threading
import numpy as np
from PIL import Image, ImageOps

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
MODEL_DIR = os.path.join(BASE_DIR, "ai_models")
MODEL_PATH = os.path.join(MODEL_DIR, "rice_disease_model.onnx")
CLASS_NAMES_PATH = os.path.join(MODEL_DIR, "class_names.json")

MIN_CONFIDENCE = 0.60

_lock = threading.Lock()
_started = False
_ready = False
_error = None
_device = "CPU (ONNX)"
_session = None
_input_name = None
_class_names = []
_img_size = 224


def _clean_label(raw_label: str) -> str:
    return str(raw_label or "").replace("_", " ").replace("-", " ").strip()


def _lookup_knowledge(raw_label: str):
    clean = _clean_label(raw_label)
    try:
        from app.services.scan_ai import knowledge as kb

        for attr in ("DISEASE_INFO", "KNOWLEDGE", "INFO", "DISEASES"):
            data = getattr(kb, attr, None)
            if isinstance(data, dict):
                for key in (raw_label, clean, raw_label.lower(), clean.lower()):
                    if key in data and isinstance(data[key], dict):
                        item = data[key]
                        return {
                            "name": item.get("name") or item.get("kh") or clean,
                            "agent": item.get("agent") or "",
                            "sym": item.get("sym") or item.get("symptoms") or [],
                            "note": item.get("note") or "",
                        }
    except Exception:
        pass

    return {"name": clean, "agent": "", "sym": [], "note": ""}


def _load_worker():
    global _ready, _error, _session, _input_name, _class_names, _img_size
    try:
        if not os.path.exists(MODEL_PATH):
            raise FileNotFoundError(f"រកមិនឃើញ Model: {MODEL_PATH}")
        if not os.path.exists(CLASS_NAMES_PATH):
            raise FileNotFoundError(f"រកមិនឃើញ class_names.json ក្នុង {MODEL_DIR}")

        import onnxruntime as ort

        session = ort.InferenceSession(MODEL_PATH, providers=["CPUExecutionProvider"])
        inp = session.get_inputs()[0]
        input_name = inp.name

        # ទាញយក IMG_SIZE ដោយស្វ័យប្រវត្តិ (ឧ. [None, 224, 224, 3])
        shape = inp.shape
        img_size = 224
        if shape and len(shape) >= 3 and isinstance(shape[1], int) and shape[1] > 0:
            img_size = int(shape[1])

        with open(CLASS_NAMES_PATH, "r", encoding="utf-8") as f:
            cn = json.load(f)
        if isinstance(cn, dict):
            class_names = [cn[k] for k in sorted(cn, key=lambda x: int(x))]
        else:
            class_names = list(cn)

        # Warmup 1 ដង
        dummy = np.zeros((1, img_size, img_size, 3), dtype=np.float32)
        session.run(None, {input_name: dummy})

        _session = session
        _input_name = input_name
        _class_names = class_names
        _img_size = img_size
        _ready = True
        _error = None
        print(f"[ScanAI] Loaded ONNX model | IMG_SIZE: {_img_size} | Classes: {len(_class_names)}")
    except Exception as e:
        _error = str(e)
        _ready = False
        print(f"[ScanAI Load Error]: {e}")


def start_loader():
    global _started
    with _lock:
        if _started:
            return
        _started = True
        threading.Thread(target=_load_worker, daemon=True).start()


def get_status():
    return {
        "ready": _ready,
        "error": _error,
        "device": _device,
        "classes": len(_class_names),
    }


def _build_tta_views(pil_img: Image.Image, mode: str):
    img = ImageOps.exif_transpose(pil_img).convert("RGB")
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


def _predict_single(pil_img: Image.Image, mode: str = "balanced"):
    t0 = time.perf_counter()
    views = _build_tta_views(pil_img, mode)

    batch = np.stack([
        np.array(v.resize((_img_size, _img_size), Image.BILINEAR), dtype=np.float32)
        for v in views
    ], axis=0)

    preds = _session.run(None, {_input_name: batch})[0]
    probs = np.mean(preds, axis=0)

    # ធ្វើ Softmax ដោយ NumPy បើ Model បញ្ចេញ logits
    if np.min(probs) < 0 or not np.isclose(np.sum(probs), 1.0, atol=1e-2):
        exp_p = np.exp(probs - np.max(probs))
        probs = exp_p / np.sum(exp_p)

    ranked = sorted(zip(_class_names, probs.tolist()), key=lambda t: t[1], reverse=True)
    elapsed_ms = (time.perf_counter() - t0) * 1000.0

    top_raw, top_prob = ranked[0]
    top_info = _lookup_knowledge(top_raw)

    ranking = [
        {"name": _lookup_knowledge(lbl)["name"], "prob": float(p)}
        for lbl, p in ranked[:5]
    ]

    similar = []
    for raw_lbl, p in ranked[1:4]:
        if float(p) < 0.05:
            continue
        info = _lookup_knowledge(raw_lbl)
        similar.append({
            "name": info["name"],
            "prob": float(p),
            "sym": info["sym"],
            "note": info["note"],
        })

    return {
        "ok": True,
        "name": top_info["name"],
        "raw_label": top_raw,
        "agent": top_info["agent"],
        "conf": float(top_prob),
        "uncertain": float(top_prob) < MIN_CONFIDENCE,
        "ms": round(elapsed_ms, 1),
        "views": len(views),
        "cached": False,
        "sym": top_info["sym"],
        "ranking": ranking,
        "similar": similar,
    }


def diagnose_images(files, mode="balanced"):
    start_loader()
    if _error:
        return None, f"Model Load Error: {_error}", 500
    if not _ready or _session is None:
        return None, "ប្រព័ន្ធ AI កំពុងត្រៀមខ្លួន សូមរង់ចាំបន្តិចហើយសាកល្បងម្តងទៀត", 503

    results = []
    for f in files:
        try:
            pil_img = Image.open(io.BytesIO(f.read()))
            results.append(_predict_single(pil_img, mode=mode))
        except Exception as e:
            results.append({"ok": False, "error": f"មិនអាចអានរូបភាពបាន: {e}"})

    return results, None, 200
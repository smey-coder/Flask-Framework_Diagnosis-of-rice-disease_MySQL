
import io
import os
import re
import json
import time
import threading
import logging
import numpy as np
from PIL import Image, ImageOps
from extensions import db
import onnxruntime as ort
from app.models.diagnosis_history import DiagnosisHistoryTable
from app.services.audit_service import log_audit

logger = logging.getLogger(__name__)
# ============================================================
# 1. CONFIGURATION
# ============================================================
BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
MODEL_DIR = os.path.join(BASE_DIR, "ai_models")
MODEL_PATH = os.path.join(MODEL_DIR, "rice_disease_model_v02.onnx")
CLASS_NAMES_PATH = os.path.join(MODEL_DIR, "class_names.json")

MODEL_PATH = os.path.join(MODEL_DIR,"rice_disease_model_v02.onnx")
CLASS_NAMES_PATH = os.path.join(MODEL_DIR,"class_names.json")

MODEL_PATH = os.path.join(MODEL_DIR,"rice_disease_model_v02.onnx")
CLASS_NAMES_PATH = os.path.join(MODEL_DIR,"class_names.json")
MIN_CONFIDENCE = 0.40
MAX_CONFIDENCE = 0.90
DEFAULT_IMG_SIZE = 224
DEVICE = "CPU (ONNX)"

# ============================================================
# 2. MAIN SERVICE CLASS
# ============================================================

class ScanService:
    # Shared model state
    _lock = threading.Lock()
    _started = False
    _ready = False
    _error = None
    _session = None
    _input_name = None
    _class_names = []
    _img_size = DEFAULT_IMG_SIZE
    _device = DEVICE

    # ========================================================
    # 3. LABEL PROCESSING
    # ========================================================

    @staticmethod
    def _clean_label(raw_label: str) -> str:
        """
        Remove leading class numbers.

        Example:
        01_Brown_Spot -> Brown Spot
        02_Rice_Blast -> Rice Blast
        """
        text = re.sub(
            r"^\d+\s*[_\-\.\s]+",
            "",
            str(raw_label or "").strip()
        )
        return text.replace("_", " ").strip()
    
    @staticmethod
    def _is_healthy_label(label: str) -> bool:
        low = (label or "").lower()

        return (
            "healthy" in low
            or "សុខភាពល្អ" in low
        )

    # ========================================================
    # 4. MODEL LOADING
    # ========================================================
    @staticmethod
    def _load_worker():
        """
        Load ONNX model in background.
        """
        try:
            if not os.path.exists(MODEL_PATH):
                raise FileNotFoundError(f"រកមិនឃើញ Model: {MODEL_PATH}")

            if not os.path.exists(CLASS_NAMES_PATH):
                raise FileNotFoundError(f"រកមិនឃើញ class_names.json ក្នុង {MODEL_DIR}")

            session = ort.InferenceSession(
                MODEL_PATH,
                providers=["CPUExecutionProvider"]
            )

            inp = session.get_inputs()[0]
            input_name = inp.name
            shape = inp.shape

            img_size = DEFAULT_IMG_SIZE
            if (
                shape
                and len(shape) >= 3
                and isinstance(shape[1], int)
                and shape[1] > 0
            ):
                img_size = int(shape[1])

            with open(
                CLASS_NAMES_PATH,
                "r",
                encoding="utf-8"
            ) as f:
                cn = json.load(f)

            if isinstance(cn, dict):
                class_names = [
                    cn[k]
                    for k in sorted(cn, key=lambda x: int(x))
                ]

            else:
                class_names = list(cn)

            if not class_names:
                raise ValueError("class_names.json មិនមាន Class Names")

            # Validate model input layout.
            if len(shape) != 4:
                raise ValueError(f"Model input shape មិនត្រឹមត្រូវ: {shape}")

            if shape[1] == 3 and shape[3] != 3:
                raise ValueError(
                    "Model ប្រើ NCHW input ប៉ុន្តែ preprocessing "
                    "បច្ចុប្បន្នប្រើ NHWC។ សូមកែតាម Training Pipeline។"
                )

            if shape[3] != 3:
                raise ValueError(
                    f"Model ត្រូវការ 3 channels ប៉ុន្តែបាន: {shape}"
                )

            # Dummy inference to validate model.
            dummy = np.zeros(
                (1, img_size, img_size, 3),
                dtype=np.float32
            )

            output = session.run(
                None,
                {input_name: dummy}
            )[0]

            if output.shape[-1] != len(class_names):
                raise ValueError(
                    "ចំនួន Model Output មិនត្រូវនឹង class_names.json"
                )

            # Update shared model state.
            ScanService._session = session
            ScanService._input_name = input_name
            ScanService._class_names = class_names
            ScanService._img_size = img_size

            ScanService._ready = True
            ScanService._error = None

            logger.info(
                "[ScanAI] ONNX Model Loaded | IMG_SIZE=%s | Classes=%s",
                img_size,
                len(class_names)
            )

        except Exception as e:

            ScanService._error = str(e)
            ScanService._ready = False

            logger.exception("[ScanAI] Model Loading Failed")

    @staticmethod
    def start_loader():
        """
        Start background model loading only once.
        """
        with ScanService._lock:
            if ScanService._started:
                return
            ScanService._started = True
            threading.Thread(
                target=ScanService._load_worker,
                daemon=True,
                name="ScanAI-Model-Loader"
            ).start()

    @staticmethod
    def get_status():
        """
        Return AI model status.
        """
        return {
            "ready": ScanService._ready,
            "error": ScanService._error,
            "device": ScanService._device,
            "classes": len(ScanService._class_names),
        }

    # ========================================================
    # 5. IMAGE PREPROCESSING / TTA
    # ========================================================
    @staticmethod
    def _build_tta_views(
        pil_img: Image.Image,
        mode: str
    ):
        """
        Build Test-Time Augmentation views.
        """
        img = ImageOps.exif_transpose(pil_img).convert("RGB")
        views = [img]
        if mode in ("balanced", "accurate"):
            views.append(ImageOps.mirror(img))

        if mode == "accurate":
            w, h = img.size
            mx = int(w * 0.08)
            my = int(h * 0.08)
            if (
                w - 2 * mx > 32
                and h - 2 * my > 32
            ):
                crop = img.crop(
                    (mx, my, w - mx, h - my)
                )
                views.append(crop)
                views.append(
                    ImageOps.mirror(crop)
                )

        return views

    # ========================================================
    # 6. ONNX IMAGE PREDICTION
    # ========================================================
    @staticmethod
    def _predict_single(
        pil_img: Image.Image,
        mode: str = "balanced"
    ):
        if ScanService._session is None:
            raise RuntimeError("AI Model មិនទាន់ Load រួចរាល់")

        t0 = time.perf_counter()
        views = ScanService._build_tta_views(
            pil_img,
            mode
        )

        batch = np.stack(
            [
                np.array(
                    v.resize(
                        (
                            ScanService._img_size,
                            ScanService._img_size
                        ),
                        Image.Resampling.BILINEAR
                    ),
                    dtype=np.float32
                )
                for v in views
            ],
            axis=0
        )

        # ONNX inference
        preds = ScanService._session.run(
            None,
            {
                ScanService._input_name: batch
            }
        )[0]

        # Average predictions from TTA views.
        probs = np.mean(preds, axis=0)

        # Apply softmax only when output is not probabilities.
        if (
            np.min(probs) < 0
            or not np.isclose(
                np.sum(probs),
                1.0,
                atol=1e-2
            )
        ):

            exp_p = np.exp(
                probs - np.max(probs)
            )

            probs = exp_p / np.sum(exp_p)

        if len(probs) != len(ScanService._class_names):
            raise ValueError(
                "Model Output មិនត្រូវនឹង Class Names"
            )

        ranked = sorted(
            zip(
                ScanService._class_names,
                probs.tolist()
            ),
            key=lambda t: t[1],
            reverse=True
        )

        elapsed_ms = (
            time.perf_counter() - t0
        ) * 1000.0

        top_raw, top_prob = ranked[0]

        top_clean = ScanService._clean_label(
            top_raw
        )

        capped_conf = min(
            float(top_prob),
            MAX_CONFIDENCE
        )

        similar = []

        for raw_lbl, p in ranked[1:4]:

            capped_p = min(
                float(p),
                MAX_CONFIDENCE
            )

            if capped_p < 0.05:
                continue

            clean_lbl = ScanService._clean_label(
                raw_lbl
            )

            if ScanService._is_healthy_label(
                clean_lbl
            ):
                continue

            similar.append({
                "name": clean_lbl,
                "raw_label": raw_lbl,
                "prob": capped_p,
            })

        return {
            "ok": True,
            "name": top_clean,
            "raw_label": top_raw,
            "is_healthy": ScanService._is_healthy_label(
                top_clean
            ),
            "conf": capped_conf,
            "uncertain": capped_conf < MIN_CONFIDENCE,
            "ms": round(elapsed_ms, 1),
            "views": len(views),
            "similar": similar,
        }

    # ========================================================
    # 7. DIAGNOSE MULTIPLE IMAGES
    # ========================================================
    @staticmethod
    def diagnose_images(
        files,
        mode="balanced"
    ):
        """
        Diagnose multiple uploaded rice images.
        """
        allowed_modes = (
            "fast",
            "balanced",
            "accurate"
        )
        if mode not in allowed_modes:
            mode = "balanced"
        ScanService.start_loader()
        if ScanService._error:
            return (
                None,
                f"Model Load Error: {ScanService._error}",
                500
            )

        if (
            not ScanService._ready
            or ScanService._session is None
        ):
            return (
                None,
                "ប្រព័ន្ធ AI កំពុងត្រៀមខ្លួន "
                "សូមរង់ចាំបន្តិចហើយសាកល្បងម្តងទៀត",
                503
            )

        results = []
        for f in files:
            try:
                image_bytes = f.read()
                if not image_bytes:
                    raise ValueError(
                        "រូបភាពទទេ"
                    )
                pil_img = Image.open(
                    io.BytesIO(image_bytes)
                )
                pil_img.load()
                result = ScanService._predict_single(
                    pil_img,
                    mode=mode
                )
                results.append(result)
            except Exception as e:
                logger.exception(
                    "[ScanAI] Image prediction failed"
                )
                results.append({
                    "ok": False,
                    "error": f"មិនអាចអានរូបភាពបាន: {e}"
                })

        return results, None, 200

    # ========================================================
    # 8. SAVE DIAGNOSIS HISTORY + AUDIT LOG
    # ========================================================

    @staticmethod
    def save_history(
        user_id,
        disease_id,
        confidence,
        monitoring_id=None,
        image_path=None
    ):
        """
        Save AI scan history and write audit log.
        user_id must come from authenticated route.
        """
        history = None

        try:
            history = DiagnosisHistoryTable(
                user_id=user_id,
                disease_id=disease_id,
                confidence=float(confidence),
                monitoring_id=monitoring_id,
                selected_symptoms="AI Photo Scan",
                status="Completed",
            )
            db.session.add(history)
            db.session.commit()
            # Audit Log: CREATE
            try:
                log_audit(
                    "CREATE",
                    "diagnosis_history",
                    history.id,
                    before_data=None,
                    after_data={
                        "user_id": user_id,
                        "disease_id": disease_id,
                        "confidence": float(confidence),
                        "monitoring_id": monitoring_id,
                        "selected_symptoms": "AI Photo Scan",
                        "status": "Completed",
                        "image_path": image_path,
                    },
                )
            except Exception:
                # Do not undo successful diagnosis history
                # because audit logging failed.
                logger.exception(
                    "[ScanAI] Audit Log Failed"
                )
            return history
        except Exception:
            db.session.rollback()
            logger.exception("[ScanAI] History Save Failed"
            )
            raise


# ============================================================
# 9. BACKWARD COMPATIBILITY
# ============================================================
# Allows existing imports to keep working:
#
# from app.services.scan_ai.scan_service import (
#     start_loader,
#     get_status,
#     diagnose_images
# )

start_loader = ScanService.start_loader
get_status = ScanService.get_status
diagnose_images = ScanService.diagnose_images

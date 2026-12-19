"""
Rule Conditions -> ZIP of folders.

    rule_conditions_20261211_1030.zip
    ├── _README.txt
    ├── 01_ជំងឺស្លឹកខ្មៅ - Brown Spot/
    │   ├── 00_disease.jpg         <- original disease image
    │   ├── info.csv                <- every rule / symptom of this disease
    │   └── Rule R1/
    │       ├── 01_រន្ធតូចៗលើស្លឹក - Small spots.jpg <- original symptom image
    │       └── 02_....png
    └── 02_.../

Put this file in  app/services/rule_condition_export_zip.py
Needs:  pip install pillow      (+ libraqm so Khmer text is shaped correctly, see README note)
        a Khmer font at static/fonts/NotoSansKhmer-Regular.ttf
"""
import csv
import io
import re
import zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from functools import lru_cache
from pathlib import Path
from urllib.request import Request, urlopen

# ------------------------------ settings --------------------------------------
FONT_FILE = "fonts/NotoSansKhmer-Regular.ttf"     # relative to /static
FONT_BOLD_FILE = "fonts/NotoSansKhmer-Bold.ttf"   # optional; falls back to FONT_FILE
DISEASE_IMG_DIR = "images/diseases"
SYMPTOM_IMG_DIR = "images/symptoms"
NAME_STYLE = "both"          # folder / file names: "both" = "Khmer - English", "kh", or "eng"
CARD_WIDTH = 640             # px
IMAGE_BOX_HEIGHT = 400       # max image height inside the card
SHOW_PLACEHOLDER = True      # draw a "No image" card when a symptom has no picture
DOWNLOAD_TIMEOUT = 8         # seconds, for images stored on a cloud host
MAX_IMAGE_BYTES = 10 * 1024 * 1024
# ------------------------------------------------------------------------------

GREEN, GREEN_SOFT, GREEN_DARK = (47, 125, 79), (232, 244, 236), (31, 92, 57)
INK, GRAY, LINE = (29, 43, 34), (107, 122, 112), (227, 235, 229)


class ExportUnavailable(RuntimeError):
    """Pillow is missing."""


# ------------------------------ names -----------------------------------------
def _safe(text, limit=80):
    text = re.sub(r'[\\/:*?"<>|\r\n\t]+', " ", text or "")
    text = re.sub(r"\s+", " ", text).strip(" .")
    return text[:limit].rstrip(" .") or "unnamed"


def _label(kh, eng):
    kh, eng = (kh or "").strip(), (eng or "").strip()
    if NAME_STYLE == "kh":
        return _safe(kh or eng)
    if NAME_STYLE == "eng":
        return _safe(eng or kh)
    return _safe(f"{kh} - {eng}" if kh and eng else (kh or eng))


class _Names:
    """Unique names inside one folder (adds _2, _3 ... when two are the same)."""
    def __init__(self):
        self.used = set()

    def get(self, name, ext=""):
        base, n = name, 1
        while f"{name}{ext}".lower() in self.used:
            n += 1
            name = f"{base}_{n}"
        self.used.add(f"{name}{ext}".lower())
        return f"{name}{ext}"


# ------------------------------ images ----------------------------------------
def _is_url(v):
    return bool(v) and v.startswith(("http://", "https://"))


def _read_image_bytes(filename, folder, static_folder):
    if not filename:
        return None
    try:
        if _is_url(filename):
            req = Request(filename, headers={"User-Agent": "RiceExpert-Export/1.0"})
            with urlopen(req, timeout=DOWNLOAD_TIMEOUT) as r:
                data = r.read(MAX_IMAGE_BYTES + 1)
            return data if len(data) <= MAX_IMAGE_BYTES else None
        root = Path(static_folder).resolve()
        path = (root / folder / filename).resolve()
        if root not in path.parents or not path.is_file():      # blocks ../ tricks
            return None
        return path.read_bytes()
    except Exception:
        return None


def _image_extension(filename, image_bytes):
    suffix = Path(filename.split("?", 1)[0]).suffix.lower()
    if suffix in {".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp", ".tif", ".tiff"}:
        return ".jpg" if suffix == ".jpeg" else suffix

    try:
        from PIL import Image

        with Image.open(io.BytesIO(image_bytes)) as image:
            return {
                "JPEG": ".jpg",
                "PNG": ".png",
                "GIF": ".gif",
                "WEBP": ".webp",
                "BMP": ".bmp",
                "TIFF": ".tiff",
            }.get(image.format, ".png")
    except Exception:
        return ".png"


def _prefetch(rows, static_folder):
    """Load every distinct image once, in parallel."""
    wanted = {}
    for r in rows:
        if r["disease_image"]:
            wanted[("d", r["disease_image"])] = (r["disease_image"], DISEASE_IMG_DIR)
        if r["symptom_image"]:
            wanted[("s", r["symptom_image"])] = (r["symptom_image"], SYMPTOM_IMG_DIR)
    keys = list(wanted)
    with ThreadPoolExecutor(max_workers=8) as pool:
        results = pool.map(lambda k: _read_image_bytes(*wanted[k], static_folder), keys)
    return dict(zip(keys, results))


# ------------------------------ card drawing ----------------------------------
def _pil():
    try:
        from PIL import Image, ImageDraw, ImageFont, ImageOps, features
        return Image, ImageDraw, ImageFont, ImageOps, features
    except ImportError as e:
        raise ExportUnavailable("ZIP export needs Pillow:  pip install pillow") from e


class _Fonts:
    def __init__(self, static_folder):
        self.static = Path(static_folder)
        self.warnings = []
        _, _, ImageFont, _, features = _pil()
        self.raqm = features.check("raqm")
        if not self.raqm:
            self.warnings.append(
                "libraqm is not installed: Khmer text on the images may look broken "
                "(stacked letters not joined). Install libraqm / use a Pillow build with raqm.")
        self.regular = self._find(FONT_FILE)
        self.bold = self._find(FONT_BOLD_FILE) or self.regular
        if not self.regular:
            self.warnings.append(f"Font not found: static/{FONT_FILE}. Khmer names cannot be drawn.")

    def _find(self, rel):
        p = self.static / rel
        return str(p) if p.is_file() else None

    @lru_cache(maxsize=64)
    def get(self, size, bold=False):
        _, _, ImageFont, _, _ = _pil()
        path = self.bold if bold else self.regular
        if not path:
            return ImageFont.load_default()
        engine = ImageFont.Layout.RAQM if self.raqm else ImageFont.Layout.BASIC
        return ImageFont.truetype(path, size, layout_engine=engine)


def _fit(draw, text, fonts, start, minimum, max_w, bold=False):
    """Largest font size (start..minimum) where the text fits on one line."""
    size = start
    while size > minimum:
        f = fonts.get(size, bold)
        if draw.textlength(text, font=f) <= max_w:
            return f
        size -= 2
    return fonts.get(minimum, bold)


def _wrap_two_lines(draw, text, font, max_w):
    """Break on spaces only (never inside a Khmer letter cluster); max 2 lines."""
    if draw.textlength(text, font=font) <= max_w or " " not in text:
        return [text]
    words, first = text.split(" "), ""
    for i, w in enumerate(words):
        trial = (first + " " + w).strip()
        if draw.textlength(trial, font=font) > max_w and first:
            return [first, " ".join(words[i:])]
        first = trial
    return [first]


def make_card(image_bytes, kh, eng, fonts, accent=False):
    """PNG bytes: picture on top, Khmer name + English name BELOW the picture."""
    Image, ImageDraw, ImageFont, ImageOps, _ = _pil()
    W, PAD = CARD_WIDTH, 24
    inner_w = W - 2 * PAD

    # --- picture ---
    pic = None
    if image_bytes:
        try:
            pic = ImageOps.exif_transpose(Image.open(io.BytesIO(image_bytes)))
            if pic.mode in ("RGBA", "LA", "P"):
                pic = pic.convert("RGBA")
                bg = Image.new("RGB", pic.size, "white")
                bg.paste(pic, mask=pic.split()[-1])
                pic = bg
            else:
                pic = pic.convert("RGB")
            pic.thumbnail((inner_w, IMAGE_BOX_HEIGHT), Image.LANCZOS)
        except Exception:
            pic = None

    pic_h = pic.height if pic else (IMAGE_BOX_HEIGHT * 3 // 4)

    # --- caption measuring ---
    probe = ImageDraw.Draw(Image.new("RGB", (10, 10)))
    kh_font = _fit(probe, kh or "", fonts, 38, 22, inner_w, bold=True) if kh else None
    kh_lines = _wrap_two_lines(probe, kh, kh_font, inner_w) if kh else []
    eng_font = _fit(probe, eng or "", fonts, 28, 16, inner_w) if eng else None
    eng_lines = _wrap_two_lines(probe, eng, eng_font, inner_w) if eng else []

    def lh(font):
        a, d = font.getmetrics()
        return int((a + d) * 1.3)

    cap_h = PAD // 2
    if kh_lines:
        cap_h += lh(kh_font) * len(kh_lines)
    if eng_lines:
        cap_h += lh(eng_font) * len(eng_lines) + 4
    cap_h += PAD // 2

    H = PAD + pic_h + PAD // 2 + cap_h + (6 if accent else 0)
    card = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(card)

    # --- picture or placeholder ---
    x0 = (W - (pic.width if pic else inner_w)) // 2
    if pic:
        card.paste(pic, (x0, PAD))
    else:
        d.rounded_rectangle((PAD, PAD, W - PAD, PAD + pic_h), radius=16, fill=GREEN_SOFT)
        f = fonts.get(26)
        d.text((W / 2, PAD + pic_h / 2), "No image", font=f, fill=GRAY, anchor="mm")

    # --- caption (below the picture) ---
    y = PAD + pic_h + PAD // 2
    d.line((PAD, y, W - PAD, y), fill=LINE, width=2)
    y += PAD // 2
    for line in kh_lines:
        d.text((W / 2, y), line, font=kh_font, fill=GREEN_DARK if accent else INK, anchor="ma")
        y += lh(kh_font)
    y += 4 if eng_lines else 0
    for line in eng_lines:
        d.text((W / 2, y), line, font=eng_font, fill=GRAY, anchor="ma")
        y += lh(eng_font)

    # --- frame ---
    d.rectangle((0, 0, W - 1, H - 1), outline=GREEN if accent else LINE, width=3 if accent else 2)
    if accent:
        d.rectangle((0, H - 6, W, H), fill=GREEN)

    out = io.BytesIO()
    card.save(out, "PNG", optimize=True)
    return out.getvalue()


# ------------------------------ build the zip ---------------------------------
def build_zip(rows, static_folder, filters_text=""):
    """rows = dicts from _row(): disease_*, rule_*, symptom_*, is_active ..."""
    _pil()                                         # raises ExportUnavailable if no Pillow
    fonts = _Fonts(static_folder)
    images = _prefetch(rows, static_folder)
    failed = set()

    # group rows: disease -> rule -> symptoms (rows arrive already ordered)
    diseases, order = {}, []
    for r in rows:
        key = r["disease_id"]
        if key not in diseases:
            diseases[key] = {"row": r, "rules": {}, "rule_order": []}
            order.append(key)
        dz = diseases[key]
        if r["rule_id"] not in dz["rules"]:
            dz["rules"][r["rule_id"]] = {"label": r["rule_label"], "cf": r["rule_cf"], "items": []}
            dz["rule_order"].append(r["rule_id"])
        dz["rules"][r["rule_id"]]["items"].append(r)

    buf = io.BytesIO()
    top_names = _Names()
    card_count = 0

    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for n, key in enumerate(order, 1):
            dz = diseases[key]
            d0 = dz["row"]
            if key is None:
                dkh, deng = "គ្មានជំងឺ", "No disease"
            else:
                dkh, deng = d0["disease_kh"], d0["disease_eng"]
            folder = top_names.get(f"{n:02d}_{_label(dkh, deng)}")

            # disease picture + names
            dbytes = images.get(("d", d0["disease_image"])) if d0["disease_image"] else None
            if d0["disease_image"] and not dbytes:
                failed.add(f"disease: {d0['disease_image']}")
            disease_ext = _image_extension(d0["disease_image"], dbytes) if dbytes else ".png"
            disease_file = f"00_disease{disease_ext}"
            z.writestr(
                f"{folder}/{disease_file}",
                dbytes
                if dbytes
                else make_card(None, dkh, deng, fonts, accent=True),
            )
            card_count += 1

            # info.csv for this disease
            info = io.StringIO()
            w = csv.writer(info)
            w.writerow(["Disease (Khmer)", "Disease (English)", "Rule", "Rule CF",
                        "Symptom (Khmer)", "Symptom (English)", "Symptom group",
                        "Status", "Disease image file", "Symptom image file"])

            rule_names = _Names()
            for rid in dz["rule_order"]:
                rule = dz["rules"][rid]
                rfolder = rule_names.get(_safe(f"Rule {rule['label']}"))
                file_names = _Names()
                for i, r in enumerate(rule["items"], 1):
                    sbytes = images.get(("s", r["symptom_image"])) if r["symptom_image"] else None
                    if r["symptom_image"] and not sbytes:
                        failed.add(f"symptom: {r['symptom_image']}")
                    rel = ""
                    if sbytes or SHOW_PLACEHOLDER:
                        ext = _image_extension(r["symptom_image"], sbytes) if sbytes else ".png"
                        fname = file_names.get(
                            f"{i:02d}_{_label(r['symptom_kh'], r['symptom_eng'])}",
                            ext,
                        )
                        rel = f"{rfolder}/{fname}"
                        z.writestr(
                            f"{folder}/{rel}",
                            sbytes if sbytes else make_card(
                                None,
                                r["symptom_kh"],
                                r["symptom_eng"],
                                fonts,
                            ),
                        )
                        card_count += 1
                    w.writerow([
                        dkh,
                        deng,
                        rule["label"],
                        "" if rule["cf"] is None else rule["cf"],
                        r["symptom_kh"],
                        r["symptom_eng"],
                        r["symptom_group"],
                        "Active" if r["is_active"] else "Inactive",
                        disease_file,
                        rel,
                    ])
            z.writestr(f"{folder}/info.csv", "\ufeff" + info.getvalue())

        # README
        lines = [
            "Rule Conditions export",
            f"Generated : {datetime.now():%d-%b-%Y %H:%M}",
            f"Diseases  : {len(order)}",
            f"Conditions: {len(rows)}",
            f"Images    : {card_count}",
        ]
        if filters_text:
            lines.append(f"Filters   : {filters_text}")
        warnings = fonts.warnings + ([f"{len(failed)} image(s) could not be loaded (missing file or download failed)."]
                                     if failed else [])
        if warnings:
            lines += ["", "Warnings:"] + [f" - {w}" for w in warnings]
        if failed:
            lines += ["", "Images not loaded:"] + [f" - {f}" for f in sorted(failed)]
        z.writestr("_README.txt", "\ufeff" + "\n".join(lines) + "\n")

    buf.seek(0)
    return buf, {"diseases": len(order), "images": card_count, "warnings": warnings}
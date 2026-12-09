import os
import time
import warnings
import joblib
import numpy as np
import torch
from PIL import Image, ImageOps
from torchvision import transforms as T
from transformers import AutoModel

from .knowledge import KNOW, similar_note

try:
    from sklearn.exceptions import InconsistentVersionWarning
    warnings.filterwarnings('ignore', category=InconsistentVersionWarning)
except Exception:
    pass

MAX_SIDE = 640
MODES = {
    'fast':     (1, 0.0),
    'balanced': (5, 0.80),
    'accurate': (9, 2.0),
}
DEFAULT_MODE = 'balanced'


class Diagnoser:
    def __init__(self, model_path):
        torch.set_num_threads(max(1, min(8, os.cpu_count() or 4)))
        d = joblib.load(model_path)
        lr = d['model']
        self.W = np.asarray(lr.coef_, dtype=np.float32)
        self.b = np.asarray(lr.intercept_, dtype=np.float32)
        self.classes = d['classes']
        self.keys = d['class_keys']
        self.protos = np.asarray(d['protos'], dtype=np.float32)
        self.img = d.get('img', 224)

        self.device = 'cuda' if torch.cuda.is_available() else 'cpu'
        self.dt = torch.float16 if self.device == 'cuda' else torch.float32
        self.backbone = self._load_backbone(d.get('model_name', 'facebook/dinov2-base'))
        self.norm = T.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225])
        self.views = [self._tf(), self._tf('h'), self._tf('v')] + [
            self._tf(scale=s) for s in (0.8, 0.6, 0.8, 0.6, 0.8, 0.6)
        ]

    def _load_backbone(self, name):
        project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
        local_dir = os.path.join(project_root, 'ai_models', 'dinov2-base')
        src = local_dir if os.path.isdir(local_dir) else name
        try:
            m = AutoModel.from_pretrained(src, local_files_only=True)
        except Exception:
            m = AutoModel.from_pretrained(src)
        m = m.eval().to(self.device)
        if self.device == 'cuda':
            m = m.to(torch.float16)
        elif os.environ.get('SCAN_INT8') == '1':
            m = torch.ao.quantization.quantize_dynamic(m, {torch.nn.Linear}, dtype=torch.qint8)
        return m

    def _tf(self, flip=None, scale=None):
        ops = []
        if scale:
            ops.append(T.RandomResizedCrop(self.img, scale=(scale, scale), ratio=(1.0, 1.0)))
        else:
            ops += [T.Resize(self.img, interpolation=T.InterpolationMode.BICUBIC), T.CenterCrop(self.img)]
        if flip == 'h':
            ops.append(T.RandomHorizontalFlip(1.0))
        if flip == 'v':
            ops.append(T.RandomVerticalFlip(1.0))
        return T.Compose(ops + [T.ToTensor(), self.norm])

    @torch.inference_mode()
    def _embed(self, tensors):
        x = torch.stack(tensors).to(self.device, dtype=self.dt)
        h = self.backbone(pixel_values=x).last_hidden_state
        f = torch.cat([h[:, 0], h[:, 1:].mean(1)], 1).float()
        return torch.nn.functional.normalize(f, dim=1).cpu().numpy()

    def _probs(self, f):
        z = f @ self.W.T + self.b
        z = z - z.max(axis=1, keepdims=True)
        e = np.exp(z)
        return e / e.sum(axis=1, keepdims=True)

    def _prep(self, image):
        try:
            image.draft('RGB', (MAX_SIDE * 2, MAX_SIDE * 2))
        except Exception:
            pass
        im = ImageOps.exif_transpose(image).convert('RGB')
        if max(im.size) > MAX_SIDE:
            im.thumbnail((MAX_SIDE, MAX_SIDE), Image.Resampling.BILINEAR, reducing_gap=2.0)
        return im

    def warmup(self):
        dummy = Image.new('RGB', (320, 320), (90, 140, 80))
        for mode in ('fast', 'balanced'):
            self.diagnose(dummy, mode, _warm=True)

    def diagnose(self, image, mode=DEFAULT_MODE, _warm=False):
        t0 = time.perf_counter()
        max_views, exit_conf = MODES.get(mode, MODES[DEFAULT_MODE])
        im = self._prep(image)

        feats = self._embed([self.views[0](im)])
        prob = self._probs(feats).mean(0)
        used = 1
        if max_views > 1 and (_warm or prob.max() < exit_conf):
            extra = self._embed([tf(im) for tf in self.views[1:max_views]])
            feats = np.vstack([feats, extra])
            prob = self._probs(feats).mean(0)
            used = max_views

        mf = feats.mean(0)
        sim = float((mf / np.linalg.norm(mf) @ self.protos.T).max())
        order = prob.argsort()[::-1]
        top = int(order[0])
        kt = self.keys[top]
        info = KNOW.get(kt, {})
        name = lambda j: KNOW.get(self.keys[j], {}).get('name', self.classes[j])

        similar = []
        for j in order[1:3]:
            j = int(j)
            kj = self.keys[j]
            similar.append(dict(
                name=name(j),
                prob=float(prob[j]),
                note=similar_note(kt, kj),
                sym=KNOW.get(kj, {}).get('sym', []),
            ))

        return dict(
            name=name(top),
            conf=float(prob[top]),
            sim=sim,
            uncertain=bool(prob[top] < 0.45 or sim < 0.35),
            agent=info.get('agent', ''),
            sym=info.get('sym', []),
            ranking=[(name(int(j)), float(prob[j])) for j in order[:4]],
            similar=similar,
            views=used,
            ms=int((time.perf_counter() - t0) * 1000),
        )
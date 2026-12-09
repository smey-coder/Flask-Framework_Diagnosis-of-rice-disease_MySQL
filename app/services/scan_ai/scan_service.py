import os
import io
import time
import hashlib
import threading
from collections import OrderedDict
from PIL import Image

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
MODEL_PATH = os.path.join(PROJECT_ROOT, 'ai_models', 'rice_model_v2.joblib')

_engine = None
_state = {'error': None, 'load_s': None}
_ready = threading.Event()
_started = False
_start_lock = threading.Lock()
_infer_lock = threading.Lock()
_cache = OrderedDict()
CACHE_MAX = 64


def _load_engine():
    global _engine
    try:
        t0 = time.perf_counter()
        if not os.path.exists(MODEL_PATH):
            raise FileNotFoundError(f'រកមិនឃើញម៉ូដែល: {MODEL_PATH}')
        print('[ScanAI] កំពុងផ្ទុកខួរក្បាល AI ...')
        from .ai_engine import Diagnoser
        _engine = Diagnoser(MODEL_PATH)
        _engine.warmup()
        _state['load_s'] = round(time.perf_counter() - t0, 1)
        _ready.set()
        print(f'[ScanAI] រួចរាល់ ({_state["load_s"]} វិនាទី)')
    except Exception as e:
        _state['error'] = f'{type(e).__name__}: {e}'
        print('[ScanAI] កំហុស:', _state['error'])


def start_loader():
    """ចាប់ផ្ដើមផ្ទុក Model ក្នុង Background តែម្តងគត់"""
    global _started
    with _start_lock:
        if not _started:
            _started = True
            threading.Thread(target=_load_engine, daemon=True).start()


def get_status():
    return {
        'ready': _ready.is_set(),
        'error': _state['error'],
        'load_s': _state['load_s'],
        'device': _engine.device.upper() if _engine else None,
        'classes': len(_engine.classes) if _engine else 0,
    }


def diagnose_images(files, mode='balanced'):
    if _state['error']:
        return None, _state['error'], 500
    if not _ready.is_set():
        return None, 'AI កំពុងត្រៀម សូមរង់ចាំបន្តិច', 503

    out = []
    for f in files:
        try:
            data = f.read()
            key = hashlib.sha1(data).hexdigest() + mode
            if key in _cache:
                _cache.move_to_end(key)
                r = dict(_cache[key])
                r['cached'] = True
                r['ms'] = 0
            else:
                im = Image.open(io.BytesIO(data))
                with _infer_lock:
                    r = _engine.diagnose(im, mode)
                _cache[key] = r
                if len(_cache) > CACHE_MAX:
                    _cache.popitem(last=False)

            out.append({
                'ok': True,
                'filename': f.filename,
                'name': r['name'],
                'conf': r['conf'],
                'uncertain': r['uncertain'],
                'agent': r['agent'],
                'sym': r['sym'],
                'ranking': [{'name': n, 'prob': p} for n, p in r['ranking']],
                'similar': r['similar'],
                'ms': r['ms'],
                'views': r['views'],
                'cached': bool(r.get('cached')),
            })
        except Exception as e:
            out.append({'ok': False, 'filename': f.filename, 'error': str(e)})

    return out, None, 200
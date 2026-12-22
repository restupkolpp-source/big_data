"""Скачиваем один фрагмент каталога и веса CLIP с проверкой SHA-256."""
import hashlib
import shutil
import time
from pathlib import Path
from urllib.request import urlopen
from concurrent.futures import ThreadPoolExecutor

CACHE = Path(__file__).resolve().parents[1] / '_work' / 'lab07_data'
FILES = {
    'products.parquet': (
        'datasets/Marqo/amazon-products-eval/resolve/2689d37f8a3634629e1c4fbb002f0d0285495883/data/data-00068-of-00105.parquet',
        '9641796286388c7a840b5182e1ce9eea953fb8f734d930afd05d71a81ebfc9c2'),
    'clip.safetensors': (
        'laion/CLIP-ViT-B-32-laion2B-s34B-b79K/resolve/1a25a446712ba5ee05982a381eed697ef9b435cf/open_clip_model.safetensors',
        'ac4f8c4b88af6d963118cbf40ad93176d092abbedfcb752601ae1866352656e6')
}


def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def fetch(name):
    url, expected = FILES[name]
    dest = CACHE / name
    if dest.exists() and digest(dest) == expected:
        return
    tmp = dest.with_suffix('.part')
    for attempt in range(3):
        try:
            with urlopen('https://huggingface.co/' + url, timeout=120) as src, tmp.open('wb') as out:
                shutil.copyfileobj(src, out, length=1024**2)
            if digest(tmp) != expected:
                raise ValueError('Неверная контрольная сумма ' + name)
            tmp.replace(dest)
            print(name, dest.stat().st_size, flush=True)
            return
        except (OSError, ValueError) as error:
            print(name, error, flush=True)
            if attempt == 2:
                raise
            time.sleep(3)


def prepare():
    CACHE.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(2) as pool:
        list(pool.map(fetch, FILES))


if __name__ == '__main__':
    prepare()

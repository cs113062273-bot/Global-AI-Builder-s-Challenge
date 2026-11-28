"""Download the pinned reader: the model, the CPU build and the GPU (Vulkan) build. Downloads are opt-in, about 2.6 GB."""
import hashlib
import json
from pathlib import Path
import zipfile
import httpx
from concurrent.futures import ThreadPoolExecutor

ROOT = Path(__file__).resolve().parents[1]


def download(url, target, expected, size=None):
    if target.exists():
        with target.open('rb') as handle:
            if hashlib.file_digest(handle, 'sha256').hexdigest() == expected:
                return
    temporary = target.with_suffix('.download')
    target.parent.mkdir(parents=True, exist_ok=True)
    if size:
        # Bounded range requests work on connections that interrupt large downloads.
        block = 16 * 1024 * 1024
        def part(start):
            end = min(start + block, size) - 1
            destination = target.with_suffix(f'.part-{start}')
            if destination.exists() and destination.stat().st_size == end - start + 1:
                return destination
            response = httpx.get(url + '?download=true', headers={'Range': f'bytes={start}-{end}'}, follow_redirects=True, timeout=120)
            response.raise_for_status()
            if response.status_code != 206 or response.headers.get('content-range') != f'bytes {start}-{end}/{size}' or len(response.content) != end - start + 1:
                raise RuntimeError('Unexpected model download range')
            destination.write_bytes(response.content)
            return destination
        with ThreadPoolExecutor(max_workers=4) as pool:
            pieces = list(pool.map(part, range(0, size, block)))
        with temporary.open('wb') as output:
            for piece in pieces:
                output.write(piece.read_bytes())
    else:
        with httpx.stream('GET', url, follow_redirects=True, timeout=120) as response:
            response.raise_for_status()
            with temporary.open('wb') as output:
                for chunk in response.iter_bytes(1024 * 1024):
                    output.write(chunk)
    with temporary.open('rb') as handle:
        if hashlib.file_digest(handle, 'sha256').hexdigest() != expected:
            raise RuntimeError('Reader download checksum mismatch; refusing installation')
    temporary.replace(target)
    if size:
        for piece in pieces:
            piece.unlink()


if __name__ == '__main__':
    lock = json.loads((ROOT / 'data/reader_model.lock.json').read_text())
    download(lock['model_url'], ROOT / 'models/reader/model.gguf', lock['model_sha256'], lock['model_bytes'])
    print('Model checksum verified.', flush=True)
    archive = ROOT / '.runtime/reader.zip'
    download(lock['runtime_url'], archive, lock['runtime_sha256'])
    with zipfile.ZipFile(archive) as package:
        destination = (ROOT / '.runtime/reader').resolve()
        for member in package.infolist():
            if not (destination / member.filename).resolve().is_relative_to(destination):
                raise RuntimeError('Unsafe archive member')
        package.extractall(destination)
    print('Pinned CPU reader installed.', flush=True)
    if lock.get('gpu_runtime_url'):
        # The same llama.cpp release built for Vulkan: a discrete GPU runs the reader several times faster.
        archive = ROOT / '.runtime/reader-gpu.zip'
        download(lock['gpu_runtime_url'], archive, lock['gpu_runtime_sha256'])
        with zipfile.ZipFile(archive) as package:
            destination = (ROOT / '.runtime/reader-gpu').resolve()
            for member in package.infolist():
                if not (destination / member.filename).resolve().is_relative_to(destination):
                    raise RuntimeError('Unsafe archive member')
            package.extractall(destination)
        print('GPU reader installed; it is used automatically when a discrete GPU is found.', flush=True)
    print('Run scripts/start_reader.ps1.', flush=True)

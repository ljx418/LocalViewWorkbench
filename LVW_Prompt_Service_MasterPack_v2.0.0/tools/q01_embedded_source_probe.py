#!/usr/bin/env python3
"""Bounded, local-only provenance metadata probe for Q01 candidate discovery.

It never decodes pixels, invokes a model, or writes raw metadata. It reads only
embedded image/container metadata and emits hashed paths/URLs plus counters.
The bound child and private stat-only input manifest are mandatory.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import re
import resource
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
MEDIA_ROOT = Path('/mnt/c/workSpace/VideoWorkLine/testSource').resolve(strict=True)
PRIVATE_PART = '私人图片-单人多视角图'
INDEX = ROOT / 'reports/r0-route-reconciliation-01/q01-blind-preparation-correction-02/holdout-source-url-exclusion-index-01.json'
URL_RE = re.compile(r'https?://[^\s\"\'<>\\]+', re.I)
IMAGE_EXTS = {'.jpg', '.jpeg', '.png', '.webp'}
VIDEO_EXTS = {'.mp4', '.mov', '.mkv', '.avi', '.webm', '.m4v'}
MAX_FILES = 1000
MAX_SOURCE_BYTES = 2_200_000_000
MAX_WALL_SECONDS = 1100
MAX_PER_VIDEO_SECONDS = 3
MAX_VIDEO_PROCESSES = 300
MAX_OUTPUT_BYTES = 2_000_000
FFPROBE = Path('/usr/bin/ffprobe').resolve(strict=True)


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def read_json(path: Path):
    return json.loads(path.read_text(encoding='utf-8'))


def safe_file(path: Path):
    if path.is_symlink() or not path.is_file():
        raise ValueError('symlink or non-file input refused')
    resolved = path.resolve(strict=True)
    if not resolved.is_relative_to(MEDIA_ROOT):
        raise ValueError('input escaped authorized root')
    if PRIVATE_PART in resolved.parts:
        raise ValueError('private subtree input refused')
    return resolved


def metadata_strings(value):
    if isinstance(value, dict):
        for k, v in value.items():
            yield from metadata_strings(k)
            yield from metadata_strings(v)
    elif isinstance(value, (list, tuple)):
        for v in value:
            yield from metadata_strings(v)
    elif isinstance(value, bytes):
        try:
            yield value.decode('utf-8', 'strict')
        except UnicodeDecodeError:
            return
    elif isinstance(value, str):
        yield value


def urls_in(strings):
    found = set()
    for value in strings:
        for raw in URL_RE.findall(value):
            url = raw.rstrip('.,;:!?)]}')
            if len(url) <= 2048:
                found.add(url)
    return found


def image_metadata(path):
    from PIL import Image
    with Image.open(path) as image:
        # getexif/info parse metadata only; no load(), convert(), or pixel access.
        data = list(metadata_strings(image.info))
        try:
            data.extend(metadata_strings(dict(image.getexif())))
        except Exception:
            pass
        return urls_in(data), image.format or 'unknown'


def video_metadata(path, deadline):
    if not FFPROBE.is_file() or FFPROBE.is_symlink():
        raise ValueError('pinned local ffprobe unavailable')
    remaining = max(0.1, min(MAX_PER_VIDEO_SECONDS, deadline - time.monotonic()))
    def cap_file_output():
        resource.setrlimit(resource.RLIMIT_FSIZE, (256_000, 256_000))
    with tempfile.TemporaryFile(mode='w+b') as captured:
        proc = subprocess.Popen(
            [str(FFPROBE), '-v', 'error', '-show_format', '-show_streams', '-of', 'json', str(path)],
            stdin=subprocess.DEVNULL, stdout=captured, stderr=subprocess.DEVNULL,
            env={'PATH': '/usr/bin:/bin', 'LC_ALL': 'C'}, preexec_fn=cap_file_output)
        try:
            proc.wait(timeout=remaining)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=1)
            raise
        captured.seek(0, os.SEEK_END)
        size = captured.tell()
        if size > 256_000:
            raise ValueError('ffprobe metadata output bound exceeded')
        captured.seek(0)
        stdout = captured.read(256_001)
    if len(stdout) > 256_000:
        raise ValueError('ffprobe metadata output bound exceeded')
    if proc.returncode != 0:
        raise ValueError('ffprobe refused or failed')
    value = json.loads(stdout)
    return urls_in(metadata_strings(value)), 'container'


def main(child_path: Path, manifest_path: Path, out_path: Path):
    child = read_json(child_path)
    manifest = read_json(manifest_path)
    if child.get('run_id') != 'S3-Q01-EMBEDDED-META-01' or child.get('stage_id') != 'V0-S3':
        raise ValueError('unexpected child identity')
    if child.get('authorization_id') != 'AUTH-PROGRAM-V1-COMPLETE-03':
        raise ValueError('active parent approval binding required')
    if child.get('manifest_sha256') != sha(manifest_path.read_bytes()):
        raise ValueError('private input manifest changed')
    if child.get('script_sha256') != sha(Path(__file__).read_bytes()):
        raise ValueError('probe script changed')
    if manifest.get('root') != str(MEDIA_ROOT) or manifest.get('private_subtree_excluded') is not True:
        raise ValueError('wrong manifest root/scope')
    files = manifest.get('files')
    if not isinstance(files, list) or len(files) > MAX_FILES:
        raise ValueError('input count exceeds bound')
    sizes = sum(int(item['bytes']) for item in files)
    if sizes > MAX_SOURCE_BYTES:
        raise ValueError('aggregate input size exceeds bound')
    if child.get('input_bytes_cap') != MAX_SOURCE_BYTES or child.get('file_cap') != MAX_FILES:
        raise ValueError('finite input budget mismatch')
    holdouts = read_json(INDEX)['identities']
    holdout_urls = {item['source_url_exact'] for item in holdouts}
    result = {'schema_version': 'lvw.q01.embedded-source-probe/1',
              'run_id': child['run_id'], 'status': 'RUNNING',
              'root_id': 'testSource', 'input_manifest_sha256': sha(manifest_path.read_bytes()),
              'planned_file_count': len(files), 'planned_bytes_upper_bound': sizes,
              'private_subtree_excluded': True, 'image_pixel_decode': False,
              'model_calls': 0, 'gpu_calls': 0, 'network_calls': 0,
              'results': [], 'counts': {'files_seen': 0, 'metadata_errors': 0,
                  'url_bearing_files': 0, 'holdout_url_matches': 0,
                  'image_files': 0, 'video_files': 0, 'video_timeouts': 0}}
    start = time.monotonic()
    deadline = start + MAX_WALL_SECONDS
    total_out = 0
    video_processes = 0
    for item in files:
        if time.monotonic() >= deadline:
            result['status'] = 'BOUNDED_TIMEOUT_PARTIAL'
            break
        rel = Path(item['relative_path'])
        path = safe_file(MEDIA_ROOT / rel)
        st = path.stat()
        if st.st_size != item['bytes'] or st.st_mtime_ns != item['mtime_ns']:
            result['counts']['metadata_errors'] += 1
            continue
        ext = path.suffix.lower()
        result['counts']['files_seen'] += 1
        try:
            if ext in IMAGE_EXTS:
                result['counts']['image_files'] += 1
                urls, _fmt = image_metadata(path)
            elif ext in VIDEO_EXTS:
                if video_processes >= MAX_VIDEO_PROCESSES:
                    result['status'] = 'PROCESS_BOUND_REACHED_PARTIAL'
                    break
                video_processes += 1
                result['counts']['video_files'] += 1
                urls, _fmt = video_metadata(path, deadline)
            else:
                continue
            if urls:
                result['counts']['url_bearing_files'] += 1
                for url in sorted(urls):
                    url_hash = sha(url.encode('utf-8'))
                    match = url in holdout_urls
                    result['counts']['holdout_url_matches'] += int(match)
                    result['results'].append({
                        'relative_path_sha256': sha(rel.as_posix().encode('utf-8')),
                        'media_sha256': None,
                        'media_bytes': st.st_size,
                        'exact_url_sha256': url_hash,
                        'holdout_exact_url_match': match,
                        'source_id': 'source-url-sha256:' + url_hash,
                        'selection_status': 'EXCLUDE' if match else 'UNSELECTED_NEEDS_CONTENT_HASH_AND_LABEL',
                    })
        except subprocess.TimeoutExpired:
            result['counts']['video_timeouts'] += 1
        except Exception:
            result['counts']['metadata_errors'] += 1
        encoded = json.dumps(result, ensure_ascii=False).encode('utf-8')
        total_out = len(encoded)
        if total_out > MAX_OUTPUT_BYTES:
            raise ValueError('aggregate output bound exceeded')
    if result['status'] == 'RUNNING':
        result['status'] = 'COMPLETED_METADATA_ONLY'
    result['video_processes_started'] = video_processes
    result['elapsed_seconds'] = round(time.monotonic() - start, 3)
    result['raw_metadata_persisted'] = False
    result['prompt_text_persisted'] = False
    result['file_content_hashes_computed'] = False
    result['q01_eligibility_claim'] = False
    out_path.parent.mkdir(parents=True, exist_ok=True)
    payload = (json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2) + '\n').encode('utf-8')
    if len(payload) > MAX_OUTPUT_BYTES:
        raise ValueError('aggregate output bound exceeded')
    with out_path.open('xb') as f:
        f.write(payload)
        f.flush()
        os.fsync(f.fileno())


if __name__ == '__main__':
    if len(sys.argv) != 4:
        raise SystemExit('usage: q01_embedded_source_probe.py CHILD MANIFEST OUTPUT')
    main(Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]))

"""End-to-end test of a packaged build using a small public CC0 WebM."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import socket
import subprocess
import tempfile
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

# CC0: https://commons.wikimedia.org/wiki/File:Sample_Flash_Animation.webm
SAMPLE = 'https://raw.githubusercontent.com/duwiw-6/video-downloader/refs/heads/fix/windows-packaging/tests/fixtures/sample.webm'
EXPECTED_SHA1 = 'c00cfa53c295531278af3465fe1b7f2843ad61d1'
EXPECTED_BYTES = 14384


def run_test(executable):
    executable = executable.resolve(strict=True)
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        portable = tmp / 'portable'
        shutil.copytree(executable.parent, portable)
        executable = portable / executable.name
        downloads = tmp / 'videos'
        downloads.mkdir()
        with socket.socket() as sock:
            sock.bind(('127.0.0.1', 0))
            port = sock.getsockname()[1]
        base = f'http://127.0.0.1:{port}'

        def api(path, method='GET', payload=None):
            data = json.dumps(payload).encode() if payload is not None else None
            req = Request(base + path, data=data, method=method,
                          headers={'Content-Type': 'application/json'})
            try:
                with urlopen(req, timeout=120) as response:
                    return json.load(response)
            except HTTPError as exc:
                raise RuntimeError(f'{method} {path}: HTTP {exc.code}: {exc.read().decode()}') from exc

        with tempfile.TemporaryFile() as log:
            started = time.monotonic()
            server = subprocess.Popen([str(executable), '--port', str(port)], cwd=tmp,
                                      stdout=log, stderr=subprocess.STDOUT)
            try:
                deadline = time.monotonic() + 60
                while True:
                    if server.poll() is not None:
                        raise RuntimeError(f'Server exited with {server.returncode}')
                    try:
                        assert api('/api/health') == {'status': 'ok'}
                        break
                    except (URLError, TimeoutError):
                        if time.monotonic() >= deadline:
                            raise
                        time.sleep(0.25)
                api('/api/settings', 'PATCH', {'embed_thumbnail': False, 'write_metadata': False,
                                               'write_subtitles': False, 'output_dir': str(downloads)})
                info = api('/api/probe', 'POST', {'url': SAMPLE})
                assert info['title'] and info['formats'], info
                print('PROBE OK:', info['title'], 'formats:', len(info['formats']), flush=True)
                task = api('/api/tasks', 'POST', {'url': SAMPLE, 'format_id': info['formats'][0]['format_id'],
                                                 'metadata': False, 'output_dir': str(downloads)})
                task_id = task['id']
                print('TASK CREATED:', task_id, flush=True)
                deadline = time.monotonic() + 180
                last = None
                while time.monotonic() < deadline:
                    task = api('/api/tasks/' + task_id)
                    if task['status'] != last:
                        last = task['status']
                        print('TASK STATUS:', last, 'progress:', task['progress'], flush=True)
                    if last in ('failed', 'canceled', 'paused'):
                        diagnostic = subprocess.run(
                            [str(executable), '--_yt-dlp', '--verbose', '--newline', '--no-playlist',
                             '--retries', '3', '--fragment-retries', '3', '-f', f'all[format_id={json.dumps(task["format_id"])}]',
                             '-o', str(downloads / '%(title).180B [%(id)s].%(ext)s'), SAMPLE],
                            cwd=tmp, capture_output=True, text=True, encoding='utf-8',
                            errors='replace', timeout=90)
                        print('DIRECT CLI EXIT:', diagnostic.returncode, flush=True)
                        print(diagnostic.stdout[-5000:], diagnostic.stderr[-5000:], flush=True)
                        raise RuntimeError(f'Download did not finish: {task}')
                    if last == 'completed':
                        break
                    time.sleep(0.5)
                else:
                    raise TimeoutError('Download did not finish in 180 seconds')
                assert task['progress'] == 100, task
                files = list(downloads.glob('*.webm'))
                assert len(files) == 1, list(downloads.iterdir())
                video = files[0].read_bytes()
                assert len(video) == EXPECTED_BYTES, len(video)
                assert hashlib.sha1(video).hexdigest() == EXPECTED_SHA1, 'SHA-1 mismatch'
                assert video.startswith(b'\x1a\x45\xdf\xa3'), 'Invalid WebM header'
                history = json.loads((portable / 'config' / 'history.json').read_text(encoding='utf-8'))
                assert any(item['id'] == task_id and item['status'] == 'completed' for item in history)
                print('DOWNLOAD OK:', len(video), 'bytes, SHA-1:', EXPECTED_SHA1, 'seconds:', round(time.monotonic()-started, 2), flush=True)
            finally:
                if server.poll() is None:
                    server.terminate()
                    try:
                        server.wait(timeout=10)
                    except subprocess.TimeoutExpired:
                        server.kill()
                        server.wait(timeout=10)
                log.seek(0)
                print(log.read().decode('utf-8', errors='replace'))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('executable', type=Path)
    run_test(parser.parse_args().executable)

"""Exercise the actual executable from a directory outside the repository."""
import argparse
import json
from pathlib import Path
import socket
import subprocess
import tempfile
import time
from urllib.error import URLError
from urllib.request import urlopen


def smoke(executable: Path):
    executable = executable.resolve(strict=True)
    with tempfile.TemporaryDirectory() as cwd:
        # The child command must start yt-dlp and not the web server again.
        cli = subprocess.run([str(executable), '--_yt-dlp', '--version'],
                             cwd=cwd, capture_output=True, text=True, timeout=60, check=True)
        assert cli.stdout.strip(), 'yt-dlp returned no version'
        print('Bundled yt-dlp:', cli.stdout.strip())
        with socket.socket() as sock:
            sock.bind(('127.0.0.1', 0))
            port = sock.getsockname()[1]
        with tempfile.TemporaryFile() as log:
            server = subprocess.Popen([str(executable), '--host', '127.0.0.1', '--port', str(port)],
                                      cwd=cwd, stdout=log, stderr=subprocess.STDOUT)
            try:
                base = f'http://127.0.0.1:{port}'
                def get(path):
                    with urlopen(base+path, timeout=3) as response:
                        assert response.status == 200, path
                        return response.read()
                deadline = time.monotonic() + 60
                while True:
                    if server.poll() is not None:
                        raise RuntimeError(f'Server exited with {server.returncode}')
                    try:
                        assert json.loads(get('/api/health')) == {'status': 'ok'}
                        break
                    except (URLError, TimeoutError):
                        if time.monotonic() >= deadline:
                            raise
                        time.sleep(.25)
                assert b'<html' in get('/').lower()
                assert get('/static/style.css')
                assert get('/static/app.js')
                assert isinstance(json.loads(get('/api/tasks')), list)
                settings = json.loads(get('/api/settings'))
                assert Path(settings['output_dir']).resolve() == executable.parent / 'downloads'
                assert (executable.parent / 'config').is_dir()
                print('Health, UI assets, tasks and settings: OK')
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
    smoke(parser.parse_args().executable)

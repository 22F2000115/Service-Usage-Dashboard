import os
import shutil
import signal
import socket
import subprocess
import sys
import time
import urllib.request
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BACKEND = ROOT / 'backend'
FRONTEND = ROOT / 'frontend'
VENV = BACKEND / '.venv'
BACKEND_URL = 'http://127.0.0.1:5000/api/usage'


def port_in_use(port):
    for family, host in ((socket.AF_INET, '127.0.0.1'), (socket.AF_INET6, '::1')):
        try:
            with socket.socket(family, socket.SOCK_STREAM) as s:
                s.settimeout(0.2)
                if s.connect_ex((host, port)) == 0:
                    return True
        except OSError:
            pass
    return False


def find_free_port(start=5173):
    port = start
    while port < start + 20:
        if not port_in_use(port):
            return port
        port += 1
    return start


def get_venv_python():
    if os.name == 'nt':
        return VENV / 'Scripts' / 'python.exe'
    return VENV / 'bin' / 'python'


def ensure_backend_setup(venv_python):
    if not venv_python.exists():
        print('Creating Python virtual environment...')
        subprocess.run([sys.executable, '-m', 'venv', str(VENV)], check=True)

    check = subprocess.run(
        [str(venv_python), '-c', 'import flask, flask_cors, pytest'],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    if check.returncode != 0:
        print('Installing backend dependencies...')
        subprocess.run(
            [str(venv_python), '-m', 'pip', 'install', '-r', 'requirements.txt'],
            cwd=BACKEND,
            check=True,
        )


def ensure_frontend_setup(npm_cmd):
    if not (FRONTEND / 'node_modules').exists():
        print('Installing frontend dependencies...')
        subprocess.run([npm_cmd, 'install'], cwd=FRONTEND, check=True)


def wait_for_url(url, timeout=15, process=None):
    deadline = time.time() + timeout
    while time.time() < deadline:
        if process is not None and process.poll() is not None:
            return False
        try:
            with urllib.request.urlopen(url, timeout=1):
                return True
        except Exception:
            time.sleep(0.4)
    return False


def stop_process(proc):
    if proc is None or proc.poll() is not None:
        return
    if os.name == 'nt':
        subprocess.run(
            ['taskkill', '/PID', str(proc.pid), '/T', '/F'],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    else:
        try:
            os.killpg(proc.pid, signal.SIGTERM)
            proc.wait(timeout=5)
        except Exception:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except Exception:
                pass


def main():
    npm_cmd = shutil.which('npm')
    if not npm_cmd:
        print('Error: npm not found. Please install Node.js and try again.')
        sys.exit(1)

    venv_python = get_venv_python()
    ensure_backend_setup(venv_python)
    ensure_frontend_setup(npm_cmd)

    frontend_port = find_free_port(5173)
    frontend_url = f'http://localhost:{frontend_port}'

    popen_kwargs = {} if os.name == 'nt' else {'start_new_session': True}

    backend_proc = None
    frontend_proc = None

    try:
        print(f'Starting Flask API (port 5000) and Vite frontend (port {frontend_port})...')
        backend_proc = subprocess.Popen([str(venv_python), 'app.py'], cwd=BACKEND, **popen_kwargs)
        frontend_proc = subprocess.Popen(
            [npm_cmd, 'run', 'dev', '--', '--port', str(frontend_port), '--strictPort'],
            cwd=FRONTEND,
            **popen_kwargs,
        )

        if not wait_for_url(BACKEND_URL, process=backend_proc):
            raise RuntimeError(f'Flask API did not become ready at {BACKEND_URL}.')
        if not wait_for_url(frontend_url, process=frontend_proc):
            raise RuntimeError(f'Vite frontend did not become ready at {frontend_url}.')

        webbrowser.open(frontend_url)
        print(f'\nDashboard running at {frontend_url}')
        print('Press Ctrl+C to stop both servers.\n')

        while True:
            if backend_proc.poll() is not None or frontend_proc.poll() is not None:
                break
            time.sleep(0.5)
    except KeyboardInterrupt:
        print('\nStopping servers...')
    except (OSError, RuntimeError) as error:
        print(f'Error: {error}', file=sys.stderr)
        sys.exit(1)
    finally:
        stop_process(frontend_proc)
        stop_process(backend_proc)
        print('Stopped.')


if __name__ == '__main__':
    main()

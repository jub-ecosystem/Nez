from flask import Flask, render_template, request, redirect, url_for, jsonify
import os
import json
import signal
import subprocess
from typing import Optional, List
import shlex
from sdk import generate_docker_commands

APP_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECTS_DIR = os.path.join(APP_DIR, "projects")

app = Flask(__name__)


# -------------------------
# Process helper functions
# -------------------------
PID_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'logs', 'bg.pid')
CONTAINERS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'logs', 'containers.json')


def _read_pid() -> Optional[int]:
    try:
        if not os.path.exists(PID_FILE):
            return None
        s = open(PID_FILE, 'r', encoding='utf-8').read().strip()
        if not s:
            return None
        return int(s)
    except Exception:
        return None


def _is_running(pid: int) -> bool:
    try:
        if os.name == 'nt':
            # Use tasklist to check if pid exists (works on Windows)
            completed = subprocess.run(['tasklist', '/FI', f'PID eq {pid}'], capture_output=True, text=True)
            out = completed.stdout + completed.stderr
            # If the pid is present, the output will contain the PID number
            return str(pid) in out
        else:
            # Unix-like: signal 0 to test existence
            os.kill(pid, 0)
            return True
    except Exception:
        return False


def _kill_pid(pid: int) -> bool:
    try:
        if os.name == 'nt':
            # Force terminate on Windows
            completed = subprocess.run(['taskkill', '/PID', str(pid), '/F'], capture_output=True, text=True)
            return completed.returncode == 0
        else:
            os.kill(pid, signal.SIGTERM)
            return True
    except Exception:
        return False




def list_projects():
    if not os.path.isdir(PROJECTS_DIR):
        return []
    return [d for d in os.listdir(PROJECTS_DIR) if os.path.isdir(os.path.join(PROJECTS_DIR, d))]


def list_default_cfgs():
    cfg_dir = os.path.join(APP_DIR, 'casos_uso', 'cfg-files')
    if not os.path.isdir(cfg_dir):
        return []
    return [f for f in os.listdir(cfg_dir) if os.path.isfile(os.path.join(cfg_dir, f))]


def read_state(project_name: str):
    path = os.path.join(PROJECTS_DIR, project_name, "state.json")
    if not os.path.isfile(path):
        return []
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return []


def list_cfgs(project_name: str):
    cfg_dir = os.path.join(PROJECTS_DIR, project_name, "cfg-files")
    if not os.path.isdir(cfg_dir):
        return []
    return [f for f in os.listdir(cfg_dir) if os.path.isfile(os.path.join(cfg_dir, f))]


def run_docker_commands_capture(commands: List[List[str]]) -> dict:
    """Run list of docker commands and capture stdout/stderr and return structured result."""
    results = []
    all_ok = True
    for i, args_list in enumerate(commands, start=1):
        display_cmd = " ".join(shlex.quote(part) for part in args_list)
        try:
            proc = subprocess.run(args_list, capture_output=True, text=True)
            ok = proc.returncode == 0
            if not ok:
                all_ok = False
            results.append({
                "cmd": display_cmd,
                "returncode": proc.returncode,
                "stdout": proc.stdout,
                "stderr": proc.stderr,
            })
        except FileNotFoundError:
            # docker not found; try to handle common docker run -d IMAGE [cmd] via API socket
            try:
                if len(args_list) >= 3 and args_list[0] == 'docker' and args_list[1] == 'run':
                    # parse simple form: docker run [-d] [image] [cmd...]
                    flags = []
                    rest = []
                    for a in args_list[2:]:
                        if a.startswith('-'):
                            flags.append(a)
                        else:
                            rest.append(a)
                    detach = '-d' in flags or '--detach' in flags
                    if rest:
                        image = rest[0]
                        cmd = rest[1:] if len(rest) > 1 else None
                        api_res = _docker_api_create_and_start(image, cmd if cmd else None)
                        if api_res.get('id'):
                            all_ok = all_ok and True
                            results.append({"cmd": display_cmd, "api": api_res})
                        else:
                            all_ok = False
                            results.append({"cmd": display_cmd, "error": api_res})
                    else:
                        all_ok = False
                        results.append({"cmd": display_cmd, "error": "could not parse image"})
                else:
                    all_ok = False
                    results.append({"cmd": display_cmd, "error": "docker not found in PATH"})
            except Exception as e:
                all_ok = False
                results.append({"cmd": display_cmd, "error": str(e)})
        except Exception as e:
            all_ok = False
            results.append({
                "cmd": display_cmd,
                "error": str(e),
            })

    return {"ok": all_ok, "results": results}


def _ensure_logs_dir():
    logs_dir = os.path.dirname(PID_FILE)
    os.makedirs(logs_dir, exist_ok=True)


def save_container_ids(ids: List[str]):
    try:
        _ensure_logs_dir()
        with open(CONTAINERS_FILE, 'w', encoding='utf-8') as f:
            json.dump({'containers': ids}, f)
    except Exception:
        pass


def load_container_ids() -> List[str]:
    try:
        if not os.path.isfile(CONTAINERS_FILE):
            return []
        with open(CONTAINERS_FILE, 'r', encoding='utf-8') as f:
            data = json.load(f)
            return data.get('containers', [])
    except Exception:
        return []


def _docker_api_delete_container(cid: str) -> dict:
    """Try to remove a container by calling Docker Engine API over the unix socket.
    Returns a dict with result info.
    """
    sock_path = '/var/run/docker.sock'
    if not os.path.exists(sock_path):
        return {'id': cid, 'error': 'docker socket not found'}
    try:
        import socket
        # build HTTP DELETE request
        req = f"DELETE /containers/{cid}?force=1 HTTP/1.1\r\nHost: localhost\r\nConnection: close\r\n\r\n"
        s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        s.connect(sock_path)
        s.sendall(req.encode('utf-8'))
        # read response
        resp = b''
        while True:
            chunk = s.recv(4096)
            if not chunk:
                break
            resp += chunk
        s.close()
        # parse status
        try:
            header = resp.split(b"\r\n", 1)[0].decode('utf-8', errors='ignore')
            parts = header.split(' ')
            status = int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else None
        except Exception:
            status = None
        return {'id': cid, 'status': status, 'raw': resp.decode('utf-8', errors='ignore')}
    except Exception as e:
        return {'id': cid, 'error': str(e)}


def _docker_api_create_and_start(image: str, cmd_list: Optional[List[str]] = None) -> dict:
    sock_path = '/var/run/docker.sock'
    if not os.path.exists(sock_path):
        return {'error': 'docker socket not found'}
    try:
        import socket, json
        # create container
        create_body = {'Image': image}
        if cmd_list:
            create_body['Cmd'] = cmd_list
        body_bytes = json.dumps(create_body).encode('utf-8')
        req = b"POST /containers/create HTTP/1.1\r\nHost: localhost\r\nContent-Type: application/json\r\nContent-Length: " + str(len(body_bytes)).encode('utf-8') + b"\r\nConnection: close\r\n\r\n" + body_bytes
        s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        s.connect(sock_path)
        s.sendall(req)
        resp = b''
        while True:
            chunk = s.recv(4096)
            if not chunk:
                break
            resp += chunk
        s.close()
        # parse response body
        parts = resp.split(b"\r\n\r\n", 1)
        header_bytes = parts[0] if len(parts) > 0 else b''
        body = parts[1] if len(parts) > 1 else b''
        headers = header_bytes.decode('utf-8', errors='ignore')
        # handle chunked transfer encoding
        if 'Transfer-Encoding: chunked' in headers:
            # decode chunked body
            def _decode_chunked(b):
                out = b''
                i = 0
                while i < len(b):
                    # read until CRLF
                    j = b.find(b'\r\n', i)
                    if j == -1:
                        break
                    size_hex = b[i:j].decode('utf-8', errors='ignore').strip()
                    try:
                        size = int(size_hex, 16)
                    except Exception:
                        break
                    if size == 0:
                        break
                    i = j + 2
                    out += b[i:i+size]
                    i = i + size + 2
                return out
            try:
                body_decoded = _decode_chunked(body)
            except Exception:
                return {'error': 'failed to decode chunked body', 'raw': resp.decode('utf-8', errors='ignore')}
        else:
            body_decoded = body
        try:
            data = json.loads(body_decoded.decode('utf-8', errors='ignore'))
            cid = data.get('Id') or data.get('Id')
        except Exception:
            return {'error': 'failed to parse create response', 'raw': resp.decode('utf-8', errors='ignore')}
        if not cid:
            return {'error': 'no id returned', 'raw': resp.decode('utf-8', errors='ignore')}

        # start container
        s2 = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        start_req = f"POST /containers/{cid}/start HTTP/1.1\r\nHost: localhost\r\nConnection: close\r\n\r\n".encode('utf-8')
        s2.connect(sock_path)
        s2.sendall(start_req)
        resp2 = b''
        while True:
            chunk = s2.recv(4096)
            if not chunk:
                break
            resp2 += chunk
        s2.close()
        # parse status
        header = resp2.split(b"\r\n", 1)[0].decode('utf-8', errors='ignore')
        parts = header.split(' ')
        status = int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else None
        return {'id': cid, 'status': status, 'create_raw': resp.decode('utf-8', errors='ignore'), 'start_raw': resp2.decode('utf-8', errors='ignore')}
    except Exception as e:
        return {'error': str(e)}


def _remove_container(cid: str) -> dict:
    """Remove a container by id. Try docker CLI first, then Docker API over unix socket as fallback."""
    try:
        completed = subprocess.run(['docker', 'rm', '-f', cid], capture_output=True, text=True)
        return {"id": cid, "returncode": completed.returncode, "stdout": completed.stdout, "stderr": completed.stderr}
    except FileNotFoundError:
        # docker binary not found, try unix socket API
        return _docker_api_delete_container(cid)
    except Exception as e:
        return {"id": cid, "error": str(e)}


@app.route('/project/<project_name>/run', methods=['POST'])
def project_run(project_name: str):
    """Execute the docker commands generated by a project's cfg file (POST: {'cfg': '<name>'})."""
    cfg = None
    if request.is_json:
        data = request.get_json()
        cfg = data.get('cfg')
    else:
        cfg = request.form.get('cfg')

    if not cfg:
        return jsonify({"ok": False, "msg": "cfg parameter required"}), 400

    cfg_path = cfg if os.path.isabs(cfg) else os.path.join(PROJECTS_DIR, project_name, 'cfg-files', cfg)
    if not os.path.isfile(cfg_path):
        return jsonify({"ok": False, "msg": "cfg not found", "path": cfg_path}), 404

    cmds = generate_docker_commands(cfg_path)
    if not cmds:
        return jsonify({"ok": False, "msg": "No docker commands generated from cfg"}), 400

    # attempt to run them and capture output
    res = run_docker_commands_capture(cmds)
    # look for container IDs in stdout of results (common when running 'docker run -d ...')
    created = []
    for r in res.get('results', []):
        out = r.get('stdout') or ''
        # docker typically returns container id (long hex) on successful `docker run -d`
        for line in out.splitlines():
            line = line.strip()
            if line and all(c in '0123456789abcdef' for c in line.lower()) and len(line) >= 12:
                created.append(line)
    if created:
        # persist container ids (append to existing list)
        existing = load_container_ids()
        merged = existing + [c for c in created if c not in existing]
        save_container_ids(merged)
    if res.get('ok'):
        return jsonify({"ok": True, "msg": "Contenedores iniciados correctamente", "details": res['results']})
    else:
        return jsonify({"ok": False, "msg": "Error al ejecutar algunos comandos", "details": res['results']}), 500


@app.route("/")
def index():
    projects = list_projects()
    cfgs = list_default_cfgs()
    return render_template("index.html", projects=projects, cfgs=cfgs)


@app.route("/project/<project_name>")
def project_view(project_name: str):
    projects = list_projects()
    if project_name not in projects:
        return redirect(url_for('index'))

    state = read_state(project_name)
    cfgs = list_cfgs(project_name)
    selected_cfg = request.args.get('cfg')
    commands = None
    cfg_path_display = None
    if selected_cfg:
        # build path
        cfg_path = selected_cfg
        if not os.path.isabs(cfg_path):
            cfg_path = os.path.join(PROJECTS_DIR, project_name, 'cfg-files', selected_cfg)
        if os.path.isfile(cfg_path):
            commands_lists = generate_docker_commands(cfg_path)
            # convert lists to strings for display
            commands = [" ".join(c) for c in commands_lists]
            cfg_path_display = cfg_path

    return render_template(
        "project.html",
        projects=projects,
        project_name=project_name,
        state=state,
        cfgs=cfgs,
        selected_cfg=selected_cfg,
        commands=commands,
        cfg_path_display=cfg_path_display,
    )


@app.route("/project/<project_name>/commands.json")
def project_commands_json(project_name: str):
    cfg = request.args.get('cfg')
    if not cfg:
        return jsonify({"error": "cfg parameter required"}), 400
    cfg_path = cfg if os.path.isabs(cfg) else os.path.join(PROJECTS_DIR, project_name, 'cfg-files', cfg)
    if not os.path.isfile(cfg_path):
        return jsonify({"error": "cfg not found", "path": cfg_path}), 404
    cmds = generate_docker_commands(cfg_path)
    # return as array of string commands
    return jsonify({"cfg": cfg, "path": cfg_path, "commands": [" ".join(c) for c in cmds]})


@app.route('/process_info')
def process_info():
    """Return JSON with PID and running status (from logs/bg.pid)."""
    pid = _read_pid()
    if not pid:
        # If there's no background PID file, consider the current process (the webapp) as running
        cur = os.getpid()
        return jsonify({"pid": cur, "running": True})
    running = _is_running(pid)
    return jsonify({"pid": pid, "running": running})


@app.route('/process_kill', methods=['POST'])
def process_kill():
    """Attempt to kill the PID stored in logs/bg.pid. Returns JSON result."""
    pid = _read_pid()
    if not pid:
        # Even if no PID file, still attempt to stop recorded containers
        conts = load_container_ids()
        if conts:
            results = []
            for cid in conts:
                res = _remove_container(cid)
                results.append(res)
            # remove containers file
            try:
                os.remove(CONTAINERS_FILE)
            except Exception:
                pass
            return jsonify({"ok": True, "msg": "Containers removed (no pid).", "details": results})
        return jsonify({"ok": False, "msg": "No PID file found."}), 400

    if not _is_running(pid):
        # remove stale pid file
        try:
            os.remove(PID_FILE)
        except Exception:
            pass
        return jsonify({"ok": False, "msg": f"Process {pid} is not running."}), 400

    ok = _kill_pid(pid)
    if ok:
        try:
            os.remove(PID_FILE)
        except Exception:
            pass
        # after killing process, try to stop recorded containers as well
        conts = load_container_ids()
        cont_results = []
        if conts:
            for cid in conts:
                res = _remove_container(cid)
                cont_results.append(res)
            try:
                os.remove(CONTAINERS_FILE)
            except Exception:
                pass
        return jsonify({"ok": True, "msg": f"Process {pid} terminated.", "containers": cont_results})
    else:
        return jsonify({"ok": False, "msg": f"Failed to terminate process {pid}."}), 500


if __name__ == "__main__":
    # Run the dev server on port 8080 by default (changed from 5000)
    # bind to 0.0.0.0 so the container port is exposed to the host
    app.run(debug=True, host='0.0.0.0', port=8080)

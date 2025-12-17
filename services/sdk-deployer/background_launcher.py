"""
Small helper to launch a Python script detached on Windows and write PID/logs.
Usage:
  python background_launcher.py webapp.py
This will start the script detached and write logs/bg_stdout.log, logs/bg_stderr.log and bg.pid
"""
import subprocess
import sys
import os

DETACHED_PROCESS = 0x00000008
CREATE_NEW_PROCESS_GROUP = 0x00000200


def start_detached(script_path, python_exe='python'):
    logs_dir = os.path.join(os.getcwd(), 'logs')
    os.makedirs(logs_dir, exist_ok=True)
    stdout_path = os.path.join(logs_dir, 'bg_stdout.log')
    stderr_path = os.path.join(logs_dir, 'bg_stderr.log')

    out = open(stdout_path, 'a')
    err = open(stderr_path, 'a')

    proc = subprocess.Popen([python_exe, script_path], stdout=out, stderr=err,
                            creationflags=DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP,
                            cwd=os.getcwd())
    pid_path = os.path.join(logs_dir, 'bg.pid')
    with open(pid_path, 'w') as f:
        f.write(str(proc.pid))
    print(f"Started {script_path} as PID={proc.pid}. Logs: {stdout_path}, {stderr_path}")
    return proc.pid


if __name__ == '__main__':
    if len(sys.argv) < 2:
        print('Usage: python background_launcher.py <script.py> [python_exe]')
        sys.exit(1)
    script = sys.argv[1]
    python_exe = sys.argv[2] if len(sys.argv) > 2 else 'python'
    if not os.path.exists(script):
        print(f"Script not found: {script}")
        sys.exit(1)
    start_detached(script, python_exe)
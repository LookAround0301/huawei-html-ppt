"""Run the complete local regression suite from any working directory."""
import os
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / 'skills' / 'huawei-html-ppt' / 'scripts'


def main():
    node = shutil.which('node')
    if not node:
        sys.exit('完整检查需要 Node.js 18 或更新版本。仅检查 Python 可运行 python -B -m unittest discover -s tests')
    python = [sys.executable, '-B', '-X', 'utf8']
    commands = [
        [*python, '-m', 'unittest', 'discover', '-s', 'tests'],
        [*python, SCRIPTS / 'route_request.py', '--self-test'],
        [node, '--test', *sorted((ROOT / 'tests').glob('test_*.cjs'))],
        [*python, SCRIPTS / 'check_package.py'],
    ]
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1', PYTHONUTF8='1')
    for command in commands:
        result = subprocess.run(command, cwd=ROOT, env=env)
        if result.returncode:
            sys.exit(result.returncode)


if __name__ == '__main__':
    main()

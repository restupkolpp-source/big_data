"""python run.py — установка окружений и выполнение ноутбука на CPU."""
import os
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
BASE = ROOT.parent / '_work'
BOOK = ROOT / 'Лабораторная работа 8.ipynb'


def interpreter(env):
    return BASE / env / ('Scripts/python.exe' if os.name == 'nt' else 'bin/python')


def setup():
    uv = shutil.which('uv')
    if not uv:
        raise SystemExit('Установите uv командой python -m pip install uv')
    for env in ('lab08','attack08','mostly08','flower08'):
        py = interpreter(env)
        if not py.exists():
            subprocess.run([uv,'venv','--python','3.11',str(BASE/env)], check=True)
        suffix = '' if env == 'lab08' else '-' + env
        subprocess.run([uv,'pip','install','--python',str(py),'-r',str(ROOT/f'requirements{suffix}.txt')],check=True)
        subprocess.run([uv,'pip','check','--python',str(py)],check=True)


def stage(env, script):
    out = BASE/'lab08_data'/f'{script}.log'
    with out.open('w', encoding='utf-8') as f:
        proc = subprocess.run([str(interpreter(env)), '-u', str(ROOT/f'{script}.py')], cwd=ROOT,
                              stdout=f, stderr=subprocess.STDOUT, env={**os.environ,'PYTHONUTF8':'1'})
    if proc.returncode:
        raise RuntimeError(out.read_text(encoding='utf-8')[-2500:])
    print(script, '✓')


def execute():
    import nbformat
    from nbclient import NotebookClient
    os.chdir(ROOT)
    os.environ['PATH'] = str(interpreter('lab08').parent) + os.pathsep + os.environ['PATH']
    book = nbformat.read(BOOK, as_version=4)
    client = NotebookClient(book, timeout=1800, kernel_name='python3')
    client.on_cell_start = lambda cell, cell_index: print('Ячейка',cell_index+1,flush=True)
    client.execute()
    nbformat.validate(book)
    nbformat.write(book, BOOK)


if __name__ == '__main__':
    if '--execute' in sys.argv:
        execute()
    else:
        setup()
        subprocess.run([str(interpreter('lab08')),str(ROOT/'run.py'),'--execute'],check=True,
                       env={**os.environ,'PYTHONUTF8':'1'})

import html
import json
import subprocess
import threading
import time
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

state = ('Starting...', '')


def k(*args):
    return subprocess.check_output(['kubectl', '--request-timeout=8s', *args], text=True)


def collect():
    global state
    while True:
        try:
            sections = [k('get', *args) for args in [
                ('nodes',), ('sparkapplications',), ('flinkdeployments',),
                ('hpa',), ('pods', '-A')]]
            metrics = {}
            for node in ['accidents06-worker', 'accidents06-worker2']:
                stats = json.loads(k('get', '--raw', '/api/v1/nodes/'+node+'/proxy/stats/summary'))['node']
                for key, value in [('cpu', stats['cpu']['usageNanoCores']/1e9),
                                   ('memory', stats['memory']['workingSetBytes']),
                                   ('rx_bytes_total', stats['network']['rxBytes'])]:
                    metrics[key + '{node="' + node + '"}'] = value
            path = Path('/results/test.json')
            if path.exists():
                metrics.update(json.loads(path.read_text()))
            for line in k('logs', 'cards-driver').splitlines():
                if line.startswith('RESULT '):
                    metrics.update(json.loads(line[7:]))
            state = (sections, ''.join(f'lab6_{key} {v}\n' for key, v in metrics.items()))
        except Exception as exc:
            print(exc, flush=True)
        time.sleep(5)


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        sections, metrics = state
        if self.path == '/metrics':
            page = metrics
            content = 'text/plain; version=0.0.4'
        else:
            content = 'text/html; charset=utf-8'
            page = """<meta charset=utf-8><meta http-equiv=refresh content=15>
<style>body{background:#f1f5f9;color:#152940;font:16px Arial;margin:26px auto;max-width:1180px}
pre{background:white;border-left:4px solid #14877b;padding:14px;font:14px/1.5 monospace;overflow:auto}
h2{font-size:17px;margin:17px 0 0;color:#12695e}</style>
<h1>ДТП · Kubernetes / accidents06</h1>"""
            if isinstance(sections, list):
                for title, text in zip(['Узлы', 'Spark', 'Flink', 'Масштабирование KEDA', 'Поды'], sections):
                    page += f'<h2>{title}</h2><pre>{html.escape(text)}</pre>'
        self.send_response(200 if metrics else 503)
        self.send_header('Content-Type', content)
        self.end_headers()
        self.wfile.write(page.encode())


threading.Thread(target=collect, daemon=True).start()
ThreadingHTTPServer(('', 8080), Handler).serve_forever()

import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import redis
from confluent_kafka import Producer
from model import sample, score, means, features, np

db = redis.Redis(host='redis', socket_timeout=1)
db.hset('means', mapping=means)
producer = Producer({'bootstrap.servers': 'kafka:9092'})
cards = sample()


class API(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, body, status=200):
        raw = json.dumps(body).encode()
        self.send_response(status)
        self.send_header('Content-Length', str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        self.reply({'pod': os.environ['HOSTNAME'], 'ready': db.ping()})

    def do_POST(self):
        if self.path == '/replay':
            for i, card in enumerate(cards):
                producer.produce('cards', key=str(i), value=json.dumps(card))
            return self.reply({'pending': producer.flush(20)})
        try:
            row = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
            x = features(row, db.hget('means', row['reg_code']))
            risk = float(score(np.asarray([x], dtype='float32'))[0])
            self.reply({'risk': risk, 'pod': os.environ['HOSTNAME']})
        except (ValueError, KeyError, TypeError):
            self.reply({'error': 'invalid card'}, 422)


ThreadingHTTPServer(('', 8080), API).serve_forever()

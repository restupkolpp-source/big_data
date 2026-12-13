import json
import time
import numpy as np
import onnxruntime as ort
import redis

db = redis.Redis(host='redis', decode_responses=True, socket_timeout=5)
means = json.load(open('means.json'))
options = ort.SessionOptions()
options.intra_op_num_threads = 1
session = ort.InferenceSession('risk.onnx', options)
version = 'risk-v1'


def decode(raw):
    try:
        e = json.loads(raw)
        if (isinstance(e['id'], str) and e['id'] and e['region'] in means
                and all(type(e[k]) is int for k in ('hour', 'cars', 'ts', 'sent'))
                and 0 <= e['hour'] < 24 and 0 <= e['cars'] <= 100
                and e['ts'] > 0 and e['sent'] > 0):
            return e
    except (ValueError, KeyError, TypeError):
        pass


def predict(rows):
    x = np.asarray([[h < 6 or h >= 22, h, n, avg] for h, n, avg in rows], dtype=np.float32)
    return session.run(None, {'X': x})[1][:, 1]


def retry(func):
    for i in range(4):
        try:
            return func()
        except (redis.RedisError, OSError) as exc:
            print('retry', i, exc)
            if i == 3:
                raise
            time.sleep(.1 * 2**i)

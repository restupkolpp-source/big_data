import csv
import json
import time
import uuid
import numpy as np
from confluent_kafka import Producer
from common import db, means

run = uuid.uuid4().hex[:12]
sample = list(csv.reader(open('sample.csv')))[1:]
sent = {}
base = 1800000000


def wait(condition, seconds=150):
    until = time.monotonic() + seconds
    while not condition():
        if time.monotonic() > until:
            raise TimeoutError(condition.__name__)
        time.sleep(.1)


def send(label, i, ts, scale=1):
    region, hour, cars = sample[i]
    key = run + ':' + label
    event = dict(id=key, region=region, hour=int(hour), cars=int(cars)*scale,
                 ts=ts, sent=time.time_ns() // 1000)
    producer.produce('events', json.dumps(event))
    producer.poll(0)
    sent[key] = event
    return key


def percent(values):
    return np.percentile(values, [50, 95, 99]).round(4).tolist()


def load(name, rate, count, linger):
    global producer
    producer = Producer({'bootstrap.servers': 'kafka:9092', 'linger.ms': linger,
                         'enable.idempotence': True})
    producer.list_topics(timeout=15)
    # Establish the idempotent producer session before measuring steady-state.
    probe = send(name + '-probe', 0, base)
    assert producer.flush(15) == 0
    wait(lambda: db.hexists('online', probe))
    print(name, 'first event ms', (int(db.hget('online', probe).split(',')[0])-sent[probe]['sent'])/1000)
    start = time.monotonic()
    keys = []
    for i in range(count):
        time.sleep(max(0, start + i / rate - time.monotonic()))
        keys.append(send(name + str(i), i, base + i // 10 - (3 if i % 7 == 0 else 0)))
    assert producer.flush(10) == 0
    wait(lambda: db.hexists('online', keys[-1]))
    elapsed = time.monotonic() - start
    values = db.hmget('online', keys)
    arr = np.array([v.split(',')[:-1] for v in values], dtype=float)
    latency = (arr[:, 0] - [sent[k]['sent'] for k in keys]) / 1000
    result = percent(latency)
    print(name, 'events/s', round(count / elapsed, 1), 'p50/p95/p99 ms', result,
          'feature', percent((arr[:, 4]-arr[:, 3])/1000),
          'onnx', percent((arr[:, 5]-arr[:, 4])/1000),
          'to consumer', percent((arr[:, 3]-[sent[k]['sent'] for k in keys])/1000))
    db.hset('metrics', 'p99', result[2])
    return keys, float(np.percentile(latency, 99))


def psi(values):
    counts = np.histogram(values, [-np.inf, 1, 2, 3, 4, np.inf])[0] + .5
    return counts / counts.sum()


wait(lambda: db.exists('ready') and db.exists('features'))
print('run', run)
load('warm', 100, 100, 0)
load('baseline', 100, 1000, 30)
normal, p99 = load('normal', 100, 1000, 0)
peak, peak99 = load('peak', 200, 1000, 0)
wait(lambda: db.hexists('spark', peak[-1]))
audit = db.hmget('spark', normal)
fast = db.hmget('online', normal)
print('Spark ms', percent([(int(v.split(',')[0])-sent[k]['sent'])/1000 for k,v in zip(normal,audit)]))
skew = max(abs(float(v.split(',')[2])-means[sent[k]['region']]) for k,v in zip(normal, fast))
delta = max(abs(float(a.split(',')[1])-float(b.split(',')[1])) for a,b in zip(audit, fast))
print('max feature skew', skew, 'max score delta', delta)
assert skew < 1e-6 and delta < 1e-6
bad = db.scard('invalid')
producer.produce('events', '{"cars":-1}')
producer.produce('events', json.dumps(sent[normal[0]]))
send('advance', 0, base+600)
send('allowed', 0, base+360)
late = {send('late'+str(i), i, base) for i in range(100)}
shifted = [send('shift'+str(i), i, base+610, 3) for i in range(1000)]
producer.flush()
wait(lambda: db.hexists('spark', shifted[-1]) and db.scard('invalid') > bad)
assert db.smembers('late:'+run) == late
a, b = [psi([sent[k]['cars'] for k in keys]) for keys in (normal, shifted)]
drift = float(((a-b)*np.log(a/b)).sum())
assert drift > .2
db.hset('metrics', mapping={'psi': drift, 'late_ratio': len(late)/len(sent)})
wait(lambda: db.hexists('metrics', 'checkpoint_sec'))
send('crash', 0, base+620)
producer.flush()
wait(lambda: db.exists('failed:'+run))
send('after', 0, base+621)
producer.flush()
wait(lambda: db.exists('replay:'+run) and db.hexists('spark', run+':after'))
wait(lambda: db.hexists('online', run+':after'))
assert db.get('replay:'+run) == db.get('failed:'+run)+',0'
for key in ('spark', 'online'):
    assert all(db.hmget(key, list(sent)))
assert sum(map(int, db.hvals('windows:'+run))) == len(sent)-len(late)
print('replayed batch, new records', db.get('replay:'+run), 'unique events', len(sent))
print('## METRICS ##')
print('REQUIRED_LATENCY=25')
print(f'MEASURED_P99_LATENCY={p99:.4f}')
print(f'PEAK_P99_LATENCY={peak99:.4f}')
print('LATE_DATA_HANDLED=100')
print("CHECKPOINT_DURATION_SEC=" + db.hget('metrics', 'checkpoint_sec'))
print(f'DATA_DRIFT_SCORE={drift:.4f}')
assert max(p99, peak99) < 25, 'p99 exceeds 25 ms'

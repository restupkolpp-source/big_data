import json
import time
from confluent_kafka import Consumer, Producer, TopicPartition
from prometheus_client import Gauge, Counter, start_http_server
from common import db, decode, means, predict, retry, version

start_http_server(8000)
lag = Gauge('events_lag', 'Kafka records behind')
errors = Counter('invalid_events', 'Rejected input')
gauges = {k: Gauge('lab_' + k, k) for k in
          ('psi', 'p99', 'late_ratio', 'state_bytes', 'checkpoint_sec', 'spark_ms')}
db.hset('features', mapping=means)
config = {'bootstrap.servers': 'kafka:9092'}
dlq = Producer(config)
consumer = Consumer({**config, 'group.id': 'risk-v1', 'auto.offset.reset': 'earliest',
                     'enable.auto.commit': False, 'fetch.wait.max.ms': 2})
consumer.subscribe(['events'])
# Timestamp at Redis execution, independent of generator polling frequency.
save = db.register_script("""
redis.replicate_commands()
local t = redis.call('TIME')
return redis.call('HSETNX', KEYS[1], ARGV[1], t[1] .. string.format('%06d',t[2]) .. ',' .. ARGV[2])
""")
last = 0
while True:
    msg = consumer.poll(.2)
    if time.monotonic() - last > 1:
        for key, value in retry(lambda: db.hgetall('metrics')).items():
            gauges[key].set(value)
        last = time.monotonic()
    if msg is None:
        continue
    if msg.error():
        raise RuntimeError(msg.error())
    e = decode(msg.value())
    if e is None:
        errors.inc()
        failures = []
        dlq.produce('dlq', key=str(msg.offset()), value=json.dumps({
            'offset': msg.offset(), 'reason': 'invalid event', 'raw': msg.value().decode(errors='replace')}),
            on_delivery=lambda err, _: failures.append(err) if err else None)
        if dlq.flush(10) or failures:
            raise RuntimeError('DLQ delivery failed')
        db.sadd('invalid', msg.offset())
    else:
        start = time.time_ns() // 1000
        region = e['region']
        avg = float(retry(lambda: db.hget('features', region)))
        before = time.time_ns() // 1000
        score = float(predict([[e['hour'], e['cars'], avg]])[0])
        end = time.time_ns() // 1000
        value = f"{score},{avg},{start},{before},{end},{version}"
        retry(lambda: save(keys=['online'], args=[e['id'], value]))
    lag.set(max(0, consumer.get_watermark_offsets(
        TopicPartition('events', 0), cached=True)[1] - msg.offset() - 1))
    consumer.commit(message=msg, asynchronous=True)

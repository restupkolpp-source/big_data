import json
import redis
from confluent_kafka import Consumer
from model import score, features, means, np

db = redis.Redis(host='redis')
consumer = Consumer({'bootstrap.servers': 'kafka:9092', 'group.id': 'audit',
                     'enable.auto.commit': False, 'auto.offset.reset': 'earliest'})
consumer.subscribe(['cards'])
while True:
    message = consumer.poll(1)
    if message and not message.error():
        row = json.loads(message.value())
        x = features(row, means[row['reg_code']])
        db.hset('predictions', message.key(), float(score(np.asarray([x], dtype='float32'))[0]))
        consumer.commit(message=message, asynchronous=False)

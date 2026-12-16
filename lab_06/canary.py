import json
import time
import urllib.request
import csv
import os

stable = 'http://accidents06-worker:30080'
candidate = 'http://accidents06-worker:30081'
with open('/sample.csv') as f:
    cards = list(csv.DictReader(f))


def predict(url, row):
    start = time.monotonic()
    with urllib.request.urlopen(url, json.dumps(row).encode(), timeout=1) as r:
        risk = json.load(r)['risk']
    assert 0 <= risk <= 1
    return risk, time.monotonic() - start


predict(candidate, cards[0])
print('Smoke passed')
times = []
for i, card in enumerate(cards[:400]):
    reference, _ = predict(stable, card)
    if i % 20 == 0:
        actual, elapsed = predict(candidate, card)
        times.append(elapsed)
        assert abs(actual - reference) < 1e-6
print('Canary: 20/400 mirrored requests, max ms', max(times)*1000)
assert max(times) < float(os.getenv('MAX_SECONDS', '0.1')), 'canary latency exceeded'

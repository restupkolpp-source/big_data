import csv
import json
import numpy as np
import onnxruntime as ort

means = json.load(open('means.json'))
options = ort.SessionOptions()
options.intra_op_num_threads = 1
model = ort.InferenceSession('risk.onnx', options)


def features(row, avg):
    h = int(row['hour'])
    n = int(row['vehicles_n'])
    if not (0 <= h < 24 and 0 <= n <= 100 and row['reg_code'] in means):
        raise ValueError('invalid card')
    return [h < 6 or h >= 22, h, n, float(avg)]


def score(x):
    return model.run(None, {'X': x})[1][:, 1]


def sample():
    with open('sample.csv') as f:
        return list(csv.DictReader(f))

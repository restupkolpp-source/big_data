import json
from pathlib import Path
import pyarrow.parquet as pq
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from skl2onnx import to_onnx

df = pq.ParquetFile('../data/clean/accidents/year=2025/part.parquet').read(
    columns=['reg_code', 'hour', 'vehicles_n', 'dead_n', 'month']).to_pandas().dropna().astype(int)
df = df[(df.vehicles_n >= 0) & df.hour.between(0, 23)]
# Замороженный справочник за первое полугодие
means = df[df.month <= 6].groupby('reg_code').vehicles_n.mean()
df['avg'] = df.reg_code.map(means)
df = df.dropna()
df['night'] = (df.hour < 6) | (df.hour >= 22)
train = df[df.month.between(7, 10)]
test = df[df.month > 10].sample(4000, random_state=5)
cols = ['night', 'hour', 'vehicles_n', 'avg']
x = train[cols].to_numpy('float32')
model = LogisticRegression().fit(x, train.dead_n > 0)
score = model.predict_proba(test[cols].to_numpy('float32'))[:, 1]
print(len(train), roc_auc_score(test.dead_n > 0, score))
Path('risk.onnx').write_bytes(to_onnx(model, x[:1], options={'zipmap': False}, target_opset=17).SerializeToString())
Path('means.json').write_text(json.dumps(means.to_dict()))
test[['reg_code', 'hour', 'vehicles_n']].to_csv('sample.csv', index=False)

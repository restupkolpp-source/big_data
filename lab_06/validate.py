import hashlib
from pathlib import Path
import xml.etree.ElementTree as ET
import yaml

data = Path('cards.csv').read_bytes()
assert hashlib.md5(data).hexdigest() == yaml.safe_load(Path('cards.csv.dvc').read_text())['outs'][0]['md5']
gpu = yaml.safe_load(Path('kubernetes/gpu-job.yaml').read_text())['spec']['template']['spec']
container = gpu['containers'][0]
assert gpu['nodeSelector']['accelerator'] == 'nvidia-gpu'
assert container['resources']['limits']['nvidia.com/gpu'] == 1
assert 'spark.plugins=com.nvidia.spark.SQLPlugin' in container['args']
assert 'spark.task.resource.gpu.amount=0.25' in container['args']
props = ET.parse('kubernetes/capacity-scheduler.xml').findall('property')
assert sum(int(p.findtext('value')) for p in props if p.findtext('name').endswith('.capacity')) == 100
for path in Path('kubernetes').glob('*.yaml'):
    list(yaml.safe_load_all(path.read_text()))
print('DVC, YARN and GPU profile OK')

import time
import json
from urllib.request import urlopen
from pyspark.sql import SparkSession

spark = SparkSession.builder.appName('cards').getOrCreate()
sc = spark.sparkContext
runtime = sc._jvm.java.lang.Runtime.getRuntime()
print('JVM', runtime.availableProcessors(), runtime.maxMemory(), flush=True)
data = spark.read.csv('file:///opt/cards/sample.csv', header=True, schema='region string, hour int, cars int')
sc.setCheckpointDir('file:///tmp/cards-checkpoint')
summary = data.groupBy('region').count()
summary.explain()
# Local checkpoint does not require a shared filesystem.
start = time.monotonic()
rows = summary.localCheckpoint(eager=True).collect()
assert sum(r['count'] for r in rows) == 4000
elapsed = time.monotonic() - start
url = 'http://localhost:4040/api/v1/applications/' + sc.applicationId + '/stages'
stages = json.load(urlopen(url))
print('RESULT', json.dumps(dict(regions=len(rows), checkpoint_sec=elapsed,
      spill_bytes=sum(s['diskBytesSpilled'] for s in stages))), flush=True)
spark.stop()

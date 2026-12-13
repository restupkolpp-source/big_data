import os
import time
from pyspark.sql import SparkSession
from common import db, decode, means, predict, retry, version

spark = SparkSession.builder.appName('Accident risk').getOrCreate()
spark.sparkContext.setLogLevel('WARN')
events = (spark.readStream.format('kafka').option('kafka.bootstrap.servers', 'kafka:9092')
          .option('subscribe', 'events').option('startingOffsets', 'earliest')
          .option('maxOffsetsPerTrigger', 5000).load().selectExpr('offset', 'CAST(value AS STRING) raw'))

# One atomic update per event. Time is in seconds, window end is exclusive.
write = db.register_script("""
redis.replicate_commands()
local id, run, ts, region, score = ARGV[1], ARGV[2], tonumber(ARGV[3]), ARGV[4], ARGV[5]
local t = redis.call('TIME')
local data = t[1] .. string.format('%06d',t[2]) .. ',' .. score
if redis.call('HSETNX','spark',id,data) == 0 then return 0 end
local high = tonumber(redis.call('HGET','high',run) or '0')
local minute = ts - ts % 60
if minute + 60 <= high - 5 - 300 then
    redis.call('SADD','late:' .. run,id)
else
    redis.call('HINCRBY','windows:' .. run,region .. ':' .. minute,1)
    if ts > high then redis.call('HSET','high',run,ts) end
end
return 1
""")


def batch(frame, number):
    rows = [decode(row.raw) for row in frame.orderBy('offset').collect()]
    rows = [e for e in rows if e]
    if not rows:
        return
    scores = predict([(e['hour'], e['cars'], means[e['region']]) for e in rows])

    def persist():
        pipe = db.pipeline(transaction=False)
        for e, score in zip(rows, scores):
            write(args=[e['id'], e['id'].split(':')[0], e['ts'], e['region'],
                        f'{float(score)},{version}'], client=pipe)
        return sum(pipe.execute())

    added = retry(persist)
    print('batch', number, 'input', len(rows), 'inserted', added)
    if any(e['id'].endswith(':crash') for e in rows):
        run = rows[-1]['id'].split(':')[0]
        if db.set('failed:' + run, number, nx=True):
            print('Simulated driver failure after sink, before commit', number, flush=True)
            os._exit(17)
        db.set('replay:' + run, f'{number},{added}')


query = (events.writeStream.foreachBatch(batch).option('checkpointLocation', '/state/checkpoints')
         .trigger(processingTime='1 second').start())
db.set('ready', query.runId)
while not query.awaitTermination(1):
    progress = query.lastProgress
    if progress and 'commitOffsets' in progress['durationMs']:
        duration = progress['durationMs']
        db.hset('metrics', mapping={'checkpoint_sec': duration['commitOffsets'] / 1000,
                                   'spark_ms': duration['triggerExecution'],
                                   'state_bytes': db.info('memory')['used_memory']})

from urllib.request import urlretrieve

for group, name, version in [
    ('org/apache/spark', 'spark-sql-kafka-0-10_2.12', '3.5.5'),
    ('org/apache/spark', 'spark-token-provider-kafka-0-10_2.12', '3.5.5'),
    ('org/apache/kafka', 'kafka-clients', '3.4.1'),
    ('org/apache/commons', 'commons-pool2', '2.11.1'),
]:
    jar = f'{name}-{version}.jar'
    urlretrieve(f'https://repo.maven.apache.org/maven2/{group}/{name}/{version}/{jar}',
                '/opt/spark/jars/' + jar)

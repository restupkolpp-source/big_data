from pathlib import Path
import pyarrow as pa
import pyarrow.csv as csv
from deltalake import DeltaTable, write_deltalake

schema = {'reg_code': pa.string(), 'hour': pa.int32(), 'vehicles_n': pa.int32()}
source = csv.read_csv('../lab_05/sample.csv', convert_options=csv.ConvertOptions(column_types=schema))
assert source.column_names == list(schema) and len(source) == 4000
assert all(not field.null_count for field in source.columns)
assert all(0 <= h < 24 for h in source['hour'].to_pylist())
assert min(source['vehicles_n'].to_pylist()) >= 0
import tempfile
path = Path(tempfile.gettempdir()) / 'big_data_lab06_delta'
path.parent.mkdir(parents=True, exist_ok=True)
write_deltalake(str(path), source.slice(0, 3000), mode='overwrite')
v = DeltaTable(str(path)).version()
write_deltalake(str(path), source.slice(3000), mode='append')
for version, expected in [(v, 3000), (v+1, 4000)]:
    rows = DeltaTable(str(path), version=version).to_pyarrow_dataset().count_rows()
    print('Delta version', version, 'rows', rows)
    assert rows == expected
csv.write_csv(source, 'cards.csv')

import random
import time
import numpy as np
import pandas as pd
import torch
from sdv.metadata import Metadata
from sdv.single_table import GaussianCopulaSynthesizer, CTGANSynthesizer
from sdmetrics.reports.single_table import QualityReport
from cohort import WORK, SEED, COLS, relations, flatten


def relational_metadata(tables):
    meta = Metadata.detect_from_dataframes(tables, infer_keys=None)
    for name, key in [('patients','patient_id'), ('diagnoses','diagnosis_id'), ('visits','visit_id')]:
        meta.update_column(key, table_name=name, sdtype='id')
        meta.set_primary_key(key, table_name=name)
        if name != 'patients':
            meta.update_column('patient_id', table_name=name, sdtype='id')
            meta.add_relationship('patients', name, 'patient_id', 'patient_id')
    meta.validate()
    meta.validate_data(tables)
    return meta


def quality(train, syn):
    # Одинаковая схема сравнения для всех методов.
    schema = {'columns': {c:{'sdtype':'categorical' if c in ['sex','region','readmit']
                             else 'numerical'} for c in COLS}}
    report = QualityReport()
    report.generate(train, syn, schema, verbose=False)
    return dict(zip(report.get_properties().Property, report.get_properties().Score))


def synthesize():
    torch.set_num_threads(3)
    train = pd.read_csv(WORK/'train.csv')
    meta = relational_metadata(relations(train, 'M'))
    print(meta.to_dict()['relationships'])
    info = []
    for name, epochs, batch in [('copula',0,0), ('ctgan10',10,500), ('ctgan40',40,500)]:
        random.seed(SEED)
        np.random.seed(SEED)
        torch.manual_seed(SEED)
        schema = Metadata.detect_from_dataframe(train, infer_keys=None)
        for col in COLS:
            kind = 'categorical' if epochs or col in ['sex','region'] else 'numerical'
            schema.update_column(col, sdtype=kind)
        if epochs:
            model = CTGANSynthesizer(schema, epochs=epochs, batch_size=batch,
                embedding_dim=32, generator_dim=(64,64), discriminator_dim=(64,64), enable_gpu=False)
        else:
            model = GaussianCopulaSynthesizer(schema, default_distribution='norm')
        start = time.perf_counter()
        model.fit(train)
        seconds = time.perf_counter()-start
        synthetic = model.sample(num_rows=len(train))[COLS].astype(int)
        tables = relations(synthetic, 'S')
        meta.validate_data(tables)
        assert flatten(tables).equals(synthetic)
        for key, frame in tables.items():
            frame.to_csv(WORK/f'{name}_{key}.csv', index=False)
        synthetic.to_csv(WORK/f'{name}.csv', index=False)
        info.append(dict(method=name, seconds=seconds, epochs=epochs, batch=batch,
                         **quality(train,synthetic)))
        print(info[-1], flush=True)
    pd.DataFrame(info).to_csv(WORK/'timings.csv',index=False)


if __name__ == '__main__':
    synthesize()

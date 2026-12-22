"""Учебный регистр. Все закономерности заданы искусственно."""
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
WORK = ROOT.parent / '_work' / 'lab08_data'
WORK.mkdir(parents=True, exist_ok=True)
SEED = 42
COLS = ['age_band', 'sex', 'region', 'severity', 'prior', 'readmit']
SIZES = [4, 2, 3, 3, 4, 2]


def mock():
    rng = np.random.default_rng(SEED)
    n = 15000
    age = rng.integers(18, 90, n)
    band = (age - 18)//18
    sex = rng.integers(2, size=n)
    district = rng.integers(30, size=n)
    region = district // 10
    severity = rng.binomial(2, .23 + .11*band)
    prior = rng.binomial(3, .09 + .18*severity + .05*band)
    logit = -3.6 + .42*band + 1.33*severity + .91*prior + .1*region
    readmit = rng.binomial(1, 1/(1+np.exp(-logit)))
    data = pd.DataFrame(dict(age_band=band, sex=sex, region=region, severity=severity,
                             prior=prior, readmit=readmit, age=age, district=district,
                             month=rng.integers(1, 13, n)))
    return data


def relations(frame, prefix):
    # Один основной диагноз, индексный визит и от 0 до 3 прошлых визитов.
    ids = pd.Series([f'{prefix}-{i:05}' for i in range(len(frame))])
    data = frame[COLS].reset_index(drop=True).copy()
    data.insert(0, 'patient_id', ids)
    patients = data[['patient_id', 'age_band', 'sex', 'region']]
    diagnoses = data[['patient_id', 'severity']].copy()
    diagnoses.insert(0, 'diagnosis_id', 'D-' + ids)
    visits = data.loc[data.index.repeat(data.prior + 1), ['patient_id', 'readmit']].copy()
    visits['relative_visit'] = -visits.groupby('patient_id').cumcount()
    visits.loc[visits.relative_visit != 0, 'readmit'] = pd.NA
    visits.insert(0, 'visit_id', 'V-' + visits.patient_id + '-' + visits.relative_visit.abs().astype(str))
    visits = visits.reset_index(drop=True)
    assert patients.patient_id.is_unique and diagnoses.diagnosis_id.is_unique and visits.visit_id.is_unique
    for table in (diagnoses, visits):
        assert set(table.patient_id) == set(patients.patient_id)
    return {'patients': patients, 'diagnoses': diagnoses, 'visits': visits}


def flatten(tables):
    visits = tables['visits']
    outcome = visits[visits.relative_visit == 0][['patient_id', 'readmit']].copy()
    outcome['prior'] = outcome.patient_id.map(visits.groupby('patient_id').size()) - 1
    frame = (tables['patients'].merge(tables['diagnoses'], on='patient_id', validate='1:1')
             .merge(outcome, on='patient_id', validate='1:1'))
    assert len(frame) == len(tables['patients'])
    return frame[COLS].astype(int)


def prepare():
    data = mock()
    real = relations(data, 'M')
    frame = flatten(real)
    assert frame.equals(data[COLS].astype(int))
    frame.iloc[:12000].to_csv(WORK/'train.csv', index=False)
    frame.iloc[12000:].to_csv(WORK/'test.csv', index=False)
    print({k:len(v) for k,v in real.items()})
    return data


if __name__ == '__main__':
    prepare()

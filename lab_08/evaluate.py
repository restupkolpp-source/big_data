import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score, recall_score
from sklearn.neighbors import NearestNeighbors
from cohort import WORK, SIZES, COLS, relations, flatten
from synthesis import quality

METHODS = ['copula','ctgan10','ctgan40'] + [
    f'{prefix}{eps}' for prefix in ('argn','mwem','hist') for eps in (1,3,10)]


def score(source, test):
    clf = LogisticRegression(max_iter=500).fit(source[COLS[:-1]],source.readmit)
    p = clf.predict_proba(test[COLS[:-1]])[:,1]
    tpr = [recall_score(test.readmit[test.sex==v],p[test.sex==v]>=.5) for v in (0,1)]
    return roc_auc_score(test.readmit,p), abs(tpr[0]-tpr[1])


def distances(train, sample):
    # Номинальные признаки кодирую индикаторами. Все блоки имеют диаметр 1.
    def encode(data):
        return np.column_stack([np.eye(size)[data[c]]/np.sqrt(2) if c in ['sex','region','readmit']
                                else data[c]/(size-1) for c,size in zip(COLS,SIZES)])
    near = NearestNeighbors(n_neighbors=2, algorithm='kd_tree').fit(encode(train))
    first, second = near.kneighbors(encode(sample))[0].T
    ratio = first[second>0]/second[second>0]
    return dict(DCR=first.mean(), matches=(first==0).mean(), undefined=(second==0).mean(),
                NNDR=ratio.mean() if len(ratio) else np.nan)


def evaluate():
    train,test = [pd.read_csv(WORK/f'{s}.csv') for s in ('train','test')]
    base, gap = score(train,test)
    rows = [dict(method='TRTR',auc=base,share=100,gap=gap,**distances(train,test))]
    for method in METHODS:
        data = pd.read_csv(WORK/f'{method}.csv')
        assert list(data.columns)==COLS and all(data[c].between(0,s-1).all() for c,s in zip(COLS,SIZES))
        assert flatten(relations(data,'S')).equals(data.astype(int))
        auc, gap = score(data,test)
        rows.append(dict(method=method, auc=auc,share=100*auc/base,gap=gap,
                         **quality(train,data),**distances(train,data)))
    return pd.DataFrame(rows).set_index('method')


def gates(report, pii_values):
    # Кандидат задан заранее. Проверяем каждую таблицу, включая новые ключи.
    tables = {name:pd.read_csv(WORK/f'copula_{name}.csv') for name in ('patients','diagnoses','visits')}
    text = '\n'.join(t.to_csv(index=False) for t in tables.values())
    assert len(pii_values) == 280
    for method in METHODS:
        content = (WORK/f'{method}.csv').read_text()
        assert not any(v in content for v in pii_values)
    overlaps = sum(value in text for value in pii_values)
    syn = flatten(tables)
    assert syn.equals(pd.read_csv(WORK/'copula.csv').astype(int))
    quasi = ['age_band','sex','region','prior']
    sizes = syn.groupby(quasi).size()
    expected = pd.MultiIndex.from_product([range(3),range(2),range(2)])
    missing = len(expected.difference(syn.groupby(['region','sex','readmit']).size().index))
    tests = pd.read_csv(WORK/'attacks.csv').set_index('attack')
    result = [('PII',overlaps,overlaps==0), ('Редкие группы',int((sizes<=2).sum()),sizes.min()>2)]
    for name,row in tests.iterrows():
        # Консервативная проверка по границам интервалов. Неопределённость блокирует выпуск.
        bound = 0 if name=='singling' else .05
        excess = row.train_hi - row.control_lo
        ok = excess <= bound and row.train > row.naive
        result.append((name, excess, ok))
    row = report.loc['copula']
    result.extend([('TSTR, %',row.share,row.share>=90),('Пропуски групп',missing,missing==0),
                   ('Разрыв TPR',row.gap,row.gap<=.05),
                   ('DP-отчёт', 'без DP у кандидата',False)])
    return pd.DataFrame(result,columns=['Проверка','Значение','Пройдена'])


if __name__ == '__main__':
    report = evaluate()
    print(report.round(5).to_string())
    from privacy import pii
    print(gates(report,pii()))

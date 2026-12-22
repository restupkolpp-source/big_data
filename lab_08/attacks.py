"""Контролируемый аудит искусственных записей на равных по размеру выборках."""
import random
import numpy as np
import pandas as pd
from anonymeter.evaluators import SinglingOutEvaluator, LinkabilityEvaluator, InferenceEvaluator
from sklearn.metrics import roc_auc_score
from sklearn.neighbors import NearestNeighbors
from cohort import WORK, SEED, SIZES, COLS


def run():
    random.seed(SEED)
    np.random.seed(SEED)
    train, test, syn = [pd.read_csv(WORK/f'{name}.csv') for name in ('train','test','copula')]
    # Одинаковая мощность снижает смещение при подсчёте уникальных записей.
    def sample(frame):
        return frame.sample(n=1500, random_state=SEED).reset_index(drop=True)
    args = dict(ori=sample(train), syn=sample(syn), control=sample(test))
    evaluators = {
        'singling': SinglingOutEvaluator(**args, n_attacks=50, n_cols=6, max_attempts=1500, seed=SEED),
        'linkability': LinkabilityEvaluator(**args, n_attacks=500, n_neighbors=5,
                         aux_cols=(COLS[:3], COLS[3:5])),
        'inference': InferenceEvaluator(**args, n_attacks=500, aux_cols=COLS[:-1], secret='readmit')
    }
    rows = []
    for name, attack in evaluators.items():
        attack.evaluate(**({} if name == 'singling' else {'n_jobs':1}))
        result = attack.results(confidence_level=.95)
        row = dict(attack=name, n=result.n_attacks_ori, naive=result.baseline_rate.value)
        for key, rate in [('train', result.attack_rate), ('control', result.control_rate)]:
            row[key] = rate.value
            row[key+'_lo'], row[key+'_hi'] = rate.to_risk().ci
        print(row, flush=True)
        rows.append(row)
    pd.DataFrame(rows).to_csv(WORK/'attacks.csv',index=False)
    # Чем ближе запись к синтетике, тем выше оценка её членства в train.
    scale = np.array(SIZES)-1
    nn = NearestNeighbors(n_neighbors=1).fit(syn.to_numpy()/scale)
    both = pd.concat([sample(train),sample(test)])
    distances = nn.kneighbors(both.to_numpy()/scale)[0][:,0]
    auc = roc_auc_score(np.repeat([1,0],1500), -distances)
    print('membership AUC',auc)
    (WORK/'membership.txt').write_text(str(auc))


if __name__ == '__main__':
    run()

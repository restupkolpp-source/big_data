"""Бюджет одной строки соответствует одному пациенту."""
import numpy as np
import pandas as pd
import torch
from torch import nn
from torch.utils.data import DataLoader, TensorDataset
from opacus import PrivacyEngine
import opendp.prelude as dp
from sklearn.metrics import roc_auc_score
from cohort import WORK, SEED, SIZES, COLS


def histogram(train, epsilon, n=12000):
    # Фиксированный публичный домен. Добавление пациента меняет одну ячейку на 1.
    dp.enable_features('contrib')
    counts = np.bincount(np.ravel_multi_index(train.to_numpy().T, SIZES), minlength=np.prod(SIZES))
    release = dp.m.make_laplace(dp.vector_domain(dp.atom_domain(T=int)), dp.l1_distance(T=int),
                                scale=1.0/epsilon)
    assert release.map(1) <= epsilon + 1e-8
    noisy = np.maximum(0, release(counts.tolist()))
    draws = np.random.default_rng(SEED).choice(len(counts), n, p=noisy/noisy.sum())
    return pd.DataFrame(np.array(np.unravel_index(draws, SIZES)).T, columns=COLS)


def fit(train, test, private):
    torch.manual_seed(SEED)
    def x(data):
        return torch.tensor(data.iloc[:,:-1].to_numpy() / (np.array(SIZES[:-1])-1), dtype=torch.float32)
    ds = TensorDataset(x(train), torch.tensor(train.readmit.to_numpy(), dtype=torch.float32))
    loader = DataLoader(ds,batch_size=256,shuffle=True)
    model = nn.Linear(5,1)
    optimizer = torch.optim.SGD(model.parameters(),lr=.5)
    if private:
        engine = PrivacyEngine(accountant='rdp')
        model,optimizer,loader = engine.make_private(module=model,optimizer=optimizer,data_loader=loader,
                                                   noise_multiplier=1.3,max_grad_norm=1.0)
    for _ in range(8):
        for inputs,y in loader:
            optimizer.zero_grad()
            loss = nn.functional.binary_cross_entropy_with_logits(model(inputs).flatten(),y)
            loss.backward()
            optimizer.step()
    model.eval()
    with torch.no_grad():
        auc = roc_auc_score(test.readmit,model(x(test)).flatten().numpy())
    return auc, engine.get_epsilon(1e-5) if private else None


def run():
    torch.set_num_threads(2)
    train, test = [pd.read_csv(WORK/f'{s}.csv') for s in ('train','test')]
    ledger = []
    for eps in (1,3,10):
        histogram(train,eps).to_csv(WORK/f'hist{eps}.csv', index=False)
        path = WORK/f'argn{eps}'/'ModelStore'/'model-data'/'progress-messages.csv'
        log = pd.read_csv(path)
        # Для всего запуска указываю максимум отчётного ε, а не только лучшую эпоху.
        ledger.extend([['TabularARGN',eps,log.dp_eps.max(),1e-5,'RDP + анализ'],
                       ['MWEM',eps,eps,0,'последовательная композиция'],
                       ['OpenDP',eps,eps,0,'Лаплас, L1=1']])
    from sklearn.linear_model import LogisticRegression
    small = []
    for n in (300, 12000):
        for repeat in range(5):
            syn = histogram(train.iloc[:n], .5, n)
            clf = LogisticRegression().fit(syn.iloc[:,:-1], syn.readmit)
            small.append([n,repeat,roc_auc_score(test.readmit,clf.predict_proba(test.iloc[:,:-1])[:,1])])
            ledger.append([f'OpenDP n={n} #{repeat}',.5,.5,0,'Лаплас, L1=1'])
    pd.DataFrame(small,columns=['n','repeat','auc']).to_csv(WORK/'volume.csv',index=False)
    baseline, _ = fit(train, test, False)
    private, epsilon = fit(train, test, True)
    ledger.append(['DP-SGD',None,epsilon,1e-5,'RDP'])
    result = pd.DataFrame(ledger,columns=['method','limit','epsilon','delta','accountant'])
    result['unit'] = 'пациент'
    result.to_csv(WORK/'budget.csv', index=False)
    print(result, baseline, private)
    pd.DataFrame({'SGD':[baseline],'DP-SGD':[private]}).to_csv(WORK/'sgd.csv',index=False)


if __name__ == '__main__':
    run()

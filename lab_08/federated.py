"""Симуляция Flower в одном процессе. Сервер получает только параметры и число примеров."""
import numpy as np
import pandas as pd
from scipy.special import expit
from sklearn.metrics import roc_auc_score
from flwr.common import FitRes, Status, Code, ndarrays_to_parameters, parameters_to_ndarrays
from flwr.server.strategy import FedAvg
from cohort import WORK, SIZES


def matrix(df):
    return np.c_[df.iloc[:,:-1].to_numpy() / (np.array(SIZES[:-1])-1), np.ones(len(df))]


def client(part):
    x, y = matrix(part), part.readmit.to_numpy()
    def fit(weights):
        w = weights.copy()
        for _ in range(5):
            w -= .8 * x.T @ (expit(x @ w)-y) / len(y)
        return FitRes(status=Status(Code.OK,''), parameters=ndarrays_to_parameters([w]),
                      num_examples=len(y), metrics={})
    return fit


if __name__ == '__main__':
    data = pd.read_csv(WORK/'train.csv')
    clients = [client(part) for _, part in data.groupby('region')]
    assert len(clients) == 3
    strategy = FedAvg(min_fit_clients=3, min_available_clients=3, inplace=False)
    weights = np.zeros(6)
    for step in range(1, 41):
        responses = [(None, fit(weights)) for fit in clients]
        params, _ = strategy.aggregate_fit(step, responses, failures=[])
        weights, = parameters_to_ndarrays(params)
    test = pd.read_csv(WORK/'test.csv')
    auc = roc_auc_score(test.readmit, matrix(test) @ weights)
    print([res.num_examples for _, res in responses], auc)
    (WORK/'fl.txt').write_text(str(auc))

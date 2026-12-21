import numpy as np
import random
import pandas as pd
from snsynth.mwem import MWEMSynthesizer
from cohort import WORK, SEED, COLS

if __name__ == '__main__':
    data = pd.read_csv(WORK/'train.csv')
    for epsilon in (1, 3, 10):
        np.random.seed(SEED + epsilon)
        random.seed(SEED + epsilon)
        generator = MWEMSynthesizer(epsilon=epsilon, splits=[list(range(len(COLS)))],
                                     marginal_width=2, iterations=12, mult_weights_iterations=10)
        generator.fit(data, categorical_columns=COLS)
        result = generator.sample(len(data))
        print(epsilon, result.shape, flush=True)
        result[COLS].astype(int).to_csv(WORK/f'mwem{epsilon}.csv', index=False)

"""Локальный движок MOSTLY AI, без отправки данных в облако."""
import os
os.environ['OMP_NUM_THREADS'] = '2'
os.environ['LOKY_MAX_CPU_COUNT'] = '2'
import pandas as pd
import torch
from cohort import WORK, SEED, COLS
import tempfile
os.environ['HF_HOME'] = os.path.join(tempfile.gettempdir(), 'hf08')
os.environ['HF_HUB_OFFLINE'] = '1'
from mostlyai.engine import TabularARGN
from mostlyai.engine.domain import DifferentialPrivacyConfig


def run():
    torch.set_num_threads(2)
    src = pd.read_csv(WORK/'train.csv').astype(str)
    for eps, sigma in [(1, 3.2), (3, 1.5), (10, .85)]:
        path = WORK/f'argn{eps}'
        config = DifferentialPrivacyConfig(max_epsilon=eps, delta=1e-5,
            noise_multiplier=sigma, max_grad_norm=1., value_protection_epsilon=eps*.2)
        print(eps, config, flush=True)
        model = TabularARGN(model='MOSTLY_AI/Small', max_epochs=6, batch_size=256,
            enable_flexible_generation=False, differential_privacy=config, device='cpu',
            tgt_encoding_types={col:'TABULAR_CATEGORICAL' for col in COLS},
            random_state=SEED, workspace_dir=path)
        model.fit(src)
        result = model.sample(n_samples=len(src))
        result = result[COLS].apply(pd.to_numeric, errors='coerce').dropna().astype(int)
        print(eps, len(result), flush=True)
        result.to_csv(WORK/f'argn{eps}.csv', index=False)
        model.close()


if __name__ == '__main__':
    run()

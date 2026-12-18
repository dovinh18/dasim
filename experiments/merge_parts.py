"""Concatenate per-dataset partial results: results/parts/<name>_<model>_<dataset>.csv -> results/<name>_<model>.csv"""
import os

import pandas as pd

from common import DATASETS, RESULTS

if __name__ == "__main__":
    for name in ["main", "budget", "certificate"]:
        for model in ["wc", "ic"]:
            files = [os.path.join(RESULTS, "parts", f"{name}_{model}_{ds}.csv") for ds in DATASETS]
            files = [f for f in files if os.path.exists(f)]
            if files:
                pd.concat([pd.read_csv(f) for f in files]).to_csv(os.path.join(RESULTS, f"{name}_{model}.csv"),
                                                                  index=False)
                print(f"{name}_{model}.csv <- {len(files)} datasets")

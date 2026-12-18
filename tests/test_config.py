"""Checks that src/config.py is the single, consistent source of the project's parameters."""
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from src import config as cfg  # noqa: E402


def test_frozen_defaults():
    """Values used to produce the stored results (results/*.csv) must not change silently."""
    assert cfg.DIFFUSION.p_ic == 0.01
    assert cfg.theta_opt("wc", 379) == 50_000 and cfg.theta_opt("wc", 75_877) == 151_754 and cfg.theta_opt("ic", 10) == 200_000
    assert cfg.eval_spec("wc", 50_000) == (200_000, 2_000) and cfg.eval_spec("ic", 200_000) == (2_000_000, 20_000)
    assert cfg.LAMBDA.beta_main == 0.05 and cfg.LAMBDA.beta_alt == 0.10 and cfg.LAMBDA.lambda_side == 0.5
    assert cfg.LAMBDA.grid[0] == 0.05 and cfg.LAMBDA.grid[-1] == 0.95 and len(cfg.LAMBDA.grid) == 19
    assert cfg.EXPERIMENT.k_list == (1, 5, 10, 20, 30, 40, 50) and cfg.EXPERIMENT.repeats == 10
    assert (cfg.OBJECTIVE.eps, cfg.OBJECTIVE.tau) == (0.01, 0.3) and cfg.OBJECTIVE.welfare_alphas == (0.5, -2.0)
    assert (cfg.ALGO.imm_eps, cfg.ALGO.saturate_iters, cfg.CERT.delta) == (0.5, 12, 0.05)


def test_registry_consistent():
    keys = [m["key"] for m in cfg.METHODS]
    assert len(keys) == len(set(keys)) == 14
    assert len({m["stored"] for m in cfg.METHODS}) == 14
    assert cfg.DATASET_KEYS == ["netscience", "email-eu-core", "polblogs", "ca-hepph", "epinions"]
    for d in cfg.DATASETS:
        assert d["live_max_n"] >= 0


def test_public_config_covers_every_parameter():
    pub = cfg.public_config()
    n = sum(len(g["items"]) for g in pub["groups"])
    assert n == sum(len(v) for v in pub["values"].values()) > 60
    assert all(i["source"] == cfg.SOURCE_DEFAULT for g in pub["groups"] for i in g["items"] if i["env"].startswith("DASIM_") and "DASIM_" + i["key"].upper().replace(".", "_") not in os.environ and i["field"] != "threads")


def _py(code, **env):
    r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, cwd=ROOT, env={**os.environ, **env})
    return r.returncode, r.stdout.strip(), r.stderr


def test_env_override_and_validation():
    rc, out, _ = _py("from src import config as c; print(c.DIFFUSION.p_ic, c.EXPERIMENT.k_list)", DASIM_DIFFUSION_P_IC="0.02", DASIM_EXPERIMENT_K_LIST="5,10")
    assert rc == 0 and out == "0.02 (5, 10)"
    rc, _, err = _py("from src import config as c", DASIM_DIFFUSION_P_IC="5")
    assert rc != 0 and "outside" in err


def test_no_duplicated_constants_outside_config():
    """Guard against the old duplication: these literals may only be defined in src/config.py."""
    import re
    bad = []
    for sub in ("src", "server", "experiments"):
        for fn in os.listdir(os.path.join(ROOT, sub)):
            if not fn.endswith(".py") or fn in ("config.py",):
                continue
            text = open(os.path.join(ROOT, sub, fn), encoding="utf-8").read()
            for pat in (r"P_IC\s*=\s*0\.01", r"50_000", r"LAMBDA_GRID\s*=\s*np\.arange", r"LIVE_MAX_N", r"METHOD_INFO"):
                if re.search(pat, text):
                    bad.append((sub, fn, pat))
    assert not bad, bad

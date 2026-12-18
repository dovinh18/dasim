"""Background experiment runs with a progress log (polled by the SSE endpoint)."""
from __future__ import annotations

import time
import traceback
import uuid
from concurrent.futures import ThreadPoolExecutor

import numpy as np
from scipy import stats

from src import config as cfg
from src import methods
from src.metrics import evaluate_rr

from . import core

MAX_JOBS = cfg.LIVE.max_jobs                         # the user does not want the machine saturated
_pool = ThreadPoolExecutor(MAX_JOBS)
JOBS: dict[str, dict] = {}

METRIC_COLS = ["spread", "reached", "reached_any", "reached_spread", "min_cov", "p10_cov", "mean_cov",
               "jain", "overlap", "seed_comms", "div_log"]


def _low_priority():
    try:
        import psutil
        psutil.Process().nice(psutil.BELOW_NORMAL_PRIORITY_CLASS)
    except Exception:
        pass


def _num(req: dict, key: str, default, cast=float):
    v = req.get(key)
    return default if v in (None, "") else cast(v)


def validate(req: dict) -> dict:
    """Request -> effective configuration. Defaults come from config, hard limits from config.LIVE."""
    name, model = req["dataset"], req["model"]
    if name not in cfg.DATASET_BY_KEY:
        raise ValueError(f"unknown dataset {name}")
    if model not in cfg.DIFFUSION.models:
        raise ValueError(f"model must be one of {list(cfg.DIFFUSION.models)}")
    p_ic = _num(req, "p_ic", cfg.DIFFUSION.p_ic)
    if not 0 < p_ic <= 1:
        raise ValueError("p_ic must be in (0, 1]")
    g = core.get_graph(name, model, p_ic)
    if g.n > cfg.DATASET_BY_KEY[name]["live_max_n"]:
        raise ValueError(f"{name} is too large for live runs; browse the stored results instead")
    live = {m["key"] for m in cfg.METHODS if m["live"]}
    lim = cfg.LIVE
    out = dict(
        dataset=name, model=model, p_ic=p_ic,
        k=min(max(_num(req, "k", lim.default_k, int), 1), lim.max_k),
        methods=[m for m in req.get("methods", ["celf", "dalog"]) if m in live] or ["celf"],
        reps=min(max(_num(req, "reps", 1, int), 1), lim.max_reps),
        theta=min(_num(req, "theta", cfg.theta_opt(model, g.n), int), lim.max_theta),
        beta=_num(req, "beta", cfg.LAMBDA.beta_main), lam=_num(req, "lam", None),
        eps=_num(req, "eps", cfg.OBJECTIVE.eps), tau=_num(req, "tau", cfg.OBJECTIVE.tau),
        imm_eps=_num(req, "imm_eps", cfg.ALGO.imm_eps), seed=_num(req, "seed", 0, int),
    )
    th_eval = _num(req, "theta_eval", None, int)
    out["theta_eval"] = min(cfg.eval_spec(model, out["theta"], live=True, theta_eval=th_eval)[0], lim.max_theta_eval)
    out["n"], out["m"] = g.n, g.m
    out["fingerprint"] = cfg.fingerprint()
    return out


def _log(job, msg, progress=None):
    job["log"].append(dict(t=round(time.time() - job["t0"], 2), msg=msg))
    if progress is not None:
        job["progress"] = progress


def _agg(rows):
    out = {}
    for c in METRIC_COLS + ["time", "evals", "lam"]:
        v = np.array([r[c] for r in rows if r.get(c) is not None and not (isinstance(r[c], float) and np.isnan(r[c]))], float)
        if not len(v):
            continue
        ci = float(stats.t.ppf(0.975, len(v) - 1) * v.std(ddof=1) / np.sqrt(len(v))) if len(v) > 1 else 0.0
        out[c] = dict(mean=float(v.mean()), ci=ci)
    return out


def _run(job, conf):
    _low_priority()
    try:
        job["status"] = "running"
        name, model, p_ic = conf["dataset"], conf["model"], conf["p_ic"]
        _log(job, f"Nạp đồ thị {name} ({model.upper()}), n={conf['n']}, m={conf['m']}", 0.01)
        g = core.get_graph(name, model, p_ic)
        lab = core.get_labels(name, model, p_ic)
        _log(job, f"Cộng đồng: J = {int(lab.max()) + 1} (Louvain/nhãn thật)")
        specs = [cfg.METHOD_BY_KEY[k] for k in conf["methods"]]
        needs_check = any(s["needs_check"] for s in specs) and conf["lam"] is None
        uses_rr = any(s["uses_rr"] for s in specs)
        _log(job, f"Sinh mẫu đánh giá độc lập R_te (θ = {conf['theta_eval']:,})", 0.03)
        ev = core.get_eval(name, model, conf["theta_eval"], p_ic)
        _log(job, f"R_te xong sau {ev.gen_time:.1f}s")
        total = conf["reps"] * len(specs)
        done = 0
        rows = []
        for rep in range(conf["reps"]):
            rr = None
            if uses_rr or needs_check:
                _log(job, f"[rep {rep + 1}/{conf['reps']}] Sinh mẫu RIS phân tầng R_tr{' + R_val' if needs_check else ''} (θ = {conf['theta']:,})")
                rr = core.get_rr(name, model, conf["theta"], conf["seed"] + rep, p_ic, check=needs_check)
                _log(job, f"R_tr xong sau {rr.gen_time:.1f}s, kích thước RR trung bình {rr.avg_rr_size:.1f}")
            for spec in specs:
                key, label = spec["key"], spec["label"]
                _log(job, f"[rep {rep + 1}] Chạy {label} (k = {conf['k']})")
                res = methods.run(key, g, lab, rr, conf["k"], conf["seed"] + rep, beta=conf["beta"], lam=conf["lam"],
                                  eps=conf["eps"], tau=conf["tau"], imm_eps=conf["imm_eps"])
                m = evaluate_rr(ev, res["seeds"], lab)
                extra = f", λ̂ = {res['lam']:.2f}" if res.get("lam") is not None else ""
                _log(job, f"  → spread {m['spread']:.1f}, {m['reached_any']} cộng đồng chạm tới, "
                          f"{res['time']:.2f}s{extra}")
                rows.append(dict(method=key, label=label, rep=rep, time=res["time"], evals=res.get("evals", 0),
                                 lam=res.get("lam"), seeds=[int(s) for s in res["seeds"]],
                                 **{c: m[c] for c in METRIC_COLS}))
                done += 1
                job["progress"] = 0.05 + 0.95 * done / total
        agg = {s["key"]: _agg([r for r in rows if r["method"] == s["key"]]) for s in specs}
        job["result"] = dict(config=conf, rows=rows, agg=agg, labels={s["key"]: s["label"] for s in specs})
        job["status"] = "done"
        job["progress"] = 1.0
        _log(job, "Hoàn tất")
    except Exception as e:                           # noqa: BLE001 - reported to the client
        job["status"] = "error"
        job["error"] = f"{type(e).__name__}: {e}"
        _log(job, "Lỗi: " + job["error"])
        traceback.print_exc()


def submit(req: dict) -> str:
    conf = validate(req)
    jid = uuid.uuid4().hex[:10]
    JOBS[jid] = dict(id=jid, status="queued", progress=0.0, log=[], t0=time.time(), result=None, error=None, config=conf)
    _pool.submit(_run, JOBS[jid], conf)
    return jid

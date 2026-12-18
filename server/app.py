"""DASIM API.  Run from the project root:  uvicorn server.app:app --port 8000"""
from __future__ import annotations

import asyncio
import json
import os

import numpy as np
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from src import config as cfg
from src import graphs

from . import core, jobs, viz
from .core import RESULTS

app = FastAPI(title="DASIM API")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


@app.get("/api/health")
def health():
    return dict(ok=True, fingerprint=cfg.fingerprint())


@app.get("/api/config")
def config():
    """Every parameter in force (value, default, source), datasets, methods and presets; see src/config.py."""
    out = cfg.public_config()
    snap = os.path.join(RESULTS, "config_snapshot.json")
    if os.path.isfile(snap):
        with open(snap, encoding="utf-8") as f:
            out["batch_snapshot"] = json.load(f)
    return out


@app.get("/api/datasets")
def datasets():
    out = []
    for name in core.DATASETS:
        c = cfg.DATASET_BY_KEY[name]
        g = core.get_graph(name, "wc")
        lab = core.get_labels(name, "wc")
        sizes = np.bincount(lab)
        deg = np.bincount(g.src, minlength=g.n)
        indeg = np.bincount(g.dst, minlength=g.n)
        nmi = None
        if g.ground_truth is not None:
            from sklearn.metrics import normalized_mutual_info_score
            nmi = float(normalized_mutual_info_score(g.ground_truth, graphs.louvain(g)))
        out.append(dict(
            name=name, label=c["label"], n=g.n, m=g.m, directed=g.directed, J=int(len(sizes)), sizes=sizes.tolist(),
            truth=g.ground_truth is not None, nmi_louvain_truth=nmi, citation=graphs.DATASETS[name][3],
            min_frac=c["min_frac"], avg_out_deg=float(deg.mean()), max_out_deg=int(deg.max()),
            max_in_deg=int(indeg.max()),
            deg_hist=np.bincount(np.minimum(np.floor(np.log2(deg + 1)).astype(int), 12), minlength=13).tolist(),
            live=g.n <= c["live_max_n"], theta_wc=cfg.theta_opt("wc", g.n), theta_ic=cfg.theta_opt("ic", g.n),
            schema=graphs.raw_schema(name),
        ))
    return out


@app.get("/api/graph/{name}")
def graph(name: str, model: str = "wc", include: str = ""):
    if name not in core.DATASETS:
        raise HTTPException(404, "unknown dataset")
    inc = [int(x) for x in include.split(",") if x.strip()]
    return viz.graph_payload(name, model, inc)


class RunReq(BaseModel):
    """Unset fields take their defaults from src/config.py (see jobs.validate)."""
    dataset: str
    model: str = "wc"
    k: int | None = None
    methods: list[str] = ["celf", "dalog"]
    reps: int | None = None
    theta: int | None = None
    theta_eval: int | None = None
    beta: float | None = Field(None, ge=0, le=0.9)   # fraction of spread, e.g. 0.05
    lam: float | None = Field(None, ge=0, le=1)
    eps: float | None = None
    tau: float | None = None
    p_ic: float | None = None
    imm_eps: float | None = None
    seed: int = 0


@app.post("/api/run")
def run(req: RunReq):
    try:
        return dict(job_id=jobs.submit(req.model_dump()))
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.get("/api/run/{jid}")
def run_result(jid: str):
    j = jobs.JOBS.get(jid)
    if not j:
        raise HTTPException(404)
    return dict(id=jid, status=j["status"], progress=j["progress"], error=j["error"], result=j["result"],
                log=j["log"], config=j["config"])


@app.get("/api/run/{jid}/stream")
async def run_stream(jid: str):
    j = jobs.JOBS.get(jid)
    if not j:
        raise HTTPException(404)

    async def gen():
        sent = 0
        while True:
            while sent < len(j["log"]):
                yield f"data: {json.dumps(dict(type='log', **j['log'][sent]))}\n\n"
                sent += 1
            yield f"data: {json.dumps(dict(type='progress', progress=j['progress'], status=j['status']))}\n\n"
            if j["status"] in ("done", "error") and sent >= len(j["log"]):
                yield f"data: {json.dumps(dict(type='end', status=j['status']))}\n\n"
                return
            await asyncio.sleep(0.4)
    return StreamingResponse(gen(), media_type="text/event-stream", headers={"Cache-Control": "no-cache"})


class SeedsReq(BaseModel):
    dataset: str
    model: str = "wc"
    method: str = "dalog"
    k: int = 10
    beta: float | None = Field(None, ge=0, le=0.9)   # fraction of spread, e.g. 0.05
    lam: float | None = Field(None, ge=0, le=1)
    theta: int | None = None
    seed: int = 0


def _live_check(name, model):
    g = core.get_graph(name, model)
    if g.n > cfg.DATASET_BY_KEY[name]["live_max_n"]:
        raise HTTPException(400, f"{name} is too large for live runs")
    return g


def _visual_theta(req, g) -> int:
    return min(req.theta or min(cfg.theta_opt(req.model, g.n), cfg.LIVE.visual_default_theta), cfg.LIVE.max_theta)


@app.post("/api/visual/seeds")
def visual_seeds(req: SeedsReq):
    """Seeds of one method plus per-node activation probability and per-community coverage."""
    g = _live_check(req.dataset, req.model)
    lab = core.get_labels(req.dataset, req.model)
    theta = _visual_theta(req, g)
    rr = core.get_rr(req.dataset, req.model, theta, req.seed, check=cfg.METHOD_BY_KEY[req.method]["needs_check"])
    k = min(req.k, cfg.LIVE.visual_max_k)
    res = core.run_method(req.method, g, lab, rr, k, req.seed, beta=req.beta, lam=req.lam)
    seeds = [int(s) for s in res["seeds"]]
    f, cov, sigma = viz.activation(req.dataset, req.model, seeds)
    return dict(seeds=seeds, lam=res.get("lam"), time=res["time"], evals=res.get("evals", 0), sigma=sigma,
                cov=cov.tolist(), reached=int((cov > cfg.OBJECTIVE.reach_threshold).sum()), act=np.round(f, 3).tolist(),
                label=cfg.METHOD_BY_KEY[req.method]["label"])


class TraceReq(SeedsReq):
    pass


@app.post("/api/visual/trace")
def visual_trace(req: TraceReq):
    from src.objective import Objective
    g = _live_check(req.dataset, req.model)
    lab = core.get_labels(req.dataset, req.model)
    theta = _visual_theta(req, g)
    rr = core.get_rr(req.dataset, req.model, theta, req.seed, check=cfg.METHOD_BY_KEY[req.method]["needs_check"])
    k = min(req.k, cfg.LIVE.trace_max_k)
    res = core.run_method(req.method, g, lab, rr, k, req.seed, beta=req.beta, lam=req.lam)
    obj = res.get("obj") or Objective(g.n, 0.0)
    out = viz.celf_trace(rr, obj, k)
    out.update(lam=res.get("lam"), sizes=np.bincount(lab).tolist(), n=g.n, theta=int(rr.size),
               label=cfg.METHOD_BY_KEY[req.method]["label"])
    return out


class CascadeReq(BaseModel):
    dataset: str
    model: str = "wc"
    seeds: list[int]
    seed: int = 0


@app.post("/api/visual/cascade")
def visual_cascade(req: CascadeReq):
    _live_check(req.dataset, req.model)
    return viz.cascade(req.dataset, req.model, req.seeds, req.seed)


class RRReq(BaseModel):
    dataset: str
    model: str = "wc"
    seeds: list[int] = []
    m: int | None = None
    theta: int | None = None
    seed: int = 3


@app.post("/api/visual/rrsets")
def visual_rr(req: RRReq):
    _live_check(req.dataset, req.model)
    return viz.rr_sample(req.dataset, req.model, req.seeds, req.m or cfg.LIVE.rr_demo_sets,
                         min(req.theta or cfg.LIVE.rr_demo_theta, cfg.LIVE.rr_demo_max_theta), req.seed)


@app.get("/api/results")
def results_index():
    return sorted(f[:-4] for f in os.listdir(RESULTS) if f.endswith(".csv"))


@app.get("/api/results/{name}")
def results(name: str):
    if "/" in name or ".." in name:
        raise HTTPException(400)
    out = core.read_csv_rows(name)
    if out is None:
        raise HTTPException(404)
    cols, rows = out
    return dict(columns=cols, rows=rows)


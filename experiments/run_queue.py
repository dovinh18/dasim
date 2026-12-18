"""Run every experiment through a job queue that keeps the machine usable.

At most MAX_JOBS processes at a time (env, default 4), each with RR_THREADS (env, default 4) threads
for RR generation, at below-normal priority. The timing experiments (runtime, reuse) run alone at the
end so their timings are clean. Results do not depend on MAX_JOBS or RR_THREADS.
Usage: python experiments/run_queue.py
"""
import os
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATASETS = ["netscience", "email-eu-core", "polblogs", "ca-hepph", "epinions"]
MAX_JOBS = int(os.environ.get("MAX_JOBS", 4))
LOGS = os.path.join(ROOT, "results", "logs")


def job(script, model=None, dataset=None):
    name = script.replace("exp_", "").replace(".py", "")
    tag = "_".join(x for x in [name, model, dataset] if x)
    return dict(script=script, model=model, dataset=dataset, tag=tag)


# longest first, so the queue drains evenly
BIG = ["ca-hepph", "epinions"]
QUEUE = [job(s, m, d) for d in BIG for m in ["ic", "wc"] for s in ["exp_main.py", "exp_budget.py"]]
QUEUE += [job(s, m) for m in ["ic", "wc"] for s in ["exp_tradeoff.py", "exp_sensitivity.py"]]
QUEUE += [job("exp_certificate.py", m, d) for d in BIG for m in ["ic", "wc"]]
QUEUE += [job("exp_robustness.py"), job("exp_toy.py")]
QUEUE += [job(s, m, d) for d in DATASETS if d not in BIG for m in ["ic", "wc"]
          for s in ["exp_main.py", "exp_budget.py", "exp_certificate.py"]]
ALONE = [job("exp_runtime.py"), job("exp_reuse.py")]
AFTER = ["merge_parts.py", "analysis.py", "poster_stats.py", "make_figures.py"]


def start(j):
    env = {**os.environ, "RR_THREADS": os.environ.get("RR_THREADS", "4")}
    if j["model"]:
        env["DIFF_MODEL"] = j["model"]
    args = [sys.executable, os.path.join("experiments", j["script"])] + ([j["dataset"]] if j["dataset"] else [])
    log = open(os.path.join(LOGS, j["tag"] + ".log"), "w")
    kw = dict(creationflags=0x00004000) if os.name == "nt" else dict(preexec_fn=lambda: os.nice(10))
    print(f"start {j['tag']}", flush=True)
    return subprocess.Popen(args, cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT, **kw)


def drain(queue, max_jobs):
    running, failed = [], []
    while queue or running:
        while queue and len(running) < max_jobs:
            j = queue.pop(0)
            running.append((j, start(j), time.time()))
        time.sleep(5)
        for item in list(running):
            j, p, t0 = item
            if p.poll() is not None:
                print(f"done  {j['tag']} exit={p.returncode} ({time.time() - t0:.0f}s)", flush=True)
                if p.returncode:
                    failed.append(j["tag"])
                running.remove(item)
    return failed


if __name__ == "__main__":
    os.makedirs(LOGS, exist_ok=True)
    t = time.time()
    failed = drain(list(QUEUE), MAX_JOBS) + drain(list(ALONE), 1)
    for s in AFTER:
        subprocess.run([sys.executable, os.path.join("experiments", s)], cwd=ROOT, check=False)
    print(f"ALL_DONE in {time.time() - t:.0f}s; failed: {failed or 'none'}", flush=True)

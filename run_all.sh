#!/usr/bin/env sh
# Reproduce every result and figure. The queue runs at most MAX_JOBS experiments at once (default 4),
# at below-normal priority, so the machine stays usable; results do not depend on MAX_JOBS or RR_THREADS.
set -e
cd "$(dirname "$0")"
python experiments/run_queue.py

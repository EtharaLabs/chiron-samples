"""Gunicorn configuration, loaded automatically when started from this directory.

It carries over the deployment settings the application has always run with:
the same worker recycling, the same grace period for a reloading worker to
finish what it is serving, and the same cleanup of a dead worker's Prometheus
files so a scrape does not keep reporting a process that is gone.
"""
import os

# Where the per-process metric files live. Every worker writes its own, and a
# scrape sums them, so the numbers survive a worker being recycled.
PROMETHEUS_DIR = "/tmp/promdb-argus-metrics"
os.environ.setdefault("PROMETHEUS_MULTIPROC_DIR", PROMETHEUS_DIR)
os.makedirs(os.environ["PROMETHEUS_MULTIPROC_DIR"], exist_ok=True)

#: Each request is handled by an ASGI worker running the application on uvicorn.
worker_class = "uvicorn.workers.UvicornWorker"

bind = "unix:/var/lib/argus/argus.sock"
backlog = 1024

workers = 4
threads = 100

# Each worker is replaced after this many requests, so a slow leak in a
# long-lived worker cannot accumulate.
max_requests = 65535

# A worker being replaced gets this long to finish the requests it is already
# serving before it is killed.
graceful_timeout = 60

# Workers load the application after forking, so a reload picks up new code
# without restarting the master.
preload_app = False

umask = 0o007
accesslog = "/var/log/argus/argus.log"
errorlog = "/var/log/argus/argus.log"


def child_exit(server, worker):
    """Drop the metric files of a worker that has gone away.

    Without this, every recycled worker leaves its counters behind and each
    scrape keeps adding them to the total.
    """
    if not os.environ.get("PROMETHEUS_MULTIPROC_DIR"):
        return
    from prometheus_client import multiprocess
    multiprocess.mark_process_dead(worker.pid)

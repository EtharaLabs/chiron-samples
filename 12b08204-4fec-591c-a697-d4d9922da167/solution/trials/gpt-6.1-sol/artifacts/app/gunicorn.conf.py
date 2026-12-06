import os
from prometheus_client import multiprocess
wsgi_app = 'argus_backend:create_app()'
worker_class = 'uvicorn.workers.UvicornWorker'
workers = 4
bind = 'unix:/var/lib/argus/argus.sock'
umask = 0o007
backlog = 1024
max_requests = 65535
graceful_timeout = 60
accesslog = '/var/log/argus/argus.log'
errorlog = '/var/log/argus/argus.log'


def child_exit(server, worker):
    if os.environ.get('PROMETHEUS_MULTIPROC_DIR'):
        multiprocess.mark_process_dead(worker.pid)

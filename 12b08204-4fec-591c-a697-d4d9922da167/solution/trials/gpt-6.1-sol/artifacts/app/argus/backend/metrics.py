"""Shared request instrumentation with the historical public metric labels."""
import os
from time import perf_counter
from http import HTTPStatus
from prometheus_client import Counter, Histogram, Gauge, generate_latest, CollectorRegistry, multiprocess, CONTENT_TYPE_LATEST
from starlette.responses import Response
from fastapi import Depends
from argus.backend.http import require_login
from argus.backend import metrics_labels as labels
DURATION = Histogram('http_request_duration_seconds', 'HTTP request duration, in seconds',
                     ['method', 'endpoint', 'status'])
TOTAL = Counter('http_request_total', 'Total number of HTTP requests', ['method', 'status'])
EXCEPTIONS = Counter('http_request_exceptions_total',
                     'Total number of HTTP requests which resulted in an exception', ['method', 'status'])
INFO = Gauge('exporter_info', 'Information about the Prometheus Flask exporter', ['version'],multiprocess_mode='max')
INFO.labels('0.23.2').set(1)
COUNTERS = {'http_request_by_endpoint_total': ('Total Requests made', ['endpoint', 'method', 'status']), 'http_request_by_ip_total': ('Total requests by source IP', ['ip', 'endpoint']), 'http_request_ssh_tunnel_total': ('Total requests by SSH tunnel presence', ['ssh_tunnel', 'tunnel_established', 'endpoint']), 'http_request_job_tunnel_total': ('Requests by Jenkins job, release line, client version and SSH tunnel state', [
    'job_name', 'branch', 'client_version', 'ssh_tunnel']), 'http_request_by_user_agent_total': ('Total requests by user agent category and client version', ['user_agent_category', 'client_version', 'endpoint']), 'http_request_tunnel_build_total': ('Requests by Jenkins build id (X-Argus-Build-Id) and SSH tunnel state', ['build_id', 'build_url', 'ssh_tunnel'])}
COUNTERS = {name: Counter(name, desc, fields) for name, (desc, fields) in COUNTERS.items()}


def instrument(app):

    @app.middleware('http')
    async def metrics(request, call_next):
        start = perf_counter()
        response = await call_next(request)
        if request.url.path == '/metrics':
            return response
        route = request.scope.get('route')
        endpoint = route.name if route else 'None'
        status = str(response.status_code)
        method = request.method
        DURATION.labels(method, endpoint, status).observe(perf_counter() - start)
        TOTAL.labels(method, status).inc()
        if getattr(request.state,'unhandled_exception',False):
            EXCEPTIONS.labels(method,status).inc()
        vals = dict(endpoint=endpoint, method=method, status=f'{status} {HTTPStatus(response.status_code).phrase}', ip=request.client.host, ssh_tunnel=labels.ssh_tunnel(request=request), tunnel_established='yes' if request.headers.get('X-Tunnel-Established-At') else 'no', job_name=labels.job_name(
            request=request), branch=labels.branch(request=request), client_version=labels.client_version(request=request), user_agent_category=labels.categorize_user_agent(request.headers.get('User-Agent', '')), build_id=labels.build_id(request=request), build_url=request.headers.get('X-Argus-Build-Url') or '')
        for counter in COUNTERS.values():
            counter.labels(**{k: vals[k] for k in counter._labelnames}).inc()
        return response

    @app.get('/metrics', name='prometheus_metrics', dependencies=[Depends(require_login)] if os.environ.get('PROMETHEUS_MULTIPROC_DIR') else [])
    def metrics_endpoint():
        if os.environ.get('PROMETHEUS_MULTIPROC_DIR'):
            registry = CollectorRegistry()
            multiprocess.MultiProcessCollector(registry)
            data = generate_latest(registry)
        else:
            data = generate_latest()
        return Response(data, headers={'content-type': 'text/plain; version=0.0.4; charset=utf-8'})

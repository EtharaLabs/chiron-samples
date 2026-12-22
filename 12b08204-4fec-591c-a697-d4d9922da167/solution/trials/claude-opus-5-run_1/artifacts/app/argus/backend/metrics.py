"""Prometheus instrumentation for every HTTP request the application serves.

One ASGI-level instrumentation hook feeds every series, so a handler never
touches a counter: request counts, latency and status come from the same place
for pages, API endpoints and the static mount alike.

When ``PROMETHEUS_MULTIPROC_DIR`` is set the metric values live in that
directory's mmap files, shared by every Gunicorn worker, and ``/metrics``
aggregates them at scrape time behind the same authentication the API uses.
"""
import logging
import os
from typing import Callable

from prometheus_client import CollectorRegistry, Counter, Gauge, Histogram, disable_created_metrics
from prometheus_client import multiprocess as pc_multiprocess
from prometheus_client.exposition import choose_encoder
from prometheus_fastapi_instrumentator import Instrumentator
from prometheus_fastapi_instrumentator.metrics import Info

from argus.backend import metrics_labels
from argus.backend.responses import status_text
from argus.backend.urls import ROUTE_DISPATCHED, endpoint_name

LOGGER = logging.getLogger(__name__)

#: Reported as the ``version`` label of ``exporter_info``. Dashboards and alert
#: rules match on it, so it stays at the value the previous exporter reported.
EXPORTER_VERSION = "0.23.2"

#: Scope key set on requests that must not be counted by the request-total and
#: latency series: the metrics endpoint does not measure itself.
DO_NOT_TRACK = "argus_prometheus_do_not_track"
#: Scope key set when an exception escaped the application entirely.
UNHANDLED_EXCEPTION = "argus_unhandled_exception"
#: Scope key set when the response the request first produced could not be
#: encoded. The per-endpoint counter is labelled with the status of that
#: response, so a request whose status was never settled the first time around
#: has never been counted there.
UNENCODABLE_RESPONSE = "argus_unencodable_response"


# Counters are exported without the companion ``_created`` gauge, which the
# series this application has always published do not carry.
disable_created_metrics()


def multiproc_dir() -> str | None:
    return os.environ.get("PROMETHEUS_MULTIPROC_DIR") or os.environ.get("prometheus_multiproc_dir")


def _definition_registry() -> CollectorRegistry:
    """The registry the metric objects are declared on.

    In multiprocess mode the values are written to the shared directory rather
    than held in this registry, and ``/metrics`` builds a fresh registry per
    scrape; the declarations still need somewhere to live.
    """
    return CollectorRegistry()


REGISTRY = _definition_registry()

REQUEST_BY_ENDPOINT = Counter(
    "http_request_by_endpoint_total", "Total Requests made",
    ("endpoint", "method", "status"), registry=REGISTRY,
)
REQUEST_BY_IP = Counter(
    "http_request_by_ip_total", "Total requests by source IP",
    ("ip", "endpoint"), registry=REGISTRY,
)
REQUEST_SSH_TUNNEL = Counter(
    "http_request_ssh_tunnel_total", "Total requests by SSH tunnel presence",
    ("ssh_tunnel", "tunnel_established", "endpoint"), registry=REGISTRY,
)
# The metric that answers "which jobs are not using the tunnel". The
# per-build counter cannot: it mints a series per build, which rules out
# keeping the long ranges that adoption has to be measured over.
REQUEST_JOB_TUNNEL = Counter(
    "http_request_job_tunnel_total",
    "Requests by Jenkins job, release line, client version and SSH tunnel state",
    ("job_name", "branch", "client_version", "ssh_tunnel"), registry=REGISTRY,
)
REQUEST_BY_USER_AGENT = Counter(
    "http_request_by_user_agent_total",
    "Total requests by user agent category and client version",
    # A client too old to send X-Argus-Build-Id is also too old to appear in
    # http_request_job_tunnel_total under its own job. Here it still counts, as
    # an argus-client of version "unknown".
    ("user_agent_category", "client_version", "endpoint"), registry=REGISTRY,
)
REQUEST_TUNNEL_BUILD = Counter(
    "http_request_tunnel_build_total",
    "Requests by Jenkins build id (X-Argus-Build-Id) and SSH tunnel state",
    ("build_id", "build_url", "ssh_tunnel"), registry=REGISTRY,
)

REQUEST_TOTAL = Counter(
    "http_request_total", "Total number of HTTP requests",
    ("method", "status"), registry=REGISTRY,
)
REQUEST_EXCEPTIONS = Counter(
    "http_request_exceptions_total",
    "Total number of HTTP requests which resulted in an exception",
    ("method", "status"), registry=REGISTRY,
)
# The two descriptions below name the exporter these series were first
# published by. They are part of the scrape output, so they are left exactly as
# they have always read rather than renamed under a collector that is gone.
REQUEST_DURATION = Histogram(
    "http_request_duration_seconds", "Flask HTTP request duration in seconds",
    ("method", "endpoint", "status"), registry=REGISTRY,
)
EXPORTER_INFO = Gauge(
    "exporter_info", "Information about the Prometheus Flask exporter",
    ("version",), registry=REGISTRY, multiprocess_mode="max",
)
EXPORTER_INFO.labels(version=EXPORTER_VERSION).set(1)


def record_request(info: Info) -> None:
    """Update every HTTP series from one finished request."""
    request = info.request
    scope = request.scope
    status_code = info.response.status_code if info.response is not None else 500
    name = endpoint_name(request)
    method = request.method

    if scope.get(ROUTE_DISPATCHED):
        # Counters that describe the handler that ran. A request that never
        # reached one (an unknown URL, a disallowed method, a trailing-slash
        # redirect) has no endpoint to attribute, and is left out.
        endpoint = str(name)
        headers = request.headers
        ssh_tunnel = metrics_labels.ssh_tunnel(request)
        if not scope.get(UNENCODABLE_RESPONSE):
            REQUEST_BY_ENDPOINT.labels(
                endpoint=endpoint, method=method, status=status_text(status_code),
            ).inc()
        REQUEST_BY_IP.labels(ip=metrics_labels.remote_addr(request), endpoint=endpoint).inc()
        REQUEST_SSH_TUNNEL.labels(
            ssh_tunnel=ssh_tunnel,
            tunnel_established="yes" if headers.get("X-Tunnel-Established-At") else "no",
            endpoint=endpoint,
        ).inc()
        REQUEST_JOB_TUNNEL.labels(
            job_name=metrics_labels.job_name(request),
            branch=metrics_labels.branch(request),
            client_version=metrics_labels.client_version(request),
            ssh_tunnel=ssh_tunnel,
        ).inc()
        REQUEST_BY_USER_AGENT.labels(
            user_agent_category=metrics_labels.categorize_user_agent(headers.get("User-Agent", "")),
            client_version=metrics_labels.client_version(request),
            endpoint=endpoint,
        ).inc()
        REQUEST_TUNNEL_BUILD.labels(
            build_id=metrics_labels.build_id(request),
            build_url=headers.get("X-Argus-Build-Url") or "",
            ssh_tunnel=ssh_tunnel,
        ).inc()

    if scope.get(DO_NOT_TRACK):
        return

    if scope.get(UNHANDLED_EXCEPTION):
        REQUEST_EXCEPTIONS.labels(method=method, status=str(status_code)).inc()

    REQUEST_DURATION.labels(
        method=method, endpoint=str(name), status=str(status_code),
    ).observe(info.modified_duration)
    REQUEST_TOTAL.labels(method=method, status=str(status_code)).inc()


def build_instrumentator(recorder: Callable[[Info], None] = record_request) -> Instrumentator:
    """The shared instrumentation attached to the application."""
    instrumentator = Instrumentator(
        should_group_status_codes=False,
        should_ignore_untemplated=False,
        should_group_untemplated=False,
        should_instrument_requests_inprogress=False,
        registry=REGISTRY,
    )
    instrumentator.add(recorder)
    return instrumentator


def generate_metrics(accept_header: str | None = None, names: list[str] | None = None) -> tuple[bytes, str]:
    """Render the current metrics, aggregating worker files when sharded.

    The steps are taken in the order the previous exporter took them, down to
    restricting the registry before the worker files are collected into it --
    which is why ``?name[]=`` has never worked in multiprocess mode.
    """
    sharded = multiproc_dir() is not None
    registry = CollectorRegistry() if sharded else REGISTRY

    if names:
        registry = registry.restricted_registry(names)

    if sharded:
        pc_multiprocess.MultiProcessCollector(registry)

    encoder, content_type = choose_encoder(accept_header)
    return encoder(registry), content_type

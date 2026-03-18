"""Prometheus metrics and request tracking."""

from prometheus_client import Counter, Histogram, Gauge

# ── Counters ─────────────────────────────────────────────────
REQUEST_COUNT = Counter(
    "llm_twin_requests_total",
    "Total inference requests",
    ["content_type", "status"],
)

# ── Histograms ───────────────────────────────────────────────
REQUEST_LATENCY = Histogram(
    "llm_twin_request_latency_ms",
    "Request latency in milliseconds",
    ["content_type"],
    buckets=[50, 100, 250, 500, 1000, 2500, 5000, 10000],
)

TOKEN_COUNT = Histogram(
    "llm_twin_token_count",
    "Tokens per request",
    ["direction"],  # input, output
    buckets=[50, 100, 250, 500, 1000, 2000, 4000],
)

# ── Gauges ───────────────────────────────────────────────────
MODEL_LOADED = Gauge("llm_twin_model_loaded", "Whether model is loaded")
ACTIVE_REQUESTS = Gauge("llm_twin_active_requests", "Currently processing requests")

# ── Safety ───────────────────────────────────────────────────
SAFETY_VIOLATIONS = Counter(
    "llm_twin_safety_violations_total",
    "Safety check violations",
    ["violation_type"],
)

HALLUCINATION_FLAGS = Counter(
    "llm_twin_hallucination_flags_total",
    "Flagged potential hallucinations",
)


def track_request(content_type: str, latency_ms: float, status: str = "success"):
    REQUEST_COUNT.labels(content_type=content_type, status=status).inc()
    REQUEST_LATENCY.labels(content_type=content_type).observe(latency_ms)

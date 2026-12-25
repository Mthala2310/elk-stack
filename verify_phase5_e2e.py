#!/usr/bin/env python3
"""
End-to-End System Smoke Test (HTTP-Focused Observability Platform)
Memvalidasi seluruh komponen utama:
1. Report Builder Contract (HTTP top error endpoints & slow requests)
2. AI Copilot Tool Schema (7 HTTP tools), Dispatcher & WIB Shard Index Resolution
3. Incident Worker HTTP Rules Engine (HIGH_5XX_ERROR_RATE, HIGH_4XX_ERROR_RATE, P95 Latency, Repeated Endpoint)
4. Notification Worker Telegram Alert Formatting & Retry Classification
5. Report Worker Telegram Hourly Summary Formatting
6. Automatic WIB (UTC+7) Timezone Normalization
7. FastAPI App Import & Optional Live Elasticsearch Query Validation
"""

import importlib.util
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path("/home/mthala/elk-stack")
if not PROJECT_ROOT.exists():
    PROJECT_ROOT = Path("//wsl.localhost/Ubuntu-24.04/home/mthala/elk-stack")

sys.path.insert(0, str(PROJECT_ROOT / "backend"))
sys.path.insert(0, str(PROJECT_ROOT / "incident-worker"))
sys.path.insert(0, str(PROJECT_ROOT / "notification-worker"))
sys.path.insert(0, str(PROJECT_ROOT / "report-worker"))

print("=" * 65)
print("🚀 STARTING HTTP OBSERVABILITY END-TO-END SMOKE TEST")
print("=" * 65)


def test_1_report_builder_contract():
    print("\n[TEST 1] Report Builder Contract & HTTP Data Mapping...")
    from app.services.report_builder import _top_paths, _slow_samples, _latest_timestamp

    raw_http_paths = {
        "top_error_paths": [
            {"request_path": "/api/payments", "error_count": 42},
            {"request_path": "/api/login?next=/home", "error_count": 15},
        ]
    }
    top_http = _top_paths(raw_http_paths)
    assert len(top_http) == 2, f"Expected 2 paths, got {len(top_http)}"
    assert top_http[0]["path"] == "/api/payments"
    assert top_http[0]["error_count"] == 42
    assert top_http[1]["path"] == "/api/login"
    print("  ✓ HTTP top error paths mapped cleanly with query string stripped")

    raw_http_slow = {
        "slow_requests": [
            {
                "request_path": "/api/orders/checkout",
                "response_time": 4850,
                "status_code": 500,
                "@timestamp": "2026-11-18T08:00:00Z",
            }
        ]
    }
    slow_http = _slow_samples(raw_http_slow)
    assert len(slow_http) == 1
    assert slow_http[0]["path"] == "/api/orders/checkout"
    assert slow_http[0]["response_time_ms"] == 4850
    assert slow_http[0]["status_code"] == 500
    print("  ✓ HTTP slow requests mapped with response_time and status_code")

    ts = _latest_timestamp({"event": {"@timestamp": "2026-10-15T15:55:34Z"}})
    assert ts and "+07:00" in ts and "22:55:34" in ts
    print("  ✓ Latest event timestamp normalized to WIB ISO")


def test_2_ai_copilot_http_tools():
    print("\n[TEST 2] AI Copilot HTTP Tool Schema & Validators...")
    from app.ai.tool_definitions import TOOLS_SCHEMA
    from app.tools.validators import resolve_search_index

    expected_tools = {
        "get_index_info",
        "get_latest_event",
        "search_logs",
        "get_log_summary",
        "get_top_error_paths",
        "get_slow_requests",
        "get_error_peak_hours",
    }
    tool_names = {t["function"]["name"] for t in TOOLS_SCHEMA}
    assert tool_names == expected_tools, f"Mismatch tools: {tool_names}"
    assert "trace_lookup" not in tool_names
    print("  ✓ 7 HTTP tools registered cleanly in TOOLS_SCHEMA")

    resolved = resolve_search_index("app-logs-2026.09.14")
    assert resolved == "app-logs-*", f"Expected app-logs-*, got {resolved}"
    assert resolve_search_index("app-logs-*") == "app-logs-*"
    print("  ✓ resolve_search_index() normalizes daily UTC shards for full WIB queries")


def test_3_incident_worker_http_rules():
    print("\n[TEST 3] Incident Worker HTTP Rules Engine...")
    import rules

    cfg = rules.RuleConfig()

    http_snapshot = {
        "index": "app-logs-*",
        "window_start": "2026-11-18T08:25:00+07:00",
        "window_end": "2026-11-18T08:30:00+07:00",
        "total_events": 500,
        "count_4xx": 20,
        "count_5xx": 30,
    }
    endpoint_snapshot = {
        "exclude_416": True,
        "total_matching_errors": 50,
        "paths_checked": 1,
        "coverage_partial": False,
        "paths": [
            {
                "path": "/api/payments",
                "error_count": 25,
                "status_counts": {"500": 20, "502": 5},
            }
        ],
    }
    latency_snapshot = {
        "unit": "ms",
        "threshold_ms": cfg.latency_threshold_ms,
        "sample_count": 500,
        "p95_ms": 4500.0,
        "slow_request_count": 30,
        "slow_request_rate_percent": 6.0,
    }

    eval_res = rules.evaluate_rules(
        snapshot=http_snapshot,
        config=cfg,
        endpoint_snapshot=endpoint_snapshot,
        latency_snapshot=latency_snapshot,
    )

    assert "HIGH_5XX_ERROR_RATE" in eval_res["triggered_rules"]
    assert "REPEATED_ERROR_ENDPOINT" in eval_res["triggered_rules"]
    assert "HIGH_RESPONSE_TIME" in eval_res["triggered_rules"]
    assert "HIGH_4XX_ERROR_RATE" not in eval_res["triggered_rules"]
    print(f"  ✓ HTTP rules evaluated cleanly: triggered={eval_res['triggered_rules']}")


def test_4_notification_worker_http_alerts():
    print("\n[TEST 4] Notification Worker HTTP Alert Formatting & Retry...")
    spec = importlib.util.spec_from_file_location(
        "notif_worker_module",
        PROJECT_ROOT / "notification-worker" / "worker.py",
    )
    notif_worker = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(notif_worker)

    event_5xx = {
        "event_id": 102,
        "incident_id": 202,
        "rule_id": "HIGH_5XX_ERROR_RATE",
        "endpoint": None,
        "index_pattern": "app-logs-2026.09.14",
        "event_type": "OPEN",
        "occurred_at": "2026-09-14T07:10:00Z",
        "evidence_json": json.dumps({
            "window_start": "2026-09-14T07:05:00Z",
            "window_end": "2026-09-14T07:10:00Z",
            "error_rate_percent": 18.5,
            "error_count": 92,
            "total_events": 500,
        }),
    }
    msg_5xx = notif_worker.build_message(event_5xx)
    assert "Rule: HIGH_5XX_ERROR_RATE" in msg_5xx
    assert "Total HTTP Requests: 500" in msg_5xx
    assert "18.5" in msg_5xx
    print("  ✓ HTTP 5xx Alert formatted cleanly")

    event_rep = {
        "event_id": 103,
        "incident_id": 203,
        "rule_id": "REPEATED_ERROR_ENDPOINT",
        "endpoint": "/api/orders",
        "index_pattern": "app-logs-*",
        "event_type": "OPEN",
        "occurred_at": "2026-09-14T07:15:00Z",
        "evidence_json": json.dumps({
            "window_start": "2026-09-14T07:10:00Z",
            "window_end": "2026-09-14T07:15:00Z",
            "error_count": 18,
            "status_counts": {"500": 15, "502": 3},
        }),
    }
    msg_rep = notif_worker.build_message(event_rep)
    assert "Endpoint: /api/orders" in msg_rep
    assert "HTTP 500: 15" in msg_rep
    print("  ✓ HTTP Repeated Endpoint Alert formatted cleanly")

    assert notif_worker.classify_failure(RuntimeError("Koneksi Telegram gagal: ConnectionError")) == "RETRY"
    assert notif_worker.classify_failure(RuntimeError("Telegram HTTP 401")) == "FAILED_FINAL"
    print("  ✓ ConnectionError retry & HTTP 4xx permanent failure classification verified")


def test_5_report_worker_http_summary():
    print("\n[TEST 5] Report Worker Telegram Hourly HTTP Summary...")
    import telegram_sender as report_sender

    http_report = {
        "report_type": "deterministic_monitoring",
        "index": "app-logs-2026.09.14",
        "period": {
            "start": "2026-09-14T07:00:00+07:00",
            "end": "2026-09-14T08:00:00+07:00",
        },
        "generated_at": "2026-09-14T08:00:05+07:00",
        "total_requests": 1500,
        "status_classes": {"2xx": 1200, "3xx": 100, "4xx": 150, "5xx": 50},
        "status_distribution": {"200": 1200, "404": 150, "500": 50},
        "errors": {
            "total_errors": 200,
            "error_rate_percent": 13.33,
            "client_error_rate_percent": 10.0,
            "server_error_rate_percent": 3.33,
        },
        "top_error_endpoints": [
            {"path": "/api/payments", "error_count": 45},
        ],
        "slow_request_samples": [
            {"path": "/api/orders/checkout", "response_time_ms": 4850},
        ],
        "latest_event_in_index": "2026-09-14T07:59:59+07:00",
        "warnings": [],
        "report_status": "READY",
    }
    text_http = report_sender.build_report_text(http_report)
    assert "Total Requests: 1,500" in text_http
    assert "HTTP 2xx: 1,200" in text_http
    assert "HTTP 5xx: 50" in text_http
    assert "4,850 ms" in text_http or "4850 ms" in text_http
    print("  ✓ HTTP Hourly Report formatted cleanly")


def test_6_wib_timezone_normalization():
    print("\n[TEST 6] Automatic WIB (UTC+7) Timezone Normalization...")
    from app.tools.time_utils import to_wib_str, to_wib_iso

    raw_utc = "2026-10-15T15:55:34.874Z"
    human_wib = to_wib_str(raw_utc)
    iso_wib = to_wib_iso(raw_utc)

    assert "2026-10-15 22:55:34 WIB" in human_wib, f"Expected 22:55:34 WIB, got {human_wib}"
    assert "2026-10-15T22:55:34.874" in iso_wib, f"Expected 22:55:34 in ISO, got {iso_wib}"
    assert "+07:00" in iso_wib, f"Expected +07:00 offset, got {iso_wib}"
    print(f"  ✓ UTC '{raw_utc}' successfully converted to WIB: '{human_wib}'")


def test_7_fastapi_and_optional_live_es():
    print("\n[TEST 7] FastAPI App Import & Optional Live Elasticsearch Validation...")
    from app.main import app
    openapi_paths = set(app.openapi().get("paths", {}).keys())
    assert "/api/ai/chat" in openapi_paths
    assert "/api/reports/generate" in openapi_paths
    assert "/api/tools/log-summary" in openapi_paths
    assert "/api/tools/trace-lookup" not in openapi_paths
    print("  ✓ FastAPI OpenAPI & routes verified cleanly (HTTP-only endpoints registered)")

    from app.es_client import get_es_client
    try:
        es = get_es_client()
        info = es.info()
        print(f"  ✓ Connected to Elasticsearch cluster: '{info.get('cluster_name')}' (v{info.get('version', {}).get('number')})")
    except Exception as exc:
        print(f"  ℹ Live ES check skipped (Docker/ES offline): {type(exc).__name__}")


def run_all_tests():
    test_1_report_builder_contract()
    test_2_ai_copilot_http_tools()
    test_3_incident_worker_http_rules()
    test_4_notification_worker_http_alerts()
    test_5_report_worker_http_summary()
    test_6_wib_timezone_normalization()
    test_7_fastapi_and_optional_live_es()
    print("\n" + "=" * 65)
    print(" ALL END-TO-END SMOKE TESTS PASSED (7/7 SUITES SUCCESSFUL)!")
    print("=" * 65)


if __name__ == "__main__":
    run_all_tests()

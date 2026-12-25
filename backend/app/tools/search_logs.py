from typing import Any
from app.es_client import get_es_client
from app.models import TimeRange
from app.tools.validators import (
    validate_index_pattern,
    validate_limit,
    resolve_search_index,
)
from app.tools.time_utils import to_wib_iso, to_wib_str

SOURCE_FIELDS = [
    "@timestamp",
    "ip_addr",
    "http_method",
    "request_path",
    "http_version",
    "status_code",
    "request_size",
    "referrer",
    "user_agent",
    "response_time",
    "message",
]


def search_logs(
    index: str,
    time_range: TimeRange,
    status_code: int | None = None,
    path: str | None = None,
    keyword: str | None = None,
    limit: int = 20,
    offset: int = 0,
) -> dict:
    index = validate_index_pattern(index)
    search_index = resolve_search_index(index)
    limit = validate_limit(limit)
    if offset < 0:
        raise ValueError("offset tidak boleh negatif")

    es = get_es_client()

    filters: list[dict[str, Any]] = [
        {
            "range": {
                "@timestamp": {
                    "gte": time_range.start.isoformat(),
                    "lte": time_range.end.isoformat(),
                }
            }
        }
    ]

    must: list[dict[str, Any]] = []

    if status_code is not None:
        filters.append({"term": {"status_code": status_code}})

    if path is not None:
        filters.append({"match": {"request_path": path}})

    if keyword is not None:
        must.append({"match": {"message": keyword}})

    query: dict[str, Any] = {"bool": {"filter": filters}}
    if must:
        query["bool"]["must"] = must

    result = es.search(
        index=search_index,
        from_=offset,
        size=limit,
        track_total_hits=True,
        query=query,
        sort=[
            {
                "@timestamp": {
                    "order": "desc",
                }
            }
        ],
        source=SOURCE_FIELDS,
    )
    hits = result["hits"]["hits"]

    total_matches = (
        result["hits"]["total"]["value"]
        if isinstance(result["hits"]["total"], dict)
        else result["hits"]["total"]
    )

    events = []
    for hit in hits:
        src = hit["_source"]
        if "@timestamp" in src:
            src["timestamp_wib"] = to_wib_str(src["@timestamp"])
            src["@timestamp"] = to_wib_iso(src["@timestamp"])
        events.append(src)

    return {
        "index": index,
        "time_range": {
            "start": time_range.start.isoformat(),
            "end": time_range.end.isoformat(),
        },
        "filters": {
            "status_code": status_code,
            "path": path,
            "keyword": keyword,
        },
        "pagination": {
            "offset": offset,
            "limit": limit,
            "total_matches": total_matches,
            "count_returned": len(events),
            "has_more": offset + len(events) < total_matches,
            "next_offset": (
                offset + len(events)
                if offset + len(events) < total_matches
                else None
            ),
        },
        "events": events,
    }

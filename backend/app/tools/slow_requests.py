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
    "response_time",
    "user_agent",
    "message",
]


def get_slow_requests(
    index: str,
    time_range: TimeRange,
    min_response_time: float | None = None,
    limit: int = 10,
    offset: int = 0,
) -> dict:

    index = validate_index_pattern(index)
    search_index = resolve_search_index(index)
    limit = validate_limit(limit)

    if offset < 0:
        raise ValueError("offset tidak boleh negatif")

    if min_response_time is not None and min_response_time < 0:
        raise ValueError("min_response_time tidak boleh negatif")

    es = get_es_client()

    filters: list[dict[str, Any]] = [
        {
            "range": {
                "@timestamp": {
                    "gte": time_range.start.isoformat(),
                    "lte": time_range.end.isoformat(),
                }
            }
        },
        {
            "exists": {
                "field": "response_time"
            }
        },
    ]

    if min_response_time is not None:
        filters.append(
            {
                "range": {
                    "response_time": {
                        "gte": min_response_time
                    }
                }
            }
        )

    query = {
        "bool": {
            "filter": filters
        }
    }

    result = es.search(
        index=search_index,
        from_=offset,
        size=limit,
        track_total_hits=True,
        query=query,
        sort=[
            {
                "response_time": {
                    "order": "desc"
                }
            },
            {
                "@timestamp": {
                    "order": "desc"
                }
            },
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
        source = hit["_source"]
        if "@timestamp" in source:
            source["timestamp_wib"] = to_wib_str(source["@timestamp"])
            source["@timestamp"] = to_wib_iso(source["@timestamp"])
        events.append(source)

    return {
        "index": index,
        "time_range": {
            "start": time_range.start.isoformat(),
            "end": time_range.end.isoformat(),
        },
        "filters": {
            "min_response_time": min_response_time,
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
        "slow_requests": events,
    }

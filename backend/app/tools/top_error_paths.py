from typing import Any
from app.es_client import get_es_client
from app.models import TimeRange

from app.tools.validators import (
    validate_index_pattern,
    validate_limit,
    resolve_search_index,
)


def get_top_error_paths(
    index: str,
    time_range: TimeRange,
    error_class: str = "all",
    limit: int = 10,
) -> dict:

    index = validate_index_pattern(index)
    search_index = resolve_search_index(index)
    limit = validate_limit(limit)

    error_class = error_class.lower()

    if error_class not in {"all", "4xx", "5xx"}:
        raise ValueError("error_class hanya boleh: all, 4xx, atau 5xx")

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

    if error_class == "4xx":
        filters.append(
            {"range": {"status_code": {"gte": 400, "lt": 500}}}
        )
    elif error_class == "5xx":
        filters.append(
            {"range": {"status_code": {"gte": 500, "lt": 600}}}
        )
    else:
        filters.append(
            {"range": {"status_code": {"gte": 400, "lt": 600}}}
        )

    result = es.search(
        index=search_index,
        size=0,
        track_total_hits=True,
        query={"bool": {"filter": filters}},
        aggs={
            "top_error_paths": {
                "terms": {
                    "field": "request_path.keyword",
                    "size": limit,
                    "order": {"_count": "desc"},
                }
            }
        },
    )

    total_error_events = result["hits"]["total"]["value"]
    buckets = result["aggregations"]["top_error_paths"]["buckets"]

    top_paths = []
    for bucket in buckets:
        error_count = bucket["doc_count"]
        percentage = (
            round((error_count / total_error_events) * 100, 2)
            if total_error_events > 0
            else 0.0
        )
        top_paths.append({
            "request_path": bucket["key"],
            "error_count": error_count,
            "percentage_of_error_events": percentage,
        })

    return {
        "index": index,
        "time_range": {
            "start": time_range.start.isoformat(),
            "end": time_range.end.isoformat(),
        },
        "error_class": error_class,
        "total_error_events": total_error_events,
        "limit": limit,
        "count_returned": len(top_paths),
        "top_error_paths": top_paths,
    }

from app.es_client import get_es_client
from app.models import TimeRange
from app.tools.validators import validate_index_pattern, resolve_search_index
from app.tools.error_rules import (
    TECHNICAL_4XX,
    BUSINESS_4XX,
)


def get_log_summary(
    index: str,
    time_range: TimeRange,
) -> dict:

    # 1. Validasi index pattern & resolusi shard harian WIB (UTC+7)
    index = validate_index_pattern(index)
    search_index = resolve_search_index(index)

    # 2. Siapkan koneksi Elasticsearch
    es = get_es_client()

    # 3. Filter rentang waktu
    query = {
        "bool": {
            "filter": [
                {
                    "range": {
                        "@timestamp": {
                            "gte": time_range.start.isoformat(),
                            "lte": time_range.end.isoformat(),
                        }
                    }
                }
            ]
        }
    }

    # 4. Jalankan satu request agregasi HTTP Access Log
    result = es.search(
        index=search_index,
        size=0,
        track_total_hits=True,
        query=query,
        aggs={
            "status_distribution": {
                "terms": {
                    "field": "status_code",
                    "size": 20,
                }
            },
            "status_2xx": {
                "filter": {
                    "range": {
                        "status_code": {
                            "gte": 200,
                            "lt": 300,
                        }
                    }
                }
            },
            "status_3xx": {
                "filter": {
                    "range": {
                        "status_code": {
                            "gte": 300,
                            "lt": 400,
                        }
                    }
                }
            },
            "status_4xx": {
                "filter": {
                    "range": {
                        "status_code": {
                            "gte": 400,
                            "lt": 500,
                        }
                    }
                }
            },
            "status_5xx": {
                "filter": {
                    "range": {
                        "status_code": {
                            "gte": 500,
                            "lt": 600,
                        }
                    }
                }
            },
            "technical_4xx": {
                "filter": {
                    "terms": {
                        "status_code": sorted(TECHNICAL_4XX)
                    }
                }
            },
            "business_4xx": {
                "filter": {
                    "terms": {
                        "status_code": sorted(BUSINESS_4XX)
                    }
                }
            },
        },
    )

    total_events = result["hits"]["total"]["value"]

    count_2xx = result["aggregations"]["status_2xx"]["doc_count"]
    count_3xx = result["aggregations"]["status_3xx"]["doc_count"]
    count_4xx = result["aggregations"]["status_4xx"]["doc_count"]
    count_5xx = result["aggregations"]["status_5xx"]["doc_count"]

    count_technical = result["aggregations"]["technical_4xx"]["doc_count"]
    count_business = result["aggregations"]["business_4xx"]["doc_count"]
    count_unclassified = max(0, count_4xx - count_technical - count_business)

    total_errors = count_4xx + count_5xx

    status_distribution = {
        str(bucket["key"]): bucket["doc_count"]
        for bucket in result["aggregations"]["status_distribution"]["buckets"]
    }

    def calculate_rate(count: int) -> float:
        if total_events == 0:
            return 0.0
        return round((count / total_events) * 100, 2)

    return {
        "index": index,
        "time_range": {
            "start": time_range.start.isoformat(),
            "end": time_range.end.isoformat(),
        },
        "total_events": total_events,
        "status_classes": {
            "2xx": count_2xx,
            "3xx": count_3xx,
            "4xx": count_4xx,
            "5xx": count_5xx,
        },
        "status_distribution": status_distribution,
        "errors": {
            "total_errors": total_errors,
            "client_errors_4xx": count_4xx,
            "server_errors_5xx": count_5xx,
            "error_rate_percent": calculate_rate(total_errors),
            "client_error_rate_percent": calculate_rate(count_4xx),
            "server_error_rate_percent": calculate_rate(count_5xx),
        },
        "error_categories": {
            "technical_4xx": {
                "count": count_technical,
                "rate_percent": calculate_rate(count_technical),
            },
            "business_4xx": {
                "count": count_business,
                "rate_percent": calculate_rate(count_business),
            },
            "unclassified_4xx": {
                "count": count_unclassified,
                "rate_percent": calculate_rate(count_unclassified),
            },
            "server_5xx": {
                "count": count_5xx,
                "rate_percent": calculate_rate(count_5xx),
            },
        },
    }

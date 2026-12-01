from datetime import date, datetime
from decimal import Decimal
from typing import Any
import json


def to_json_safe(value: Any) -> Any:
    """Recursively convert Decimal, datetime, and nested structures into JSON-serializable types."""
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, dict):
        return {str(k): to_json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [to_json_safe(item) for item in value]
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    return str(value)


def safe_json_dumps(value: Any, **kwargs) -> str:
    """Serialize any Python structure safely to JSON, converting Decimals and dates."""
    return json.dumps(to_json_safe(value), **kwargs)

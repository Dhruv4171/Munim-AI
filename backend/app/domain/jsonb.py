from __future__ import annotations

import json

from psycopg.types.json import Jsonb


def jsonb(value) -> Jsonb:
    return Jsonb(value, dumps=lambda obj: json.dumps(obj, default=str))

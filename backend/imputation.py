"""Traceable imputation for missing sensor values.

The simulator can emit deliberately faulty readings (missing value, duplicated
timestamp, out-of-range spike) so the data-quality monitor has something real
to detect. Models must never consume ``None``, so this module replaces missing
values with the last known good value and records exactly what it changed.
"""

from collections import defaultdict


class Imputer:
    def __init__(self):
        self._last_good = {}
        self._counts = defaultdict(int)

    def impute(self, reading):
        cleaned = dict(reading)
        imputed = []
        for field in ("temperature", "vibration", "pressure", "energy"):
            value = cleaned.get(field)
            if value is None:
                previous = self._last_good.get(reading.get("equipment_id"), {}).get(field)
                cleaned[field] = previous if previous is not None else 0.0
                imputed.append(field)
                self._counts[field] += 1
            else:
                self._last_good.setdefault(reading.get("equipment_id"), {})[field] = value
        cleaned["imputed_fields"] = imputed
        cleaned["imputed"] = bool(imputed)
        return cleaned

    def status(self):
        return {
            "total_imputed": sum(self._counts.values()),
            "by_field": dict(self._counts),
        }

    def clear(self):
        self._last_good.clear()
        self._counts.clear()

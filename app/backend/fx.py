"""Dated sample FX rates (INR per 1 unit of foreign currency). The rate on or before the expense date applies (§1.3)."""
from __future__ import annotations

import json
from bisect import bisect_right
from datetime import date

from app.config import DATA_DIR

SUPPORTED = ("INR", "USD", "EUR", "GBP", "AED", "SGD")


class UnsupportedCurrency(ValueError):
    pass


class NoRateAvailable(ValueError):
    pass


class FxTable:
    def __init__(self, path=None):
        raw = json.loads((path or DATA_DIR / "fx_rates.json").read_text())
        # {currency: ([sorted dates], [rates])}
        self._series = {
            cur: (sorted(date.fromisoformat(d) for d in series), None) for cur, series in raw["rates"].items()
        }
        self._rates = {
            cur: {date.fromisoformat(d): r for d, r in series.items()} for cur, series in raw["rates"].items()
        }

    def rate(self, currency: str, on: date) -> tuple[float, date]:
        """Return (rate, rate_date) for `currency` valid on `on`."""
        cur = currency.upper()
        if cur == "INR":
            return 1.0, on
        if cur not in self._rates:
            raise UnsupportedCurrency(cur)
        dates = self._series[cur][0]
        i = bisect_right(dates, on)
        if i == 0:
            raise NoRateAvailable(f"no {cur} rate on or before {on.isoformat()}")
        d = dates[i - 1]
        return self._rates[cur][d], d

    def to_inr(self, amount: float, currency: str, on: date) -> tuple[float, float, date]:
        rate, rdate = self.rate(currency, on)
        return round(amount * rate, 2), rate, rdate

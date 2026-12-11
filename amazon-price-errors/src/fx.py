"""Currency conversion with the European Central Bank's official daily rates (frankfurter.app, free, no key).
Falls back to recent fixed rates if the service is unreachable."""

import requests

FALLBACK_PER_EUR = {"EUR": 1.0, "USD": 1.08, "GBP": 0.85, "CAD": 1.50, "MXN": 19.5, "BRL": 6.2, "INR": 92.0,
                    "AUD": 1.65, "JPY": 165.0, "PLN": 4.3, "SEK": 11.3}


class FX:
    def __init__(self):
        self.rates = dict(FALLBACK_PER_EUR)
        self.source = "fallback"
        try:
            r = requests.get("https://api.frankfurter.app/latest", params={"from": "EUR"}, timeout=10)
            if r.ok:
                self.rates.update({k: float(v) for k, v in r.json().get("rates", {}).items()})
                self.source = "ECB " + r.json().get("date", "")
        except Exception:
            pass

    def convert(self, amount: float, frm: str, to: str) -> float | None:
        if frm not in self.rates or to not in self.rates:
            return None
        return amount / self.rates[frm] * self.rates[to]

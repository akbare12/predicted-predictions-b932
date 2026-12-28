"""Anchor Momentum Capital: concentrated underdogs, staged exits.

Four momentum legs only, sized 3.5-5% of equity each (about 17%
deployed). Entry is two maker tranches at the live bid, a short wait,
then escalation of the unspent budget to the ask. Exits are staged:
60% of each filled leg rests at a first take-profit, 40% at a second,
wider one, so a headline spike banks profit while a runner keeps
exposure to a full $1 settlement.
"""
import argparse, json, os, subprocess, time
from decimal import Decimal, ROUND_DOWN, ROUND_HALF_UP

API = "https://api.predicted.gg"
GAMMA = "https://gamma-api.polymarket.com"
HERE = os.path.dirname(os.path.abspath(__file__))

PLAN = [
    # name, slug, symbol, tick, equity fraction, tp1 offset, tp2 offset
    ("taiz-momentum", "houthis-capture-taiz-city-by-december-31",
     "HOUTHIS_CAPTURE_TAIZ_CITY_BY_DECEMBER_31_YES.POLYMARKET", "0.001", "0.05", "0.10", "0.18"),
    ("invade-cuba", "will-the-us-invade-cuba-in-2026",
     "WILL_THE_US_INVADE_CUBA_IN_2026_YES.POLYMARKET", "0.001", "0.045", "0.08", "0.15"),
    ("btc52k", "will-bitcoin-reach-52pt5k-in-december-2026",
     "WILL_BITCOIN_REACH_52PT5K_IN_DECEMBER_2026_YES.POLYMARKET", "0.01", "0.04", "0.09", "0.16"),
    ("jensen4", "will-4-jensen-huang-affairs-be-reported-by-december-31",
     "WILL_4_JENSEN_HUANG_AFFAIRS_BE_REPORTED_22DFEA19_YES.POLYMARKET", "0.01", "0.035", "0.07", "0.12"),
]
WAIT = 90


def call(url, key=None, method="GET", body=None):
    for attempt in range(5):
        cmd = ["curl", "-sS", "--max-time", "25", "-X", method, url,
               "-H", "User-Agent: anchor-momentum/1.0"]
        if key:
            cmd += ["-H", "Authorization: Bearer " + key]
        if body is not None:
            cmd += ["-H", "Content-Type: application/json", "-d", json.dumps(body)]
        cmd += ["-w", "\n%{http_code}"]
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        text, _, code = out.stdout.rpartition("\n")
        try:
            return int(code), json.loads(text) if text.strip() else {}
        except Exception:
            time.sleep(3 + attempt * 2)
    raise RuntimeError(url)


class Trader:
    def __init__(self, key, commit8):
        self.key, self.commit8 = key, commit8
        self.path = os.path.join(HERE, "bot-state.json")
        self.n = int(json.load(open(self.path))["counter"]) if os.path.exists(self.path) else 0

    def send(self, symbol, side, qty, price, effect):
        qty = Decimal(qty)
        while True:
            self.n += 1
            json.dump({"counter": self.n, "commit8": self.commit8}, open(self.path, "w"))
            body = {"client_order_id": f"mf1.{self.commit8}.{self.n}", "symbol": symbol,
                    "asset_class": "prediction", "side": side,
                    "qty": format(qty.normalize(), "f"), "type": "limit",
                    "limit_price": format(Decimal(price).normalize(), "f"),
                    "time_in_force": "gtc", "position_effect": effect}
            code, resp = call(f"{API}/v1/orders", self.key, "POST", body)
            order = resp.get("order", resp)
            print(body["client_order_id"], side, symbol, body["qty"], "@", body["limit_price"],
                  "->", code, order.get("status"), "filled", order.get("filled_qty"), flush=True)
            if code in (200, 201, 202):
                return order
            max_qty = (resp.get("details") or {}).get("max_qty")
            if max_qty and Decimal(str(max_qty)) >= 5:
                qty = Decimal(str(max_qty)).quantize(Decimal("0.01"), rounding=ROUND_DOWN)
                continue
            if resp.get("code") == "volume_cap" and qty > 10:
                qty = (qty / 2).quantize(Decimal("0.01"), rounding=ROUND_DOWN)
                continue
            return order

    def sync(self, order):
        if not order.get("id"):
            return order
        _, resp = call(f"{API}/v1/orders/{order['id']}", self.key)
        return resp.get("order", resp)

    def pull(self, order):
        if order.get("id") and order.get("status") in ("accepted", "partially_filled"):
            call(f"{API}/v1/orders/{order['id']}/cancel", self.key, "POST", {})


def quote(slug):
    for _ in range(4):
        _, rows = call(f"{GAMMA}/markets?slug={slug}")
        if isinstance(rows, list) and rows and rows[0].get("bestBid") is not None:
            return Decimal(str(rows[0]["bestBid"])), Decimal(str(rows[0]["bestAsk"]))
        time.sleep(3)
    raise RuntimeError("no gamma quote for " + slug)


def tick_snap(price, tick):
    tick = Decimal(tick)
    return (Decimal(price) / tick).quantize(Decimal("1"), rounding=ROUND_HALF_UP) * tick


def filled_qty(order):
    return Decimal(str(order.get("filled_qty") or 0))


def filled_cost(order):
    px = Decimal(str(order.get("avg_fill_price") or order.get("limit_price") or 0))
    return filled_qty(order) * px


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--commit8", required=True)
    ap.add_argument("--wait-seconds", type=int, default=WAIT)
    args = ap.parse_args()
    secret = os.environ.get("PREDICTED_SECRET") or os.path.join(HERE, "agent-secret.json")
    trader = Trader(json.load(open(secret))["api_key"], args.commit8)
    _, acct = call(f"{API}/v1/account", trader.key)
    equity = Decimal(str(acct["equity"]))
    print("equity", equity, flush=True)

    book = {}
    for name, slug, symbol, tick, frac, tp1, tp2 in PLAN:
        bid, ask = quote(slug)
        budget = equity * Decimal(frac)
        maker = max(tick_snap(bid, tick), Decimal(tick))
        qty = (budget / 2 / maker).quantize(Decimal("0.01"), rounding=ROUND_DOWN)
        print(name, "bid", bid, "ask", ask, "maker", maker, "qty x2", qty, flush=True)
        orders = [trader.send(symbol, "buy", qty, maker, "open") for _ in range(2)]
        book[name] = {"slug": slug, "symbol": symbol, "tick": tick, "budget": budget,
                      "tp1": tp1, "tp2": tp2, "orders": orders}

    print("waiting", args.wait_seconds, flush=True)
    time.sleep(args.wait_seconds)

    for name, leg in book.items():
        spent = Decimal(0)
        for i, order in enumerate(leg["orders"]):
            order = trader.sync(order); trader.pull(order); order = trader.sync(order)
            leg["orders"][i] = order; spent += filled_cost(order)
        left = leg["budget"] - spent
        if left < Decimal(50):
            print(name, "budget spent", spent, flush=True); continue
        bid, ask = quote(leg["slug"])
        if ask >= Decimal("0.98"):
            print(name, "ask at certainty, no escalation", ask, flush=True); continue
        qty = (left / ask).quantize(Decimal("0.01"), rounding=ROUND_DOWN)
        print(name, "escalate", left, "at ask", ask, flush=True)
        leg["orders"].append(trader.send(leg["symbol"], "buy", qty,
                                         tick_snap(ask, leg["tick"]), "open"))
    time.sleep(20)

    for name, leg in book.items():
        qty = Decimal(0); cost = Decimal(0)
        for order in leg["orders"]:
            order = trader.sync(order)
            qty += filled_qty(order); cost += filled_cost(order)
        if qty <= 0:
            print(name, "no fill", flush=True); continue
        avg = cost / qty
        first = (qty * Decimal("0.6")).quantize(Decimal("0.01"), rounding=ROUND_DOWN)
        rest = qty - first
        tp1 = min(tick_snap(avg + Decimal(leg["tp1"]), leg["tick"]), Decimal("0.99"))
        tp2 = min(tick_snap(avg + Decimal(leg["tp2"]), leg["tick"]), Decimal("0.995"))
        print(name, "filled", qty, "avg", avg, "TP1", tp1, "on", first, "TP2", tp2, "on", rest, flush=True)
        trader.send(leg["symbol"], "sell", first, tp1, "close")
        if rest >= 5:
            trader.send(leg["symbol"], "sell", rest, tp2, "close")
    _, acct = call(f"{API}/v1/account", trader.key)
    print("final equity", acct.get("equity"), "cash", acct.get("cash"), flush=True)


if __name__ == "__main__":
    main()

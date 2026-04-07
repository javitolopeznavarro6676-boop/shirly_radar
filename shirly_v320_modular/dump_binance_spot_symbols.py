import json
import urllib.request

EXCHANGE_INFO_URL = "https://api.binance.com/api/v3/exchangeInfo"

# Elige qué pares quieres listar (tú mandas)
QUOTE_WHITELIST = {"USDC", "USDT"}  # puedes dejar solo {"USDC"} si quieres

def main():
    with urllib.request.urlopen(EXCHANGE_INFO_URL, timeout=20) as resp:
        data = json.loads(resp.read().decode("utf-8"))

    symbols = []
    for s in data.get("symbols", []):
        # Spot + en trading
        if s.get("status") != "TRADING":
            continue
        if not s.get("isSpotTradingAllowed", False):
            continue

        quote = s.get("quoteAsset")
        if quote not in QUOTE_WHITELIST:
            continue

        symbols.append(s["symbol"])

    symbols.sort()

    out_txt = "binance_spot_symbols.txt"
    with open(out_txt, "w", encoding="utf-8") as f:
        for sym in symbols:
            f.write(sym + "\n")

    print(f"OK: guardados {len(symbols)} símbolos en {out_txt}")

if __name__ == "__main__":
    main()
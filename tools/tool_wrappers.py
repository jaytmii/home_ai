"""
tool_wrappers.py — actual implementations behind the tool schemas.
Every tool takes simple arguments and returns a string.
"""
import asyncio
from datetime import datetime
import requests
import os
from dotenv import load_dotenv
load_dotenv()

async def web_search(query: str, max_results: int = 5) -> str:
    """Search the web via local SearXNG instance."""
    url = f"{os.getenv("SEARCHING_URL")}/search"
    params = {"q": query, "format": "json"}
    try:
        def _fetch():
            return requests.get(url, params=params, timeout=20).json()

        data = await asyncio.to_thread(_fetch)
        results = data.get("results", [])[:max_results]

        if not results:
            return f"No results found for: {query}"

        lines = [f"Search results for '{query}':\n"]
        for i, r in enumerate(results, 1):
            lines.append(f"{i}. {r.get('title', 'Untitled')}")
            lines.append(f"   {r.get('content', '')}")
            lines.append(f"   Source: {r.get('url', '')}\n")
        return "\n".join(lines)
    except Exception as e:
        return f"Search failed: {e}"


async def get_current_time() -> str:
    """Current date and time."""
    now = datetime.now()
    return now.strftime("It is %A, %B %d, %Y at %I:%M %p (%Z).")


async def get_stock_price(ticker: str) -> str:
    """Current price and recent performance for a stock or ETF."""
    try:
        import yfinance as yf

        def _fetch():
            t = yf.Ticker(ticker)
            info = t.info
            hist = t.history(period="5d").dropna(subset=["Close"])
            return info, hist

        info, hist = await asyncio.to_thread(_fetch)

        name = info.get("longName", ticker)
        currency = info.get("currency", "USD")

        # Prefer history for the price; fall back to info if the bars are empty
        if not hist.empty:
            latest = float(hist["Close"].iloc[-1])
            first = float(hist["Close"].iloc[0])
            change = ((latest - first) / first) * 100
        else:
            latest = info.get("currentPrice") or info.get("regularMarketPrice")
            change = None

        if latest is None:
            return f"Could not get a current price for '{ticker}'. Check the symbol."

        lines = [
            f"{name} ({ticker.upper()})",
            f"Current price: {latest:.2f} {currency}",
        ]

        if change is not None:
            lines.append(f"5-day change: {change:+.2f}%")

        cap = info.get("marketCap")
        if cap:
            if cap >= 1e12:
                lines.append(f"Market cap: ${cap / 1e12:.2f}T")
            elif cap >= 1e9:
                lines.append(f"Market cap: ${cap / 1e9:.1f}B")
            else:
                lines.append(f"Market cap: ${cap / 1e6:.1f}M")

        if info.get("trailingPE"):
            lines.append(f"P/E ratio: {info['trailingPE']:.2f}")

        low = info.get("fiftyTwoWeekLow")
        high = info.get("fiftyTwoWeekHigh")
        if low and high:
            lines.append(f"52-week range: {low:.2f} – {high:.2f}")

        return "\n".join(lines)

    except Exception as e:
        return f"Could not fetch data for '{ticker}': {e}"


async def fetch_url(url: str, max_chars: int = 6000) -> str:
    """Fetch a web page and return its main text content."""
    try:
        import trafilatura

        def _fetch():
            downloaded = trafilatura.fetch_url(url)
            if downloaded is None:
                return None
            return trafilatura.extract(downloaded, include_comments=False, include_tables=True)

        text = await asyncio.to_thread(_fetch)

        if not text:
            return f"Could not extract readable content from {url}"

        if len(text) > max_chars:
            text = text[:max_chars] + "\n\n[...truncated]"

        return f"Content from {url}:\n\n{text}"

    except Exception as e:
        return f"Failed to fetch {url}: {e}"

async def get_market_movers(screen: str = "day_gainers", count: int = 15) -> str:
    """Top movers across the market. screen: day_gainers, day_losers, most_actives."""
    try:
        import yfinance as yf

        allowed = {"day_gainers", "day_losers", "most_actives"}
        if screen not in allowed:
            return f"Unknown screen '{screen}'. Use: {', '.join(sorted(allowed))}."

        count = max(1, min(int(count), 25))

        def _fetch():
            return yf.screen(screen, count=count)

        data = await asyncio.to_thread(_fetch)
        quotes = data.get("quotes", []) if isinstance(data, dict) else []

        if not quotes:
            return f"No results returned for {screen}."

        lines = [f"{screen.replace('_', ' ').title()}:"]
        for q in quotes:
            sym = q.get("symbol", "?")
            name = q.get("shortName", "")
            price = q.get("regularMarketPrice")
            change = q.get("regularMarketChangePercent")
            if price is None or change is None:
                continue
            lines.append(f"{sym} ({name}): {price:.2f} ({change:+.2f}%)")

        return "\n".join(lines)

    except AttributeError:
        return "This yfinance version has no screener. Upgrade with: pip install -U yfinance"
    except Exception as e:
        return f"Could not fetch {screen}: {e}"

async def movers_with_context(screen: str = "day_gainers", count: int = 15, period: str = "3mo") -> str:
    """Today's top movers, each with its performance over a longer lookback."""
    try:
        import yfinance as yf

        def _fetch_movers():
            return yf.screen(screen, count=max(1, min(int(count), 25)))

        data = await asyncio.to_thread(_fetch_movers)
        quotes = data.get("quotes", []) if isinstance(data, dict) else []
        if not quotes:
            return f"No results for {screen}."

        symbols = [q["symbol"] for q in quotes if q.get("symbol")]
        today = {q["symbol"]: q.get("regularMarketChangePercent") for q in quotes}

        def _fetch_history():
            hist = yf.download(symbols, period=period, progress=False,
                               group_by="ticker", auto_adjust=True, threads=True)
            rows = []
            for sym in symbols:
                try:
                    closes = (hist[sym]["Close"] if len(symbols) > 1 else hist["Close"]).dropna()
                    if len(closes) < 10:
                        continue
                    first, last = float(closes.iloc[0]), float(closes.iloc[-1])
                    period_change = ((last - first) / first) * 100

                    # trend before today: where was it a week ago vs the period start
                    week_ago = float(closes.iloc[-6]) if len(closes) > 6 else first
                    prior_week = ((week_ago - first) / first) * 100

                    peak = float(closes.max())
                    off_high = ((last - peak) / peak) * 100

                    rows.append((sym, today.get(sym), period_change, prior_week, off_high))
                except Exception:
                    continue
            return rows

        rows = await asyncio.to_thread(_fetch_history)
        if not rows:
            return "Got movers but no history for them."

        lines = [f"{screen.replace('_', ' ').title()} with {period} context:",
                 "ticker | today | period | trend before today | from period high"]
        for sym, t, p, pw, oh in rows:
            t_str = f"{t:+.1f}%" if t is not None else "n/a"
            lines.append(f"{sym}: {t_str} | {p:+.1f}% | {pw:+.1f}% | {oh:+.1f}%")

        return "\n".join(lines)

    except Exception as e:
        return f"Could not fetch movers with context: {e}"

async def get_momentum(ticker: str, period: str = "6mo") -> str:
    """Momentum indicators for a ticker: moving averages, RSI, and recent trend."""
    try:
        import yfinance as yf

        def _fetch():
            t = yf.Ticker(ticker)
            hist = t.history(period=period).dropna(subset=["Close"])
            return t.info.get("longName", ticker), hist

        name, hist = await asyncio.to_thread(_fetch)

        if len(hist) < 50:
            return f"Not enough history for '{ticker}' to compute momentum."

        closes = hist["Close"]
        last = float(closes.iloc[-1])

        ma20 = float(closes.rolling(20).mean().iloc[-1])
        ma50 = float(closes.rolling(50).mean().iloc[-1])
        ma200 = float(closes.rolling(200).mean().iloc[-1]) if len(closes) >= 200 else None

        # RSI, 14-day
        delta = closes.diff()
        gain = delta.clip(lower=0).rolling(14).mean()
        loss = (-delta.clip(upper=0)).rolling(14).mean()
        rs = gain / loss
        rsi = float((100 - (100 / (1 + rs))).iloc[-1])

        def pct_change_over(days):
            if len(closes) <= days:
                return None
            past = float(closes.iloc[-days - 1])
            return ((last - past) / past) * 100

        lines = [
            f"{name} ({ticker.upper()}) — momentum over {period}",
            f"Price: {last:.2f}",
            "",
            f"vs 20-day avg ({ma20:.2f}): {((last - ma20) / ma20) * 100:+.1f}%",
            f"vs 50-day avg ({ma50:.2f}): {((last - ma50) / ma50) * 100:+.1f}%",
        ]
        if ma200:
            lines.append(f"vs 200-day avg ({ma200:.2f}): {((last - ma200) / ma200) * 100:+.1f}%")

        lines.append("")
        lines.append(f"20-day avg is {'above' if ma20 > ma50 else 'below'} the 50-day avg")
        lines.append(f"RSI(14): {rsi:.1f}")

        lines.append("")
        for label, days in [("5 days", 5), ("1 month", 21), ("3 months", 63)]:
            c = pct_change_over(days)
            if c is not None:
                lines.append(f"Change over {label}: {c:+.1f}%")

        peak = float(closes.max())
        lines.append(f"From {period} high ({peak:.2f}): {((last - peak) / peak) * 100:+.1f}%")

        return "\n".join(lines)

    except Exception as e:
        return f"Could not compute momentum for '{ticker}': {e}"

TOOL_REGISTRY = {
    "web_search": web_search,
    "get_current_time": get_current_time,
    "get_stock_price": get_stock_price,
    "get_market_movers": get_market_movers,
    "movers_with_context": movers_with_context,
    "get_momentum":get_momentum,
    "fetch_url": fetch_url
}
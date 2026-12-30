"""Tool schemas for agentic usage"""
WEB_SEARCH = {
    "type": "function",
    "function": {
        "name": "web_search",
        "description": "Search the web for current information. Use for anything recent, or facts you're unsure of.",
        "parameters": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "The search query"}
            },
            "required": ["query"]
        }
    }
}

GET_CURRENT_TIME = {
    "type": "function",
    "function": {
        "name": "get_current_time",
        "description": "Get the current date and time. Use when the user refers to 'today', 'now', 'this week', or any relative time.",
        "parameters": {"type": "object", "properties": {}, "required": []}
    }
}

GET_STOCK_PRICE = {
    "type": "function",
    "function": {
        "name": "get_stock_price",
        "description": "Get the current price and recent performance of a stock, ETF, or index by ticker symbol. Use whenever a specific security is mentioned. Never guess at prices.",
        "parameters": {
            "type": "object",
            "properties": {
                "ticker": {
                    "type": "string",
                    "description": "Ticker symbol, e.g. AAPL, VTI, SPY"
                }
            },
            "required": ["ticker"]
        }
    }
}

FETCH_URL = {
    "type": "function",
    "function": {
        "name": "fetch_url",
        "description": "Fetch and read the full text of a web page. Use after web_search when a result looks relevant and you need more than the snippet.",
        "parameters": {
            "type": "object",
            "properties": {
                "url": {"type": "string", "description": "Full URL including https://"}
            },
            "required": ["url"]
        }
    }
}

GET_MARKET_MOVERS = {
    "type": "function",
    "function": {
        "name": "get_market_movers",
        "description": "Get the biggest stock movers across the market today. Use for questions about what is up or down, or the most active stocks.",
        "parameters": {
            "type": "object",
            "properties": {
                "screen": {
                    "type": "string",
                    "enum": ["day_gainers", "day_losers", "most_actives"],
                    "description": "Which list to fetch"
                },
                "count": {"type": "integer", "description": "How many results, max 25"}
            },
            "required": ["screen"]
        }
    }
}

MOVERS_WITH_CONTEXT = {
    "type": "function",
    "function": {
        "name": "movers_with_context",
        "description": "Get today's biggest market movers along with each one's longer-term price history. Use when asked which moves were predictable, which stocks were already trending before today, or for movers plus context rather than just today's numbers.",
        "parameters": {
            "type": "object",
            "properties": {
                "screen": {
                    "type": "string",
                    "enum": ["day_gainers", "day_losers", "most_actives"],
                    "description": "Which list of movers to pull"
                },
                "count": {
                    "type": "integer",
                    "description": "How many movers, max 25. Default 15."
                },
                "period": {
                    "type": "string",
                    "enum": ["1mo", "3mo", "6mo", "1y"],
                    "description": "Lookback window for the historical context. Default 3mo."
                }
            },
            "required": ["screen"]
        }
    }
}

GET_MOMENTUM = {
    "type": "function",
    "function": {
        "name": "get_momentum",
        "description": "Get momentum indicators for a stock — moving averages, RSI, and trend over several timeframes. Use when asked whether something is trending, overbought, oversold, or gaining or losing steam.",
        "parameters": {
            "type": "object",
            "properties": {
                "ticker": {"type": "string"},
                "period": {"type": "string", "enum": ["3mo", "6mo", "1y", "2y"]}
            },
            "required": ["ticker"]
        }
    }
}

ALL_TOOLS = [
    WEB_SEARCH, 
    GET_CURRENT_TIME, 
    GET_STOCK_PRICE, 
    FETCH_URL, 
    GET_MARKET_MOVERS,
    MOVERS_WITH_CONTEXT,
    GET_MOMENTUM]
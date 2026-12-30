# test_tools.py — in your Home_ai root
import asyncio
from tools.tool_wrappers import web_search, fetch_url, get_stock_price, get_current_time

async def main():
    print("=== TIME ===")
    print(await get_current_time())

    print("\n=== SEARCH ===")
    print(await web_search("best espresso machine 2026"))

    print("\n=== STOCK ===")
    print(await get_stock_price("AAPL"))

    print("\n=== FETCH ===")
    print(await fetch_url("https://en.wikipedia.org/wiki/Espresso_machine"))

asyncio.run(main())
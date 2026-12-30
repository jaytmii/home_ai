"""
Shopping Agent
Helps search for deals for you
"""
from configs.models import Intent, INTENT_TO_MODEL
from configs.formatting import format_history
from .base_agent import BaseAgent
from tools.tool_schemas import WEB_SEARCH, GET_CURRENT_TIME, FETCH_URL


class ShoppingAgent(BaseAgent):
    """"""

    TOOLS = [WEB_SEARCH, GET_CURRENT_TIME, FETCH_URL]

    def __init__(self):
        super().__init__(INTENT_TO_MODEL[Intent.SHOPPING])

    async def process(self, message, goal=None, history=None) -> str:
        prompt = f"""Conversation so far: {format_history(history)}
        What the user wants: {goal}
        Latest message: "{message}"

        Search for current pricing and reviews before answering. Your training data is out of
        date — never state a price from memory.

        Find the best price:
        - Search across multiple retailers, not just one
        - Give the current price at each place you found it
        - Note any sale, discount, or coupon and when it ends if stated
        - Flag if the price looks unusually high or low against the others

        Summarize the reviews:
        - What owners consistently praise
        - What owners consistently complain about
        - Roughly how many reviews back this up, and from where
        - Note if reviews are thin, old, or only from the seller's own site

        Suggest alternatives at other price points:
        - A cheaper option that covers most of the same need, and what it gives up
        - A more expensive option, and whether the extra cost is worth it
        - Only suggest products you have verified exist and found a current price for

        Close with a plain verdict: is this a good time to buy at this price, or worth waiting?

        Do not invent prices, retailers, discount codes, or review quotes."""

        return await self.generate_with_tools(
            prompt,
            tools=self.TOOLS,
            system="You are an expert shopper and deal hunter. You find real prices from real retailers and report what actual reviewers say.",
            max_tokens=1800,
            max_iterations=8
        )
"""
News Agent
Summarizes current events using web search
"""
from configs.models import Intent, INTENT_TO_MODEL
from configs.formatting import format_history
from .base_agent import BaseAgent
from tools.tool_schemas import WEB_SEARCH, GET_CURRENT_TIME, FETCH_URL


class NewsAgent(BaseAgent):
    """
    Agent for news and current events.

    Handles requests like:
    - "What's happening with the Fed?"
    - "Summarize this week's AI news"
    - "Any updates on the port strike?"
    """

    TOOLS = [WEB_SEARCH, GET_CURRENT_TIME, FETCH_URL]

    def __init__(self):
        super().__init__(INTENT_TO_MODEL[Intent.NEWS])

    async def process(self, message, goal=None, history=None) -> str:
        prompt = f"""Conversation so far: {format_history(history)}
        What the user wants: {goal}
        Latest message: "{message}"

        Search for current information before answering. Your training data is out of date,
        so do not rely on what you remember about recent events.

        Then summarize what you found:
        - Lead with what actually happened
        - Keep it to the key points, not a list of every article
        - Note the date of what you found, and say so if the most recent coverage is old
        - If sources disagree, say that rather than picking one
        - Cite sources by name

        Do not speculate beyond what the sources say."""

        return await self.generate_with_tools(
            prompt,
            tools=self.TOOLS,
            system="You are a news summarizer. You report what sources say. You do not editorialize or predict.",
            max_tokens=1200
        )
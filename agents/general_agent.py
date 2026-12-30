"""
General Agent
Handles generalized requests
"""
from configs.ollama_client import OllamaClient 
from tools.tool_schemas import WEB_SEARCH, GET_CURRENT_TIME, FETCH_URL
from configs.models import Intent, INTENT_TO_MODEL
from .base_agent import BaseAgent
from configs.formatting import format_history

class GeneralAgent(BaseAgent):
    def __init__(self):
        super().__init__(INTENT_TO_MODEL[Intent.GENERAL])

    TOOLS = [WEB_SEARCH, GET_CURRENT_TIME, FETCH_URL]

    async def process(self, message, goal=None, history=None) -> str:
        history = format_history(history)
        print(f"GENERAL history_len={len(history) if history else 0}")
        prompt = f"""Conversation so far: {history}
        What the user wants: {goal}
        Latest message: "{message}"

        Answer clearly and directly. Search the web if you need current information."""

        return await self.generate_with_tools(
            prompt,
            tools=self.TOOLS,
            system="You are a helpful assistant running on a local home server.",
            max_tokens=1500
        )
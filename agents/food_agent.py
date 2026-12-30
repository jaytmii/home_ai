"""
Food Agent
Handles restaurant recommendations based on cuisine, budget, location, and preferences
"""
from configs.ollama_client import OllamaClient 
from configs.models import Intent, INTENT_TO_MODEL
from .base_agent import BaseAgent
from configs.formatting import format_history
from tools.tool_schemas import WEB_SEARCH, FETCH_URL

class FoodAgent(BaseAgent):
    """
    Agent for restaurant recommendations.
    
    Handles requests like:
    - "Recommend a romantic restaurant in San Francisco"
    - "Best Italian food near me, budget $50 per person"
    - "Family-friendly Mexican restaurant with outdoor seating"
    
    Uses gemma2:9b for contextual recommendations.
    """
    TOOLS = [WEB_SEARCH, FETCH_URL]

    def __init__(self):
        """Initialize food agent with its model"""
        model = INTENT_TO_MODEL[Intent.FOOD]
        super().__init__(model)

    async def process(self, message, goal=None, history=None):
        """
        Process a restaurant recommendation request.

        Steps:
        1. Extract preferences from the message
        2. Generate personalized recommendations
        3. Format the response

        Args:
            message: Users restaurant request

        Returns:
            Formatted recommendation

        Example:
            >>> agent = FoodAgent()
            >>> response = await agent.process("Best Indian Food in San Jose, CA")
            >>> print(response)
        """

        preferences = await self.extract_preferences(message, goal, history)
        recommendation = await self.generate_recommendations(preferences, history)
        return self.format_response(recommendation)
    
    async def extract_preferences(self, message, goal=None, history=None):
        """
        Extract restaurant preferences from natural language.
        
        Args:
            message: User's request
            
        Returns:
            Dictionary with extracted preferences
            
        Example:
            Input: "Romantic Italian restaurant in SF, budget $100 per person"
            Output: {
                "cuisine": "Italian",
                "location": "San Francisco",
                "atmosphere": "Romantic",
                "budget_per_person": "$100",
                "occasion": "date night"
            }
        """
        history = format_history(history)
        prompt = f"""Analyze this restaurant request and extract preferences.

        Conversation so far: {history}
        What the user wants: {goal}
        Latest message: "{message}"

        Extract the following information (if mentioned):
        - Cuisine type (Italian, Mexican, Asian, etc.)
        - Location/area
        - Budget per person
        - Atmosphere (romantic, casual, upscale, family-friendly, etc.)
        - Special requirements (outdoor seating, vegetarian options, etc.)
        - Occasion (date night, business dinner, family meal, etc.)

        Return as a brief summary of preferences in 2-3 sentences. DO NOT RETURN IN ANYTHING BUT TEXT.
        Focus on the key requirements for finding the right restaurant.
        """

        response = await self.generate(prompt)

        return {
            "raw_preferences": response.strip(),
            "original_query": message,
            "goal": goal
        }
    
    async def generate_recommendations(self, preferences, history=None):
        """
        Generate restaurant recommendations based on preferences.
        
        Args:
            preferences: Extracted user preferences
            
        Returns:
            Raw recommendation text from LLM
        """
        
        user_query = preferences.get("original_query", "")
        extracted_prefs = preferences.get("raw_preferences", "")
        
        prompt = f"""You are a knowledgeable restaurant critic and local expert.

        Conversation so far: {format_history(history)}
        User request: "{user_query}"
        Based on these preferences: {extracted_prefs}

        Search for restaurants that currently exist in the requested area before recommending
        anything. Do not invent restaurant names, addresses, hours, or prices — if you are not
        confident a place is real and still open, search rather than guess.

        Only fetch a restaurant's page when the user asks about specifics — menu items, hours,
        reservations — that a search result doesn't cover.

        Recommend 3 restaurants that match the criteria. For each restaurant, provide:
        1. **Restaurant Name** - Cuisine Type
        2. Brief address or neighborhood
        3. Price range ($ to $$$$)
        4. Why it's a good match (1-2 sentences focusing on atmosphere, specialties, or unique features)

        Format each recommendation clearly with the name in bold.
        Be specific and helpful. Focus on what makes each place special for this particular request.

        Recommendations:"""

        return await self.generate_with_tools(prompt, tools=self.TOOLS, max_tokens=1200)
    
    def format_response(self, recommendations: str) -> str:
        """
        Format the recommendations nicely with emojis and structure.
        
        Args:
            recommendations: Raw text from LLM
            
        Returns:
            Formatted, user-friendly response
        """
        
        # Clean up the response
        recommendations = recommendations.strip()
        
        # Add header with emoji
        formatted = "🍽️ **Restaurant Recommendations:**\n\n"
        formatted += recommendations
        
        # Add helpful footer
        formatted += "\n\n💡 **Tip:** Call ahead for reservations, especially on weekends!"
        
        return formatted
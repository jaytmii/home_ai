"""
home_ai scheduler agent
"""
import json
import re
from datetime import datetime, timedelta
from configs.ollama_client import OllamaClient 
from configs.models import Intent, INTENT_TO_MODEL
from .base_agent import BaseAgent
from configs.formatting import format_history

class SchedulerAgent(BaseAgent):
    def __init__(self):
        model = INTENT_TO_MODEL[Intent.SCHEDULE]
        super().__init__(model)

    async def process(self, message, goal=None, history=None):
        """Process a scheduling request
        
        Steps:
            1. Extract the task, data, and time from the message using the LLM
            2. Validate the extracted information
            3. Format and return confirmation

            Args:
                message: User's scheduling request
        Returns:
            Confirmation message with scheduled details
            
        Example:
            >>> agent = SchedulerAgent()
            >>> response = await agent.process("Remind me to pay bills on Friday at 3 PM")
            >>> print(response)
            "Reminder set: Pay bills on Friday, Feb 21, 2026 at 3:00 PM"
                
        """
        ## Extract data from the message to json
        extracted_json = await self.extract_data_from_request_to_json(message, goal, history)

        ## Validate it
        if type(extracted_json) != dict or "error" in extracted_json:
            return "Sorry, I couldn't understand that reminder. Please try again."
        
        ## Parse the data into separate variables
        task =  extracted_json.get("task", "Reminder")
        date = extracted_json.get("date")
        time = extracted_json.get("time")

        ## Convert it to datetime
        try:
            reminder = self.parse_datetime(date, time)
        except Exception as e:
            return f"Error parsing the date or time: {str(e)}"
        
        ## Here would be passing it to the database for recording

        ## Format the response for export
        formatted_date = reminder.strftime("%A, %B %d, %Y")
        formatted_time = reminder.strftime("%I:%M %p")

        return f"Reminder set: {task} on {formatted_date} at {formatted_time}"

    async def extract_data_from_request_to_json(self, message, goal=None, history=None):
        history = format_history(history)
        today = datetime.now().strftime("%Y-%m-%d")
        prompt = f"""Today is {today}. Extract the reminder from this message: {message}

        What the user wants: {goal}
        Conversation so far: {history}

        Return ONLY valid JSON with no extra text or markdown: {{"task": "description of what to do",
        "date": "YYYY-MM-DD",
        "time": "HH:MM"}}

        RULES:
        - Use a 24 hour time format ("15:00" for 3 PM)
        - If no time is specified your fall back is "09:00"
        - If "tomorrow", use the next day from today
        - If a day name like, "Friday", find the next occurrence of it
        - If relative, calculate from today
        - The requested time and output should be in PST/PDT
        JSON only, no explanation:"""
    
        ## Call the model now
        response = await self.generate(prompt, max_tokens = 150)
        print(response)
        ## Attempt to parse the JSON
        try:
            cleaned = response.strip()
            if cleaned.startswith("```"):
                # Remove code block markers
                cleaned = re.sub(r'^```json?\s*', '', cleaned)
                cleaned = re.sub(r'\s*```$', '', cleaned)
            
            # Parse JSON
            data = json.loads(cleaned)
            return data
            
        except json.JSONDecodeError:
            # If JSON parsing fails, return error
            return {"error": "Could not parse reminder data"}

    def parse_datetime(self, date:str, time:str) -> datetime:
        """Conversion function for date and time strings to datetime object
        Args:
            date: Date is in YYYY-MM-DD format
            time: Time in HH:MM format
        Returns:
            formatted datetime object
        Example:
            >>> dt = self.parse_datetime("2026-02-22", "13:00")
            >>> print(dt)
            2026-02-22 13:00:00
        """

        ## Combine the date and time
        datetime_obj = f"{date} {time}"
        ## Parse it to a datetime
        reminder = datetime.strptime(datetime_obj, "%Y-%m-%d %H:%M")

        return reminder

    def save_to_database(self):
        """PLACEHOLDER TO FEED TO DATABASE"""

    def format_relative_time_reques(self, reminder:datetime) -> str:
        """
        Convert datetime to human-friendly relative time.
        
        Args:
            reminder_datetime: The scheduled datetime
            
        Returns:
            Human-friendly string like "in 2 hours" or "tomorrow at 3 PM"
            
        Example:
            >>> dt = datetime.now() + timedelta(hours=2)
            >>> print(self._format_relative_time(dt))
            "in 2 hours"
        """
        now = datetime.now()
        diff = reminder - now

        if diff.days == 0:
            hours = diff.seconds // 3600
            if hours == 0:
                minutes = diff.seconds // 60
                return f"in {minutes} minutes"
            else:
                return f"in {hours} hours"
        elif diff.days == 1:
            time = reminder.strftime("%I:%M %p")
            return f"tomorrow at {time}"
        else:
            return f"in {diff.days} days"

    def print_model(self):
        """bug testing and troubleshooting function"""
        print(self.model)


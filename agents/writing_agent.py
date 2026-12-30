"""
home_ai writer agent
"""
import json
import re
from datetime import datetime, timedelta
from configs.ollama_client import OllamaClient 
from configs.models import Intent, INTENT_TO_MODEL
from .base_agent import BaseAgent
from .writing import writing_prompts as wp
from configs.formatting import format_history

class WritingAgent(BaseAgent):
    def __init__(self):
        model = INTENT_TO_MODEL[Intent.WRITING]
        super().__init__(model)

    async def process(self, message, goal=None, history=None, tone="neutral"):
        """Process a writing request
        
        Steps:
            1. Determine the requested content (generate content, edit content, critique content, brainstorming)
            2. Request clarification if needed
            3. Extract the requested content
            4. Route to the proper prompt template
            5. If follow on questions are needed, ask them
            6. Return requested content

        Args:
            message: user requested content or assistance

        Returns:
            Requested content based off what was requested

        Example:
            >>> agent = WritingAgent()
            >>> response = agent.process("Help me brainstorm about a new book concept for cats in space?")
            >>> "Please enter the topic you would like to brainstorm about." - Cats in space
            >>> "Please enter the instructions on what you want out of the brainstorming?" - I need to bounce ideas around, question and answer.
            >>> print(response)
            "Brainstorming session initiated! Cats in space, are these cats intelligent like humans?"
        """

        content_type = await self.content_determination(message, goal, history)
        params = await self.extract_writing_params(message, goal, history, content_type)

        if not isinstance(params, dict) or "error" in params:
            params = {}

        task = params.get("task") or goal or message
        topic = params.get("topic") or goal or message
        text = params.get("text", "")
        instructions = params.get("instructions") or "Use your judgment."
        print(f"WRITING history_len={len(history) if history else 0}")

        print(f"WRITING content_type={content_type!r} params={params!r} task={task!r}")
        if content_type == "generate":
            prompt = self.generate_content(task, topic, instructions, tone)
        elif content_type == "edit":
            if not text.strip():
                return "I don't see any text to edit. Paste what you'd like me to look at."
            prompt = self.edit_content(text, instructions)
        elif content_type == "brainstorm":
            prompt = self.brainstorm_content(task, topic, instructions, tone)
        elif content_type == "critique":
            if not text.strip():
                return "I don't see any text to critique. Paste what you'd like me to look at."
            prompt = self.critique_content(text, instructions)
        else:
            return "I couldn't determine what kind of writing help you need. Could you specify whether you want something written, edited, critiqued, or brainstormed?"

        if content_type == "critique":
            return self.validate_critique(self.clean_json(await self.generate(prompt, max_tokens=2000)))
        return self.validate_text(self.clean_text(await self.generate(prompt, max_tokens=2000)))

    async def extract_writing_params(self, message, goal, history, content_type):
        history = format_history(history)
        schema = {
            "type": "object",
            "properties": {
                "task": {"type": "string"},
                "topic": {"type": "string"},
                "text": {"type": "string"},
                "instructions": {"type": "string"}
            },
            "required": ["task", "topic", "text", "instructions"]
        }
        prompt = f"""Extract the parameters for a {content_type} writing request.

        Conversation so far: {history}
        What the user wants: {goal}
        Latest message: "{message}"

        - task: what to write (for generate requests)
        - topic: subject to explore (for brainstorm requests)
        - text: the user's own text to edit or critique; empty string if none provided
        - instructions: how the user wants it done

        Use empty strings for fields that don't apply."""

        raw = await self.generate(prompt, max_tokens=1000, format=schema)
        return self.clean_json(raw)

    async def content_determination(self, message, goal=None, history=None):
        history = format_history(history)
        schema = {
            "type": "object",
            "properties": {
                "category": {
                    "type": "string",
                    "enum": ["generate", "edit", "critique", "brainstorm", "undetermined"]
                }
            },
            "required": ["category"]
        }
        prompt = wp.INTENT_CLASSIFIER_PROMPT.format(
            message=message, goal=goal, history=history
        )
        raw = await self.generate(prompt, max_tokens=50, format=schema)
        result = self.clean_json(raw)
        return result.get("category", "undetermined")
    
    def generate_content(self, task, topic="", instructions="", tone="neutral"):
        prompt = wp.GENERATION_PROMPT.format(
            task=task, 
            topic=topic, 
            instructions=instructions, 
            tone=tone
        )
        return prompt
    
    def edit_content(self, text, instructions):
        prompt = wp.EDIT_PROMPT.format(
            text=text,
            instructions=instructions
        )
        return prompt
            
    def brainstorm_content(self, task, topic="", instructions="", tone="neutral"):
        prompt = wp.BRAINSTORM_PROMPT.format(
            task=task, 
            topic=topic, 
            instructions=instructions, 
            tone=tone
        )
        return prompt
    
    def critique_content(self, text, instructions):
        prompt = wp.CRITIQUE_PROMPT.format(
            text=text,
            instructions=instructions
        )
        return prompt

    def clean_text(self, response):
        response = response.strip()
        response = re.sub(r"```.*?\n", "", response)
        response = response.replace("```", "")

        ## Remove wrapping quotes
        if (response.startswith('"') and response.endswith('"')) or \
        (response.startswith("'") and response.endswith("'")):
            response = response[1:-1]

        ## Remove common meta prefixes
        prefixes = [
            "Here is",
            "Here’s",
            "Here are",
            "Revised text:",
            "Response:"
        ]

        for prefix in prefixes:
            if response.lower().startswith(prefix.lower()):
                response = response[len(prefix):].strip(": \n")

        return response.strip()
    
    def clean_json(self, response):
        response = response.strip()

        # Remove markdown fences
        response = response.replace("```json", "").replace("```", "").strip()

        # Extract first JSON object
        match = re.search(r"\{.*\}", response, re.DOTALL)
        if match:
            response = match.group()

        try:
            return json.loads(response)
        except json.JSONDecodeError:
            return {
                "error": "Invalid JSON returned",
                "raw_response": response
            }

    def validate_text(self, response):
        if not isinstance(response, str):
            return {"error": "invalid data type"}
        else:
            return response

    def validate_critique(self, response):
        required_keys = {"strengths", "weaknesses", "suggestions"}

        if not isinstance(response, dict):
            return {"error": "Invalid format returned."}

        if not required_keys.issubset(response.keys()):
            return {"error": "Missing required keys."}

        return response
    
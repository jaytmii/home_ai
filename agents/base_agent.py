"""
Creating the BaseAgent class to set as an abstract method and 
require other agents use certain methods
"""
from abc import ABC, abstractmethod
from configs import OllamaClient
import requests

class BaseAgent(ABC):
    """
    Agents must have a process and generate method
    """
    def __init__(self, model: str):
        """Initiaalize the agent with the specific model it should use based off the config and category"""
        self.model = model
        self.client = OllamaClient()
    
    @abstractmethod
    async def process(self, message: str, goal: str = None, history: list = None) -> str:
        """
        Process a user message and return the response

        This method MUST be implemented by all child agents (Scheduler, Finance, etc.)
        Args:
            message: user's input
        Returns:
            The agent's response string
        Example:
        >>> agent = SchedulerAgent()
        >>> response = await agent.process("Remind me to pay X Bill")
        >>> print(response)
        "Reminder set for Friday, Feb 21, 2038. Steve."
        """
        pass

    async def generate(self, prompt: str, max_tokens: int = 8000, format=None) -> str:
        """
        Generates a response using the inputted model
        This is a helper method for all the follow on agents to use

        Args:
            prompt: prompt to the model from the user
            max_tokens: max tokens to generate

        Returns:
            The model's response

        Example:
        >>> response = await self.generate("Extract date from: Pay bills Friday")
        >>> print(response)
        "2026-02-21"
        """
        url = self.client.generate_endpoint()
        payload = {
        "model": self.model,
        "prompt": prompt,
        "stream": False,        
        "options": {
            "num_predict": max_tokens,
            "num_ctx": 8192
        }} ## want to get full responses
        if format:
            payload["format"] = format
        response = requests.post(url, json=payload, timeout=180)
        if response.status_code == 200:
            return response.json()["response"]
        else:
            raise Exception(f"Ollama error: {response.status_code} - {response.text}")

    async def generate_with_tools(
        self,
        prompt: str,
        tools: list,
        system: str = None,
        max_tokens: int = 1500,
        max_iterations: int = 4
    ) -> str:
        """
        Generate a response, letting the model call tools as it needs them.

        Unlike generate(), this uses /api/chat because /api/generate has no
        concept of tools or of a running conversation.

        Args:
            prompt: the user's message
            tools: list of tool schemas from tool_schemas.py
            system: optional system prompt
            max_tokens: cap on each generation
            max_iterations: how many tool rounds before giving up

        Returns:
            The model's final text answer.
        """
        from tools.tool_wrappers import TOOL_REGISTRY

        url = self.client.chat_endpoint()

        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})

        for iteration in range(max_iterations):
            payload = {
                "model": self.model,
                "messages": messages,
                "tools": tools,
                "stream": False,
                "options": {"num_predict": max_tokens, "num_ctx": 8192}
            }

            response = requests.post(url, json=payload, timeout=180)
            if response.status_code != 200:
                raise Exception(f"Ollama error: {response.status_code} - {response.text}")

            message = response.json()["message"]
            print(f"TOOLS SENT: {[t['function']['name'] for t in tools]}")
            print(f"RAW MESSAGE: {message}")
            messages.append(message)          # keep the assistant turn in the thread

            tool_calls = message.get("tool_calls")
            if not tool_calls:
                # No tools requested — this is the final answer
                return message.get("content", "")

            # Run each requested tool and feed the results back
            for call in tool_calls:
                fn = call["function"]
                name = fn["name"]
                args = fn.get("arguments", {})

                print(f"TOOL CALL: {name}({args})")

                tool = TOOL_REGISTRY.get(name)
                if tool is None:
                    result = f"Error: no tool named '{name}' exists."
                else:
                    try:
                        result = await tool(**args)
                    except Exception as e:
                        result = f"Error running {name}: {e}"

                messages.append({
                    "role": "tool",
                    "content": str(result)
                })

        # Ran out of iterations — ask for a final answer with no tools available
        payload = {
            "model": self.model,
            "messages": messages + [{
                "role": "user",
                "content": "Answer now using what you have. Do not call any more tools."
            }],
            "stream": False,
            "options": {"num_predict": max_tokens, "num_ctx": 8192}
        }
        response = requests.post(url, json=payload, timeout=180)
        return response.json()["message"]["content"]

    async def generate_with_image(
        self, 
        prompt: str, 
        image_base64: str,
        max_tokens: int = 500
    ) -> str:
        """
        Generate a response with an image (specific to image generating models)

        Args:
            prompt: The prompt/description/question about the image
            image_base64: Base64-encoded image data
            max_tokens: Maximum tokens to generate

        Returns:
            The models response describing/analyzing the image

        Example:
            >>> with open("doorbell.jpg", "rb") as f:
            >>>     img_data = base64.b64encode(f.read()).decode('utf-8')
            >>> response = await self.generate_with_image(
            ...     "Who is at the door?",
            ...     img_data
            ... )
            >>> print(response)
            "A person wearing a blue uniform, possibly a delivery driver"
        """
        return await self.client.generate_with_image(
            model=self.model,
            prompt=prompt,
            image_base64=image_base64,
            max_tokens=max_tokens
        )
    
    def get_info(self) -> dict:
        """
        Get information about this agent for debugging.
        
        Returns:
            Dictionary with agent info
        """
        return {
            "agent_type": self.__class__.__name__,
            "model": self.model,
        }
    
    def __repr__(self) -> str:
        """String representation of the agent"""
        return f"{self.__class__.__name__}(model={self.model})"
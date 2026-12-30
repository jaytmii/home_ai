from dotenv import load_dotenv
import os
load_dotenv()


class OllamaClient():
    """Client for all Ollama endpoints"""
    def __init__(self):
        self.ollama_url = os.getenv("OLLAMA_URL")

    def generate_endpoint(self):
        return f"{self.ollama_url}/api/generate"
    
    def tags_endpoint(self):
        return  f"{self.ollama_url}/api/tags"

    def unload_endpoint(self):
        return  f"{self.ollama_url}/api/unload"

    def chat_endpoint(self):
        return f"{self.ollama_url}/api/chat"
    
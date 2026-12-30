"""Testing routing system for agentic development"""
import requests
import os
from dotenv import load_dotenv
load_dotenv()

ollama_url = f"{os.getenv("OLLAMA_URL")}/api/generate"

def intent_classifier(user_prompt):
    """Use AI to figure out what a 
    user wants and then route to a specialist AI"""

    prompt = f"""Classify the user request into ONE of the following categories
    
    Categories:
    - schedule: Reminders, calendar, appointments, bills
    - finance: Stocks, investing, money, portfolio
    - news: Current events, articles, headlines
    - shopping: Deals, prices, products to buy
    - home: Smart devices, lights, camera, automation
    - food: Restaurant recommendations, recipes
    - writing: Creative writing, editing, brainstorming
    - image: Picture analysis, photo questions
    - general: Anything else

    User request: "{user_prompt}"

    Respond ONLY with the category name, nothing else."""

    payload = {
        "model": "mistral:7b-instruct-q4_K_M",
        "prompt": prompt,
        "stream": False
    }

    res = requests.post(ollama_url, json=payload)

    if res.status_code == 200:
        category =  res.json()
        return category["response"].strip().lower()
    else:
        return "general"
    
test_messages = [
    "Remind me to pay rent on the 1st",
    "What are tech stocks doing today?",
    "Turn off the living room lights",
    "Find me Italian restaurants nearby",
    "Help me edit this paragraph for grammar",
    "What's in this image?",
    "What's the weather like?",
    "When does my mothers flight get in?"
]

print("Testing Intent Classification\n")
print("=" * 60)

for message in test_messages:
    intent = intent_classifier(message)
    print(f"Message: {message}")
    print(f"Intent:  {intent}\n")
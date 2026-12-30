"""Testing for Ollama implementation of a local network agent"""
import requests
import os
from dotenv import load_dotenv
load_dotenv()

ollama_url = f"{os.getenv("OLLAMA_URL")}/api/generate"

def prompt_llama(prompt, model="llama3.1:8b"):
    """For prompting to Ollama
    
    Args:
        prompt: your questions or instructions
        model: which local model to use

    Returns:
        Model's response
    """

    payload = {
        "model": model,
        "prompt": prompt,
        "stream": False ## want to get full responses
    }

    res = requests.post(ollama_url, json = payload)

    ## Parsing
    if res.status_code == 200:
        response = res.json()
        print(response)
        return response["response"]
    else:
        return f"Error: {res.status_code}"
    
    # Test it!
if __name__ == "__main__":
    print("Testing Ollama API...\n")
    
    # Test 1: Simple math
    print("Q: What is 8 * 7?")
    answer = prompt_llama("Return ONLY the value in your answer: What is 8 * 7?")
    if answer == "56":
        print("PASSED TEST")
    else:
        print("FAILED TEST")
    print(f"A: {answer}\n")
    
    # Test 2: Instruction following
    print("Q: Extract email from: 'Contact me at john@example.com")
    answer = prompt_llama("Extract ONLY the email address from: 'Contact me at john@example.com")
    if answer == "john@example.com":
        print("PASSED TEST")
    else:
        print("FAILED TEST")
    print(f"A: {answer}\n")
    
    # Test 3: Creative task
    prompt = "Return your best dad joke"
    print("Q: " + prompt)
    answer = prompt_llama(prompt)
    print(f"A: {answer}\n")
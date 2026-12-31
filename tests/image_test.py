import base64
import requests
from dotenv import load_dotenv
import os
load_dotenv()

def test_vision(image_path, model="gemma3:12b"):
    """Test vision model with proper encoding"""
    
    print(f"Testing {model} with {image_path}...")
    
    # Read and encode image
    try:
        with open(image_path, "rb") as f:
            image_data = base64.b64encode(f.read()).decode('utf-8')
    except FileNotFoundError:
        print(f"Error: File not found: {image_path}")
        return
    
    # Call Ollama
    try:
        response = requests.post(f"{os.getenv("OLLAMA_URL")}/api/generate", json={
            "model": model,
            "prompt": "Describe this image in detail. What do you see?",
            "images": [image_data],
            "stream": False
        }, timeout=120)
        
        if response.status_code == 200:
            result = response.json()["response"]
            print("\n" + "="*60)
            print("RESPONSE:")
            print("="*60)
            print(result)
            print("="*60)
        else:
            print(f"Error: {response.status_code}")
            print(response.text)
            
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    # Test with your image
    test_vision(os.getenv("TEST_IMAGE_PATH", "sample.png"))
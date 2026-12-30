import requests
import time
import pandas as pd
import os
from dotenv import load_dotenv
load_dotenv()


def model_call(model:str, prompt:str, max_tokens=180):
    """
    Docstring for multiple_model_calls
    
    :param models_to_test: Description
    :param max_tokens: Description
    :param prompt: Description
    """
    ollama_url = f"{os.getenv("OLLAMA_URL")}/api/generate"
    print(f"\n{'='*60}")
    print(f"Testing model {model}")
    print(f"\n{'='*60}")
    time.sleep(1)
    payload = {
        "model":model,
        "keep_alive":"0",
        "prompt":prompt,
        "stream":False,
        "options":{
            "temperature":0.7,
            "num_predict":max_tokens
        }
    }
    try:
        start = time.time()
        request = requests.post(
            ollama_url,
            json = payload,
            timeout=180
        )
        call_time = time.time() - start

        if request.status_code == 200:
            res = request.json()
            return res["response"], call_time, {
                "model":model,
                "eval_count":res.get("eval_count", 0),
                "total_duration": res.get("total_duration", 0)
            }
        else:
            return f"ERROR: {request.status_code}", call_time, {"model":model}
        
    except requests.Timeout:
        call_time = time.time() - start
        return f"ERROR: Timeout after {call_time:.1f}s", call_time, {"model":model}
    except Exception as e:
        call_time = time.time() - start
        return f"ERROR: {str(e)}", call_time, {"model":model}

def unload_model(model_name):
    """Unload a model to free memory"""
    try:
        requests.post(f"{os.getenv("OLLAMA_URL")}/api/unload", json={
            "model": model_name
        }, timeout=300)
        time.sleep(60)  # Give it time to unload
    except:
        pass  # Ignore errors

def test_specific_task(task_category, specific_prompt, list_of_models, max_tokens=180):
    """To run the loop for the set of models for the specific prompt and prompt category"""
    print(f"\n{'='*60}")
    print(f"TASK: {task_category}")
    print(f"\n{'='*60}")
    print(f"Prompt: {specific_prompt}")
    test_result = []
    for model in list_of_models:
        print(f"\n{'='*60}")
        print(f"Loading model: {model}")
        print("Testing....")
        response, call_time, metadata = model_call(model, specific_prompt, max_tokens=180)
        tokens_per_second = 0 
        if response.startswith("ERROR"):
            print(f"Failure: {response}")
        else:
            tokens_per_second = 0
            if metadata.get("eval_count") and call_time >0:
                ## Calculate tokens per second
                tokens_per_second = metadata["eval_count"] / call_time
            print(f"Success: {call_time:.2f}s, {tokens_per_second:.1f} tok/s")

        test_result.append({
            "task_category":task_category,
            "model":metadata["model"],
            "response":response,
            "time":call_time,
            "tokens_per_second":tokens_per_second
        })
        print(f"Unloading model: {model}")
        print(f"\n{'='*60}")
        unload_model(model)
    # log results
    print(f"\n{'-'*60}")
    print("RESULTS:")
    print(f"{'-'*60}\n")

    for result in test_result:
        print(f"Model: {result['model']}")
        print(f"Speed: {result['time']:.2f}s ({result['tokens_per_second']:.1f} tokens/sec)")
        print(f"Response:\n{result['response'][:400]}...")
        print(f"\n{'~'*60}\n")
    valid_test_results = [r for r in test_result if not r["response"].startswith("ERROR")]
    fastest = min(valid_test_results, key=lambda x: x["time"])
    print(f"FASTEST MODEL: {fastest}")

    results_list_dict = {
        "task_category":task_category,
        "fastest_model": fastest["model"],
        "response":fastest["response"],
        "prompt":specific_prompt,
        "time":fastest["time"]
        }
    return valid_test_results, fastest, results_list_dict

def logging_results(results_list, valid_test_results):
    """Print summary of all test results"""
    print(f"\n\n{'='*60}")
    print("SUMMARY: Best Model for Each Task by time")
    print(f"{'='*60}\n")

    for result in results_list:
        print(result["task_category"])
        print(f"  Fastest: {result["fastest_model"]} ({result['time']:.2f}s)")
        print(f"  Models tested: {len(results_list)}")
        print(f"  Successful: {len(valid_test_results)}")
        print()

def main():
    """Run all tests"""
    print("="*60)
    print("Model Comparison Test - 9 Tasks")
    print("="*60)
    print("\nThis will test models on:")
    print("  1. Scheduling")
    print("  2. Finance Analysis")
    print("  3. News Summarization")
    print("  4. Shopping Analysis")
    print("  5. Code Generation (Home Automation)")
    print("  6. Restaurant Recommendations")
    print("  7. Creative Writing")
    print("  8. Cybersecurity Analysis")
    print("  9. General Reasoning")
    print("\nEstimated time: 15-25 minutes")
    print("="*60)
    results_list = []
    valid_test_results_list = []
    task_category_list = [
        "1. Scheduling",
        "2. Finance Analysis",
        "3. News Summarization",
        "4. Shopping Analysis",
        "5. Code Generation (Home Automation)",
        "6. Restaurant Recommendations",
        "7. Creative Writing",
        "8. Cybersecurity Analysis",
        "9. General Reasoning"
    ]
## 1. Run calls for each model in a specific task category - returns test_results
## 2. Append that to an overall results list
## 3. Run through each list by category to provide what the winner is

   # ========================================
    # TEST 1: SCHEDULING / STRUCTURED EXTRACTION
    # ========================================
    
    scheduling_prompt = """Extract the reminder details from this message:
"Remind me to pay the electric bill on March 15th at 9 AM"

Return ONLY valid JSON with no extra text:
{
    "task": "...",
    "date": "YYYY-MM-DD",
    "time": "HH:MM"
}"""
    
    scheduling_models = [
        "wizardlm2:7b-q4_K_M",
        "phi3:medium",                      # CORRECTED
        "gemma2:9b"
    ]
    
    # ========================================
    # TEST 2: FINANCE ANALYSIS
    # ========================================
    
    finance_prompt = """Analyze this investment scenario:
Portfolio: $100k
Current allocation: 70% stocks, 30% bonds
Market: Bull market, moderate volatility
Goal: Long-term growth (10+ years)
Risk tolerance: Moderate

Should I rebalance? Provide 3 bullet points with reasoning."""
    
    finance_models = [
        "qwen2.5:7b",                     # CORRECTED
        "wizardlm2:7b-q4_K_M",
        "llama3.1:8b"                     # CORRECTED
    ]
    
    
    # ========================================
    # TEST 3: NEWS SUMMARIZATION
    # ========================================
    
    news_prompt = """Summarize this article in 2-3 sentences:

Title: "Major Tech Companies Announce AI Partnerships"

Content: Five leading technology companies announced collaborative partnerships
today focused on advancing artificial intelligence safety standards. The alliance
includes Google, Microsoft, Amazon, Meta, and Apple, who collectively committed
$500 million to research initiatives. The partnership aims to develop industry-wide
safety protocols and ethical guidelines for AI deployment. Critics argue this
consolidates too much power among major players, while supporters say it's necessary
for responsible AI development."""
    
    news_models = [
        "qwen2.5:7b",                      # CORRECTED
        "gemma2:9b",
        "phi3:medium"                       # CORRECTED
    ]
    
    # ========================================
    # TEST 4: SHOPPING ANALYSIS
    # ========================================
    
    shopping_prompt = """Compare these two laptops and recommend one:

Laptop A: $1200, i7-13700H, 16GB RAM, RTX 4060, 512GB SSD
Laptop B: $1400, i9-13900H, 32GB RAM, RTX 4050, 1TB SSD

Use case: Software development and occasional gaming.
Give recommendation with 2-3 reasons."""
    
    shopping_models = [
        "nous-hermes2:latest",              # CORRECTED
        "llama3.1:8b",                    # CORRECTED
        "phi3:medium"                       # CORRECTED
    ]

    
    # ========================================
    # TEST 5: CODE GENERATION (Home Automation)
    # ========================================
    
    code_prompt = """Write a Python function that:
1. Takes a list of device IDs
2. Turns off each device by calling turn_off(device_id)
3. Logs each action with timestamp
4. Returns a summary dict with success/failure counts

Keep it simple and clean. Include error handling."""
    
    code_models = [
        "codellama:13b",                    # CORRECTED
        "phi3:medium",                      # CORRECTED
        "wizardlm2:7b-q4_K_M"
    ]
    

    
    # ========================================
    # TEST 6: RESTAURANT RECOMMENDATIONS
    # ========================================
    
    restaurant_prompt = """Recommend 3 restaurants for a romantic dinner in San Francisco.
Budget: $100-150 per person
Cuisine: Open to suggestions
Atmosphere: Intimate, quiet

For each restaurant, provide: name, cuisine type, one sentence why it's romantic."""
    
    restaurant_models = [
        "llama3.1:8b",                    # CORRECTED
        "phi3:medium",                      # CORRECTED
        "gemma2:9b"
    ]
    

    
    # ========================================
    # TEST 7: CREATIVE WRITING
    # ========================================
    
    writing_prompt = """Write the opening paragraph of a mystery novel. 
Include: a detective, a rainy night, and an unexpected phone call.
Make it atmospheric and engaging. Aim for 4-5 sentences."""
    
    writing_models = [
        "gemma2:9b",
        "qwen2.5:7b",                      # CORRECTED
        "phi3:medium",
        "llama3.1:8b"                   # CORRECTED
    ]

    
    # ========================================
    # TEST 8: CYBERSECURITY ANALYSIS
    # ========================================
    
    security_prompt = """Analyze this firewall log entry and determine if it's suspicious:

Feb 14 03:42:15 server kernel: [UFW BLOCK] IN=eth0 OUT= 
SRC=185.220.101.45 DST=192.168.1.100 LEN=40 PROTO=TCP 
SPT=54321 DPT=22 WINDOW=1024 SYN

Additional context:
- This is the 15th attempt from this IP in 2 minutes
- Port 22 is SSH
- Your SSH uses key-based auth, passwords disabled
- This IP is from Russia (your location: USA)

Is this suspicious? Should you block this IP? Explain in 2-3 sentences."""
    
    security_models = [
        "wizardlm2:7b-q4_K_M",
        "qwen2.5:7b",                     # CORRECTED
        "codellama:13b"                     # CORRECTED
    ]
    
    # ========================================
    # TEST 9: GENERAL REASONING
    # ========================================
    
    reasoning_prompt = """You have 3 light switches in a room. Each controls one of 
3 light bulbs in another room. You can flip the switches however you want, but you 
can only enter the other room once. How do you figure out which switch controls which bulb?

Explain your solution step-by-step."""
    
    reasoning_models = [
        "phi3:medium",                      # CORRECTED
        "llama3.1:8b",                     # CORRECTED
        "gemma2:9b"
    ]
    
    
    models_list = [
        scheduling_models,
        finance_models,
        news_models,
        shopping_models,
        code_models,
        restaurant_models,
        writing_models,
        security_models,
        reasoning_models
    ]

    prompts_list = [
        scheduling_prompt,
        finance_prompt,
        news_prompt,
        shopping_prompt,
        code_prompt,
        restaurant_prompt,
        writing_prompt,
        security_prompt,
        reasoning_prompt
    ]


    for i, prompts in enumerate(prompts_list):
        valid_test_results, fastest, results_list_dict = test_specific_task(task_category_list[i], prompts, models_list[i], max_tokens=180)
        results_list.append(results_list_dict)
        valid_test_results_list.append(valid_test_results)

    ## Unpack into a dataframe
    df = pd.DataFrame({
        "task_category":[task["task_category"] for task in results_list],
        "fastest_model": [model["fastest_model"] for model in results_list],
        "response":[response["response"] for response in results_list],
        "prompt":[prompt["prompt"] for prompt in results_list],
        "time":[time_val["time"] for time_val in results_list]
        })

    df.to_csv("local_model_test_results.csv")
    # ========================================
    # PRINT SUMMARY
    # ========================================
    
    logging_results(results_list, valid_test_results_list)
    
    print("\n" + "="*60)
    print("Testing complete!")
    print("="*60)
    print("\nNext steps:")
    print("1. Review the responses above")
    print("2. Note which models gave the best quality answers")
    print("3. Consider speed vs. quality trade-offs")
    print("4. Update your router.py with the winning models")
    print("="*60)


if __name__ == "__main__":
    print("\n" + "="*60)
    print("Model Comparison Script")
    print("="*60)
    print("\nThis will test multiple models on 9 different tasks.")
    print("Each test measures both speed and response quality.")
    print("\nNote: Large models (70B) may take 15-30 seconds per response.")
    print("="*60 + "\n")
    
    input("Press Enter to start testing...")
    
    main()
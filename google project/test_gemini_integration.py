import os
import json
import sys
from google import genai
from google.genai import types
from dotenv import load_dotenv

def main():
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except AttributeError:
        pass
    load_dotenv()
    
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        print("⚠️ GEMINI_API_KEY not found in environment variables or .env file.")
        api_key = input("Please enter your Gemini API Key to run the integration test: ").strip()
        if not api_key:
            print("❌ Test aborted: No API Key provided.")
            return

    print("🚀 Initializing Gemini Client...")
    client = genai.Client(api_key=api_key)
    model_name = os.getenv("MODEL_NAME", "gemini-2.5-flash")
    print(f"📡 Testing model: {model_name}\n")

    # 1. Test Classifier
    print("--- Testing Classifier Agent ---")
    classifier_role = "Extract tasks from text. Return JSON: { 'tasks': [{'task': 'name', 'category': 'type'}] }"
    test_input = "I need to buy milk, write a report for work, and call my mom."
    print(f"Input: {test_input}")
    
    try:
        response = client.models.generate_content(
            model=model_name,
            contents=test_input,
            config=types.GenerateContentConfig(
                system_instruction=classifier_role,
                temperature=0.2,
                response_mime_type="application/json"
            )
        )
        print("✅ Classifier Response:")
        print(response.text)
        print()
    except Exception as e:
        print(f"❌ Classifier Test Failed: {e}\n")
        return

    # 2. Test Prioritizer
    print("--- Testing Prioritizer Agent ---")
    prioritizer_role = "Assign priority (High, Medium, Low). Return JSON: { 'tasks': [{'task': 'name', 'priority': 'High/Medium/Low'}] }"
    tasks_raw = json.loads(response.text)["tasks"]
    print(f"Input JSON: {json.dumps(tasks_raw)}")
    
    try:
        response_prio = client.models.generate_content(
            model=model_name,
            contents=json.dumps(tasks_raw),
            config=types.GenerateContentConfig(
                system_instruction=prioritizer_role,
                temperature=0.2,
                response_mime_type="application/json"
            )
        )
        print("✅ Prioritizer Response:")
        print(response_prio.text)
        print()
    except Exception as e:
        print(f"❌ Prioritizer Test Failed: {e}\n")
        return

    # 3. Test Python Scheduler Code Generator
    print("--- Testing Python Scheduling Tool ---")
    tasks_prio = json.loads(response_prio.text)["tasks"]
    prompt = f"""
    Write Python code that:
    1. Initializes schedule = {{'Morning': [], 'Afternoon': [], 'Evening': []}}
    2. Iterates through tasks.
    3. Appends tasks based on:
       High/Work -> Morning
       Medium/Chores -> Afternoon
       Low/Personal -> Evening
    4. Final variable MUST be named schedule.
    Return ONLY the raw python code. Do not include markdown code block formatting.
    """
    
    try:
        response_code = client.models.generate_content(
            model=model_name,
            contents=prompt
        )
        code_str = response_code.text.replace("```python", "").replace("```", "").strip()
        print("✅ Generated Python Code:")
        print(code_str)
        print("\n⚙️ Executing generated code...")
        local_scope = {"tasks": tasks_prio}
        exec(code_str, {}, local_scope)
        schedule = local_scope.get("schedule", {})
        print("✅ Resulting Schedule:")
        print(json.dumps(schedule, indent=2))
        print("\n🎉 All integration tests passed successfully!")
    except Exception as e:
        print(f"❌ Scheduling Tool Test Failed: {e}\n")

if __name__ == "__main__":
    main()

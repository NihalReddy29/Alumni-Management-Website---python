import os
import sys

# Force unbuffered output
sys.stdout.reconfigure(line_buffering=True)

print("--- DIAGNOSTICS START ---")

try:
    import google.generativeai as genai
    from dotenv import load_dotenv
    
    load_dotenv()
    key = os.getenv("GEMINI_API_KEY")
    
    if not key:
        print("ERROR: Key not found")
    else:
        print(f"MATCH: Key found: {key[:5]}...")
        genai.configure(api_key=key)
        model = genai.GenerativeModel("gemini-pro")
        response = model.generate_content("Hello")
        print("SUCCESS: API Connected!")
        print(response.text)

except Exception as e:
    print(f"ERROR: {e}")

print("--- DIAGNOSTICS END ---")

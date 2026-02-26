import os
import google.generativeai as genai
from dotenv import load_dotenv

print("--- START DEBUG ---")
try:
    load_dotenv()
    key = os.getenv("GEMINI_API_KEY")
    print(f"Key loaded: {key[:5]}..." if key else "Key NOT loaded")
    
    if not key:
        print("EXIT: No key")
        exit(1)

    print("Configuring API...")
    genai.configure(api_key=key)
    
    print("Creating model gemini-pro...")
    model = genai.GenerativeModel("gemini-pro")
    
    print("Generating content...")
    response = model.generate_content("Hello, this is a test.")
    print("SUCCESS!")
    print(response.text)

except Exception as e:
    print("\nXXX EXCEPTION CAUGHT XXX")
    print(e)
    import traceback
    traceback.print_exc()

print("--- END DEBUG ---")

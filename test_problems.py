import google.generativeai as genai
import os
from dotenv import load_dotenv
from services.drive_service import download_files_from_drive
import asyncio

load_dotenv()
genai.configure(api_key=os.getenv("GEMINI_API_KEY"))

output = []

output.append("--- Listing Gemini Models ---")
try:
    models = genai.list_models()
    for m in models:
        output.append(f"- {m.name} (Methods: {m.supported_generation_methods})")
except Exception as e:
    output.append(f"Error listing models: {e}")


output.append("\n--- Testing Inner Try/Except with Drive Error ---")
async def test():
    try:
        output.append("Running download_files_from_drive for failing ID...")
        drive_id = "1_Slj59XEZEvv5W-baxhYM5l3hsGLrNoZ" 
        downloaded = await asyncio.to_thread(download_files_from_drive, drive_id, "temp_downloads")
        output.append(f"Downloaded: {downloaded}")
    except Exception as e:
        output.append(f"✅ Inner Exception CAUGHT: {type(e)}")
        output.append(f"Message: {str(e)[:100]}")

asyncio.run(test())

# Save to file
with open("test_problems_out.txt", "w", encoding='utf-8') as f:
    f.write("\n".join(output))
print("Done saving output.")

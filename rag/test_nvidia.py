
import os
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

API_KEY = os.getenv("NVIDIA_API_KEY")

if not API_KEY:
    raise ValueError("NVIDIA_API_KEY not found in .env")

client = OpenAI(
    base_url="https://integrate.api.nvidia.com/v1",
    api_key=API_KEY
)

MODEL = "nvidia/nemotron-3.5-super-vl-120b-a12b"

try:
    response = client.chat.completions.create(
        model=MODEL,
        messages=[
            {
                "role": "user",
                "content": "Explain what a Nakshatra is."
            }
        ],
        max_tokens=1024,
        reasoning_effort="none",
        temperature=1.0,
        stream=False
    )

    print("Finish reason:", response.choices[0].finish_reason)
    print("\nGENERATED ANSWER:")
    print(response.choices[0].message.content)

except Exception as e:
    print("API ERROR:", repr(e))

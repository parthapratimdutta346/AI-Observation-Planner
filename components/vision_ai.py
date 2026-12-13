import json
from PIL import Image
from google import genai
from components.secrets_utils import get_secret


def identify_image(uploaded_file):
    api_key = get_secret("GEMINI_API_KEY")
    if not api_key:
        return {
            "astronomy_related": False,
            "primary_object": "",
            "secondary_objects": [],
            "description": "GEMINI_API_KEY is not configured. Add it to .env or Streamlit App Secrets.",
            "confidence": "Unavailable"
        }

    client = genai.Client(api_key=api_key)
    image = Image.open(uploaded_file)

    prompt = """
You are an astronomy image analysis expert.

Analyze the uploaded image.

Return ONLY valid JSON.

{
    "astronomy_related": true,
    "primary_object": "",
    "secondary_objects": [],
    "description": "",
    "confidence": ""
}

Rules:

- If NOT astronomy related:
{
    "astronomy_related": false,
    "primary_object": "",
    "secondary_objects": [],
    "description": "Not an astronomy image.",
    "confidence": "High"
}

Do not write markdown.
Do not write explanations.
Return JSON only.
"""

    response = client.models.generate_content(
        model="models/gemini-flash-latest",
        contents=[image, prompt]
    )

    try:
        return json.loads(response.text)
    except Exception:
        return {
            "astronomy_related": False,
            "primary_object": "",
            "secondary_objects": [],
            "description": response.text,
            "confidence": "Unknown"
        }
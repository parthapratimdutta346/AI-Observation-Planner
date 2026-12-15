# AI Observation Planner

**Live App:** https://ai-observation-planner-fvbn6gdqzvkq5kjaleoqrw.streamlit.app/

An AI-powered astronomy observation planner and Indian Knowledge System (IKS) assistant built with **Streamlit**, **Skyfield**, **scikit-learn**, **FAISS RAG**, **OpenWeather**, **NVIDIA Nemotron**, and **Google Gemini Vision**.

## Features
- **Observation Planner**: Combines live/forecast weather data, Skyfield celestial ephemeris (`de421.bsp`), Nakshatra mappings, and ML sky-quality predictions (`quality_model.pkl`).
- **Sky Objects & IKS Knowledge**: Explores celestial objects, ancient Indian astronomical texts, scholars, Navagraha, and Nakshatras with RAG-grounded Q&A (`vectorstore/`).
- **Image Analysis**: Analyzes uploaded astronomy photos via Gemini Vision (`components/vision_ai.py`).

## Running Locally

```bash
pip install -r requirements.txt
streamlit run app.py
```

Create a `.env` file (or `.streamlit/secrets.toml`) with:
```toml
OPENWEATHER_API_KEY = "your-openweather-key"
NVIDIA_API_KEY = "your-nvidia-key"
GEMINI_API_KEY = "your-gemini-key"
```

## Deploying on Streamlit Community Cloud
GitHub Pages only hosts static HTML/JS/CSS and cannot execute Python/Streamlit. Deploy this repository directly on [Streamlit Community Cloud](https://share.streamlit.io/) with `app.py` as the main file and add the three API keys above in **App Settings -> Secrets**.

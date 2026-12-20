---
title: Idea machine
emoji: 🎬
colorFrom: green
colorTo: yellow
sdk: gradio
sdk_version: 6.34.0
python_version: '3.12'
app_file: app.py
pinned: false
---

# Idea machine

A small web app. You give a song or film topic. It gives you five YouTube titles, a description and ten hashtags.

## What it does

- You pick **Song** or **Film** and type a topic, for example `Bound 2 (Yeezus)` or `Dune: Part Three`.
- Four example chips fill the topic for you.
- The FastAPI backend sends the topic to an AI model on NVIDIA NIM and asks for JSON.
- The page shows the titles, the description and the hashtags in cards.
- Each card has a **Copy** button.

The page uses the Linear style: near-black canvas, hairline borders, Inter type and one acid-lime button.

## Stack

- Python 3.10+, FastAPI, Uvicorn, httpx
- One HTML file with inline CSS and JavaScript. No build step and no frontend framework.

## Run it

1. Install the packages:

   ```
   pip install -r requirements.txt
   ```

2. Copy `.env.example` to `.env` and add your key from [build.nvidia.com](https://build.nvidia.com):

   ```
   NVIDIA_API_KEY=your-key-here
   ```

3. Start the server:

   ```
   python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --env-file .env
   ```

4. Open http://localhost:8000

Hosted on Hugging Face Spaces with the Gradio SDK. The app runs on port 7860.

## Settings

| Name | Default | What it does |
|------|---------|--------------|
| `NVIDIA_API_KEY` | empty | Your API key. Without it the app returns sample text. |
| `AI_BASE_URL` | `https://integrate.api.nvidia.com/v1` | Any OpenAI-compatible API base URL. |
| `AI_MODEL` | `nvidia/nemotron-3.5-lightning-30b-a3b` | The model name. |

The app turns model thinking off with `chat_template_kwargs.enable_thinking`.

## API

`POST /api/ideas`

```json
{ "topic": "Dune: Part Three", "kind": "film" }
```

Reply:

```json
{
  "titles": ["..."],
  "description": "...",
  "hashtags": ["#..."]
}
```

`kind` is `song` or `film`. If the AI reply is not valid JSON, the app tries one more time.

## Files

```
app/main.py            FastAPI app and the AI call
app/static/index.html  the whole frontend
app.py                 entry point for Hugging Face Spaces
requirements.txt       Python packages
.env.example           settings template
```
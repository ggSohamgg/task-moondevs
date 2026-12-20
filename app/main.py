"""Idea machine: makes YouTube titles, a description and hashtags from a topic."""

import json
import os
import re
from pathlib import Path

import httpx
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"

API_KEY = os.getenv("NVIDIA_API_KEY") or os.getenv("AI_API_KEY", "")
BASE_URL = os.getenv("AI_BASE_URL", "https://integrate.api.nvidia.com/v1")
MODEL = os.getenv("AI_MODEL", "nvidia/nemotron-3.5-lightning-30b-a3b")

app = FastAPI(title="Idea machine")
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


class Request(BaseModel):
    topic: str = Field(min_length=2, max_length=200)
    kind: str = "song"


SYSTEM_PROMPT = (
    "You are a YouTube idea writer. Reply with JSON only, no text around it. "
    'The JSON has this shape: {"titles": ["..."], "description": "...", "hashtags": ["..."]}. '
    "Give 5 titles. Each title is short and clickable. The description has 3 or 4 short "
    "lines and ends with a call to action. Give 10 hashtags. Each hashtag starts with # and "
    "has no spaces."
)


def build_prompt(topic: str, kind: str) -> str:
    if kind == "film":
        subject = f"a YouTube video about the film or film topic: {topic}"
    else:
        subject = f"a YouTube video about the song or music topic: {topic}"
    return f"Make ideas for {subject}."


def offline_ideas(topic: str, kind: str) -> dict:
    """Fallback when no API key is set. Simple samples, no AI."""
    word = "film" if kind == "film" else "song"
    slug = re.sub(r"[^a-z0-9]+", "", topic.lower())
    return {
        "titles": [
            f"{topic} — the full story",
            f"Why {topic} still matters",
            f"{topic}: 5 things you missed",
            f"The truth about {topic}",
            f"{topic} explained in 5 minutes",
        ],
        "description": (
            f"In this video we look at {topic}, a {word} you asked for.\n"
            f"We go through the details, the best moments and the parts most people miss.\n"
            "Subscribe for more videos like this, and tell me your favorite part in the comments."
        ),
        "hashtags": [
            "#" + slug, f"#{word}", "#" + word + "review", "#youtube",
            "#" + word + "facts", "#story", "#explained", "#mustwatch",
            "#top5", "#subscribe",
        ],
        "offline": True,
    }


def clean_json(text: str) -> dict:
    text = text.strip()
    text = re.sub(r"^```(?:json)?|```$", "", text, flags=re.MULTILINE).strip()
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end == -1:
        raise ValueError("No JSON object in the AI reply.")
    # strict=False lets raw newlines sit inside strings, which models often write.
    return json.loads(text[start : end + 1], strict=False)


def normalize(data: dict, topic: str, kind: str) -> dict:
    titles = [str(t).strip() for t in data.get("titles", []) if str(t).strip()][:5]
    tags = []
    for tag in data.get("hashtags", []):
        tag = str(tag).strip().replace(" ", "")
        if not tag:
            continue
        tags.append(tag if tag.startswith("#") else "#" + tag)
    description = str(data.get("description", "")).strip()
    if not titles or not description:
        raise ValueError("The AI reply is not complete.")
    return {"titles": titles, "description": description, "hashtags": tags[:10]}


async def ask_ai(topic: str, kind: str) -> dict:
    payload = {
        "model": MODEL,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": build_prompt(topic, kind)},
        ],
        "temperature": 0.9,
        "top_p": 0.95,
        "max_tokens": 4096,
        "extra_body": {"chat_template_kwargs": {"enable_thinking": False}},
    }
    # The OpenAI SDK merges extra_body into the body. Over plain HTTP send it top level.
    payload["chat_template_kwargs"] = payload.pop("extra_body")["chat_template_kwargs"]
    last_error = None
    for attempt in range(2):
        async with httpx.AsyncClient(timeout=45) as client:
            res = await client.post(
                f"{BASE_URL.rstrip('/')}/chat/completions",
                headers={"Authorization": f"Bearer {API_KEY}"},
                json=payload,
            )
        if res.status_code != 200:
            reason = res.text[:300].strip()
            raise HTTPException(502, f"The AI service returned {res.status_code}. {reason}")
        content = res.json()["choices"][0]["message"]["content"]
        try:
            return normalize(clean_json(content), topic, kind)
        except (ValueError, KeyError, json.JSONDecodeError) as exc:
            last_error = exc
            print("AI reply could not be parsed:", exc, "|", content[:600])
    raise HTTPException(502, f"Could not read the AI reply: {last_error}")


@app.get("/")
async def index():
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/status")
async def status():
    return {"ai": bool(API_KEY), "model": MODEL if API_KEY else None}


@app.post("/api/ideas")
async def ideas(req: Request):
    topic = req.topic.strip()
    kind = req.kind if req.kind in ("song", "film") else "song"
    if not topic:
        raise HTTPException(422, "Write a topic first.")
    if not API_KEY:
        return offline_ideas(topic, kind)
    try:
        return await ask_ai(topic, kind)
    except HTTPException:
        raise
    except (ValueError, KeyError, json.JSONDecodeError) as exc:
        raise HTTPException(502, f"Could not read the AI reply: {exc}") from exc
    except httpx.HTTPError as exc:
        raise HTTPException(502, f"Could not reach the AI service: {exc}") from exc

"""Minimal Gemini REST client. The API key is read ONLY from settings.GEMINI_API_KEY (env var GEMINI_API_KEY)."""
import json
import logging
import re

import requests
from django.conf import settings

log = logging.getLogger(__name__)
_working = {"backend": None}


class GeminiError(Exception):
    """Raised with a user-friendly message whenever Gemini cannot answer."""


def is_configured():
    k = settings.GEMINI_API_KEY or ""
    return bool(k.strip()) and "YOUR_GEMINI" not in k


def _endpoints():
    m = settings.GEMINI_MODEL
    studio = ("studio", f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent")
    vertex = ("vertex", f"https://aiplatform.googleapis.com/v1/publishers/google/models/{m}:generateContent")
    pref = settings.GEMINI_BACKEND.lower()
    if pref == "studio":
        return [studio]
    if pref == "vertex":
        return [vertex]
    order = [studio, vertex]
    if _working["backend"] == "vertex":
        order.reverse()
    return order


def generate(prompt=None, *, system="", history=None, json_mode=False, temperature=0.7, max_tokens=4096):
    if not is_configured():
        raise GeminiError("The AI tutor is not configured yet. Add GEMINI_API_KEY to your .env file and restart the server.")
    contents = [{"role": "user" if r == "user" else "model", "parts": [{"text": t}]} for r, t in (history or [])]
    if prompt:
        contents.append({"role": "user", "parts": [{"text": prompt}]})
    body = {"contents": contents, "generationConfig": {"temperature": temperature, "maxOutputTokens": max_tokens}}
    if system:
        body["systemInstruction"] = {"parts": [{"text": system}]}
    if json_mode:
        body["generationConfig"]["responseMimeType"] = "application/json"
    headers = {"Content-Type": "application/json", "x-goog-api-key": settings.GEMINI_API_KEY}
    last = "Gemini request failed."
    for name, url in _endpoints():
        try:
            r = requests.post(url, json=body, headers=headers, timeout=60)
        except requests.RequestException:
            raise GeminiError("Could not reach Gemini. Check your internet connection and try again.")
        if r.status_code == 200:
            _working["backend"] = name
            try:
                parts = r.json()["candidates"][0]["content"]["parts"]
                text = "".join(p.get("text", "") for p in parts).strip()
            except (KeyError, IndexError, ValueError):
                raise GeminiError("Gemini returned an empty or blocked answer. Try rephrasing.")
            if not text:
                raise GeminiError("Gemini returned an empty answer. Try again.")
            return text
        try:
            last = r.json().get("error", {}).get("message", last)
        except ValueError:
            pass
        log.warning("Gemini %s backend failed: %s %s", name, r.status_code, last[:200])
        if r.status_code == 429:
            raise GeminiError("Gemini rate limit reached. Please wait a minute and try again.")
        if r.status_code not in (400, 401, 403, 404):
            break
    raise GeminiError(f"Gemini error: {last[:180]}")


def parse_json(text):
    t = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.M).strip()
    try:
        return json.loads(t)
    except ValueError:
        m = re.search(r"[\[{].*[\]}]", t, re.S)
        if m:
            try:
                return json.loads(m.group(0))
            except ValueError:
                pass
    raise GeminiError("The AI answer was not in the expected format. Please try again.")

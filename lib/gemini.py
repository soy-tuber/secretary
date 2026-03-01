"""Gemini client helpers."""

import json
import os

import streamlit as st
from google import genai
from google.genai import types


def _model() -> str:
    return os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")


@st.cache_resource
def _client() -> genai.Client:
    return genai.Client()


def extract_json(file_bytes: bytes, mime_type: str, prompt: str, temperature: float = 0.0) -> dict:
    resp = _client().models.generate_content(
        model=_model(),
        contents=[types.Part.from_bytes(data=file_bytes, mime_type=mime_type), prompt],
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            temperature=temperature,
        ),
    )
    return json.loads(resp.text)


def ask_text(prompt: str, temperature: float = 0.7) -> str:
    resp = _client().models.generate_content(
        model=_model(),
        contents=prompt,
        config=types.GenerateContentConfig(temperature=temperature),
    )
    return resp.text


def ask_image(image_bytes: bytes, mime_type: str, prompt: str, temperature: float = 0.4) -> str:
    resp = _client().models.generate_content(
        model=_model(),
        contents=[types.Part.from_bytes(data=image_bytes, mime_type=mime_type), prompt],
        config=types.GenerateContentConfig(temperature=temperature),
    )
    return resp.text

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


def _lite_model() -> str:
    return os.environ.get("GEMINI_LITE_MODEL", "gemini-3.1-flash-lite-preview")


def classify_and_extract(prompt: str, files: list[tuple[bytes, str]] | None = None) -> list[dict]:
    """入力を分類し、該当CSVのカラムに合わせて構造化データを抽出する."""
    system_prompt = """\
あなたはデータ仕分けアシスタントです。
ユーザーの入力（テキスト、メール文面、画像、ファイル等）を解析し、以下のカテゴリに分類してください。
1つの入力から複数カテゴリのデータが抽出できる場合は、すべて抽出してください。

カテゴリとカラム定義:
- todos: {"title": "タスク名", "due_date": "YYYY-MM-DD", "priority": "高/中/低", "status": "未着手", "category": "タスク/予約/情報収集/連絡/その他", "notes": ""}
- contacts: {"name": "氏名", "organization": "組織名", "department": "部署", "position": "役職", "email": "メール", "phone": "電話番号", "notes": ""}
- schedule_slots: {"date": "YYYY-MM-DD", "start_time": "HH:MM", "end_time": "HH:MM", "status": "空き/調整中/確定", "proposed_to": "相手名", "subject": "件名", "notes": ""}
- meetings: {"date": "YYYY-MM-DD", "contact_name": "相手名", "location": "場所", "summary": "概要", "action_items": "アクションアイテム"}
- invoice: {"請求日": "YYYY-MM-DD", "支払期限": "YYYY-MM-DD", "会社名": "", "件名": "", "報酬(税抜)": 0, "実費": 0}
- receipt: {"store_name": "", "recipient_name": "", "receipt_date": "YYYY-MM-DD", "subject": "", "amount_excluding_tax": 0, "tax_amount": 0, "amount_including_tax": 0, "payment_method": "", "notes": ""}
- nippo: {"date": "YYYY-MM-DD", "tasks_completed": "", "tasks_pending": "", "issues": ""}
- meals: {"date": "YYYY-MM-DD", "input_type": "text/image", "description": "食事内容"}

ルール:
- 日付が相対表現（「来週火曜」「明日」等）の場合、今日を基準に絶対日付に変換すること
- 判別できないフィールドは空文字または0にすること
- どのカテゴリにも該当しない場合は空配列 [] を返すこと

JSON配列で返してください:
[{"category": "カテゴリ名", "data": {カラムに対応するデータ}, "summary": "何を抽出したかの一言説明"}]
"""
    from datetime import datetime, timezone, timedelta
    today = datetime.now(timezone(timedelta(hours=9))).strftime("%Y-%m-%d (%A)")

    contents: list = []
    if files:
        for data, mime in files:
            contents.append(types.Part.from_bytes(data=data, mime_type=mime))
    contents.append(f"今日の日付: {today}\n\n{prompt}")

    resp = _client().models.generate_content(
        model=_lite_model(),
        contents=contents,
        config=types.GenerateContentConfig(
            system_instruction=system_prompt,
            response_mime_type="application/json",
            temperature=0.0,
        ),
    )
    return json.loads(resp.text)


def ask_lite(prompt: str, files: list[tuple[bytes, str]] | None = None, temperature: float = 0.7) -> str:
    """Gemini Flash Lite でテキスト／マルチモーダル応答を返す."""
    contents: list = []
    if files:
        for data, mime in files:
            contents.append(types.Part.from_bytes(data=data, mime_type=mime))
    contents.append(prompt)
    resp = _client().models.generate_content(
        model=_lite_model(),
        contents=contents,
        config=types.GenerateContentConfig(temperature=temperature),
    )
    return resp.text


def chat_secretary(messages: list[dict], system_instruction: str, temperature: float = 0.7) -> str:
    """会話履歴を渡してチャット応答を返す."""
    contents = []
    for msg in messages:
        role = "user" if msg["role"] == "user" else "model"
        contents.append(types.Content(role=role, parts=[types.Part.from_text(text=msg["content"])]))
    resp = _client().models.generate_content(
        model=_model(),
        contents=contents,
        config=types.GenerateContentConfig(
            system_instruction=system_instruction,
            temperature=temperature,
        ),
    )
    return resp.text

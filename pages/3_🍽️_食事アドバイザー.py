"""食事アドバイザー: 写真/テキスト → Gemini → CSV 蓄積."""

from datetime import date
from pathlib import Path

import pandas as pd
import streamlit as st

from lib.csv_store import append_row, ensure_csv, load_df
from lib.gemini import ask_image, ask_text

APP_ROOT = Path(__file__).resolve().parent.parent
CSV_PATH = str(APP_ROOT / "data" / "meals.csv")

FIELDS = ["date", "input_type", "description", "advice"]

TEXT_PROMPT = """\
あなたはパーソナルトレーナーです。以下の食事報告を評価してください。

1. 総合評価（良い点）
2. 改善すべき点（具体的に）
3. 励ましの一言

食事報告:
{text}
"""

IMAGE_PROMPT = """\
あなたはパーソナルトレーナーです。この食事の写真を分析してください。

1. 写っている料理の特定
2. 推定カロリー・栄養素（タンパク質/脂質/炭水化物）
3. 良い点
4. 改善すべき点
5. 励ましの一言
"""

MIME_MAP = {
    "png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg",
    "gif": "image/gif", "webp": "image/webp",
}

# ── UI ──
st.title("🍽️ 食事アドバイザー")

ensure_csv(CSV_PATH, FIELDS)

tab_photo, tab_text = st.tabs(["📸 写真で記録", "✏️ テキストで記録"])

with tab_photo:
    uploaded = st.file_uploader("食事の写真", type=["png", "jpg", "jpeg", "gif", "webp"])
    if uploaded:
        st.image(uploaded, width=300)
        if st.button("分析する", key="photo_btn", type="primary"):
            ext = uploaded.name.rsplit(".", 1)[-1].lower()
            mime = MIME_MAP.get(ext, "image/jpeg")
            with st.spinner("Gemini で分析中..."):
                try:
                    advice = ask_image(uploaded.read(), mime, IMAGE_PROMPT)
                    st.markdown(advice)
                    append_row(CSV_PATH, FIELDS, {
                        "date": date.today().isoformat(),
                        "input_type": "image",
                        "description": uploaded.name,
                        "advice": advice,
                    })
                    st.toast("保存しました")
                except Exception as e:
                    st.error(f"エラー: {e}")

with tab_text:
    meal_text = st.text_area("今日の食事を記録", placeholder="朝: トースト、コーヒー\n昼: 鶏胸肉サラダ\n夜: 鮭の塩焼き、味噌汁、玄米", height=150)
    if st.button("アドバイスをもらう", key="text_btn", type="primary"):
        if not meal_text.strip():
            st.warning("食事内容を入力してください。")
        else:
            with st.spinner("Gemini で分析中..."):
                try:
                    advice = ask_text(TEXT_PROMPT.format(text=meal_text.strip()))
                    st.markdown(advice)
                    append_row(CSV_PATH, FIELDS, {
                        "date": date.today().isoformat(),
                        "input_type": "text",
                        "description": meal_text.strip(),
                        "advice": advice,
                    })
                    st.toast("保存しました")
                except Exception as e:
                    st.error(f"エラー: {e}")

# ── 履歴 ──
st.divider()
st.subheader("履歴")

df = load_df(CSV_PATH, FIELDS)
if df.empty:
    st.info("まだ記録がありません。")
else:
    df["date"] = pd.to_datetime(df["date"])
    df = df.sort_values("date", ascending=False).reset_index(drop=True)
    for _, row in df.iterrows():
        d = row["date"].strftime("%Y-%m-%d") if hasattr(row["date"], "strftime") else str(row["date"])
        icon = "📸" if row["input_type"] == "image" else "✏️"
        with st.expander(f"{icon} {d} — {row['description'][:40]}"):
            st.markdown(row["advice"])

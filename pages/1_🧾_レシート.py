"""レシート読取: PDF/画像アップロード → Gemini Vision → CSV 蓄積."""

from pathlib import Path

import streamlit as st

from lib.csv_store import append_row, ensure_csv, load_df
from lib.gemini import extract_json

APP_ROOT = Path(__file__).resolve().parent.parent
CSV_PATH = str(APP_ROOT / "data" / "receipt.csv")

FIELDS = [
    "store_name", "recipient_name", "receipt_date", "subject",
    "amount_excluding_tax", "tax_amount", "amount_including_tax",
    "payment_method", "notes",
]

PROMPT = """\
このレシート/領収書の画像を解析し、以下のJSON形式で出力してください。
Markdown記号は含めず、純粋なJSONのみ返してください。

{
  "store_name": "発行元の店名・会社名",
  "recipient_name": "宛名（なければ空文字）",
  "receipt_date": "YYYY-MM-DD",
  "subject": "品目・摘要の要約",
  "amount_excluding_tax": 税抜金額（数値）,
  "tax_amount": 消費税額（数値）,
  "amount_including_tax": 税込合計（数値）,
  "payment_method": "現金/クレジットカード/電子マネー等",
  "notes": "特記事項（なければ空文字）"
}
"""

MIME_MAP = {
    "pdf": "application/pdf", "png": "image/png",
    "jpg": "image/jpeg", "jpeg": "image/jpeg",
}

# ── UI ──
st.title("🧾 レシート読取")

ensure_csv(CSV_PATH, FIELDS)

uploaded = st.file_uploader(
    "PDF または画像をアップロード",
    type=["pdf", "png", "jpg", "jpeg"],
    accept_multiple_files=True,
)

if uploaded and st.button("解析する", type="primary"):
    results = []
    progress = st.progress(0)
    for i, f in enumerate(uploaded):
        ext = f.name.rsplit(".", 1)[-1].lower()
        mime = MIME_MAP.get(ext, "application/pdf")
        with st.spinner(f"解析中: {f.name}"):
            try:
                data = extract_json(f.read(), mime, PROMPT)
                results.append((f.name, data, None))
            except Exception as e:
                results.append((f.name, None, str(e)))
        progress.progress((i + 1) / len(uploaded))

    saved = 0
    for name, data, err in results:
        if err:
            st.error(f"{name}: {err}")
        else:
            st.success(f"{name}: {data.get('store_name') or '?'} / ¥{int(data.get('amount_including_tax') or 0):,}")
            row = {field: data.get(field, "") for field in FIELDS}
            append_row(CSV_PATH, FIELDS, row)
            saved += 1

    if saved:
        st.toast(f"{saved}件 保存しました")

# ── 履歴 ──
st.divider()
st.subheader("履歴")

df = load_df(CSV_PATH, FIELDS)
if df.empty:
    st.info("まだデータがありません。")
else:
    st.dataframe(
        df.iloc[::-1].reset_index(drop=True),
        column_config={
            "store_name": st.column_config.TextColumn("店名"),
            "receipt_date": st.column_config.TextColumn("日付"),
            "subject": st.column_config.TextColumn("摘要", width="large"),
            "amount_including_tax": st.column_config.NumberColumn("税込金額", format="¥%d"),
            "amount_excluding_tax": st.column_config.NumberColumn("税抜金額", format="¥%d"),
            "tax_amount": st.column_config.NumberColumn("消費税", format="¥%d"),
            "payment_method": st.column_config.TextColumn("支払方法"),
            "recipient_name": st.column_config.TextColumn("宛名"),
            "notes": st.column_config.TextColumn("備考"),
        },
        use_container_width=True,
        hide_index=True,
    )

"""請求書: フォーム入力 → CSV 蓄積 + 計算結果表示."""

import json
import math
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import streamlit as st

from lib.csv_store import append_row, ensure_csv, load_df

APP_ROOT = Path(__file__).resolve().parent.parent
CSV_PATH = str(APP_ROOT / "data" / "invoice.csv")
SETTINGS_PATH = str(APP_ROOT / "config" / "invoice_settings.json")

FIELDS = ["請求日", "支払期限", "会社名", "件名", "報酬(税抜)", "実費"]


def _load_settings() -> dict:
    with open(SETTINGS_PATH, encoding="utf-8") as f:
        return json.load(f)


def _calc(df: pd.DataFrame, tax_rate: float, wh_rate: float) -> pd.DataFrame:
    out = df.copy()
    houshu = out["報酬(税抜)"].fillna(0).astype(int)
    jitsuhi = out["実費"].fillna(0).astype(int)
    out["消費税"] = (houshu * tax_rate).apply(math.floor)
    out["源泉徴収"] = (houshu * wh_rate).apply(math.floor)
    out["合計"] = houshu + out["消費税"] + jitsuhi - out["源泉徴収"]
    return out


# ── UI ──
st.title("💰 請求書")

ensure_csv(CSV_PATH, FIELDS)
settings = _load_settings()

# ── Sidebar: settings ──
with st.sidebar:
    st.header("設定")
    tax_rate = st.number_input("消費税率", value=settings["tax_rate"], format="%.4f", step=0.01)
    wh_rate = st.number_input("源泉徴収率", value=settings["withholding_rate"], format="%.4f", step=0.001)
    st.divider()
    st.subheader("発行者")
    issuer_name = st.text_input("発行者名", value=settings["issuer"]["name"])
    reg_number = st.text_input("登録番号", value=settings["issuer"]["registration_number"])
    st.divider()
    st.subheader("振込先")
    bank = settings["bank"]
    bank_name = st.text_input("銀行名", value=bank["bank_name"])
    branch = st.text_input("支店名", value=bank["branch_name"])
    acc_type = st.text_input("口座種別", value=bank["account_type"])
    acc_num = st.text_input("口座番号", value=bank["account_number"])
    acc_holder = st.text_input("口座名義", value=bank["account_holder"])

# ── 入力フォーム ──
today = date.today()
default_due = today + timedelta(days=30)

with st.form("invoice_form", clear_on_submit=True):
    col1, col2 = st.columns(2)
    with col1:
        invoice_date = st.date_input("請求日", value=today)
        company = st.text_input("会社名")
        houshu = st.number_input("報酬(税抜)", min_value=0, step=1000, format="%d")
    with col2:
        due_date = st.date_input("支払期限", value=default_due)
        subject = st.text_input("件名")
        jitsuhi = st.number_input("実費", min_value=0, step=100, value=0, format="%d")

    submitted = st.form_submit_button("Submit", type="primary", use_container_width=True)

if submitted:
    if not company.strip():
        st.warning("会社名を入力してください。")
    elif houshu == 0 and jitsuhi == 0:
        st.warning("報酬または実費を入力してください。")
    else:
        append_row(CSV_PATH, FIELDS, {
            "請求日": invoice_date.isoformat(),
            "支払期限": due_date.isoformat(),
            "会社名": company.strip(),
            "件名": subject.strip(),
            "報酬(税抜)": houshu,
            "実費": jitsuhi,
        })
        st.success(f"{company} の請求データを保存しました。")
        st.rerun()

# ── 履歴 + 計算結果 ──
st.divider()
st.subheader("請求データ一覧")

df = load_df(CSV_PATH, FIELDS)
if df.empty:
    st.info("まだ請求データがありません。")
else:
    result = _calc(df, tax_rate, wh_rate)

    st.dataframe(
        result,
        use_container_width=True,
        column_config={
            "報酬(税抜)": st.column_config.NumberColumn(format="¥%d"),
            "消費税": st.column_config.NumberColumn(format="¥%d"),
            "源泉徴収": st.column_config.NumberColumn(format="¥%d"),
            "実費": st.column_config.NumberColumn(format="¥%d"),
            "合計": st.column_config.NumberColumn(format="¥%d"),
        },
        hide_index=True,
    )

    total_sum = int(result["合計"].sum())
    st.metric("合計金額", f"¥{total_sum:,}")

    st.caption("Markdown 請求書の生成: `uv run python generate.py`")

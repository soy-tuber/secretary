"""日報: Streamlit フォーム → CSV 追記."""

from datetime import date
from pathlib import Path

import pandas as pd
import streamlit as st

from lib.csv_store import append_row, ensure_csv, load_df

APP_ROOT = Path(__file__).resolve().parent.parent
CSV_PATH = str(APP_ROOT / "data" / "nippo.csv")

FIELDS = ["date", "tasks_completed", "tasks_pending", "issues"]

# ── UI ──
st.title("📋 日報")

ensure_csv(CSV_PATH, FIELDS)

with st.form("nippo_form", clear_on_submit=True):
    col1, col2 = st.columns([1, 3])
    with col1:
        d = st.date_input("日付", value=date.today())
    with col2:
        st.markdown("")  # spacer

    tasks_completed = st.text_area("完了タスク", placeholder="・API実装完了\n・テスト追加", height=100)
    tasks_pending = st.text_area("未完了タスク", placeholder="・ドキュメント作成\n・コードレビュー待ち", height=100)
    issues = st.text_area("課題・所感", placeholder="・デプロイ手順を整理したい", height=80)

    submitted = st.form_submit_button("Submit", type="primary", use_container_width=True)

if submitted:
    if not tasks_completed.strip() and not tasks_pending.strip() and not issues.strip():
        st.warning("少なくとも1つの項目を入力してください。")
    else:
        append_row(CSV_PATH, FIELDS, {
            "date": d.isoformat(),
            "tasks_completed": tasks_completed.strip(),
            "tasks_pending": tasks_pending.strip(),
            "issues": issues.strip(),
        })
        st.success(f"{d} の日報を保存しました。")
        st.rerun()

# ── 履歴 ──
st.divider()
st.subheader("履歴")

df = load_df(CSV_PATH, FIELDS)
if df.empty:
    st.info("まだ日報がありません。")
else:
    df["date"] = pd.to_datetime(df["date"])
    df = df.sort_values("date", ascending=False).reset_index(drop=True)
    st.dataframe(
        df,
        column_config={
            "date": st.column_config.DateColumn("日付", format="YYYY-MM-DD"),
            "tasks_completed": st.column_config.TextColumn("完了タスク", width="large"),
            "tasks_pending": st.column_config.TextColumn("未完了タスク", width="large"),
            "issues": st.column_config.TextColumn("課題・所感", width="large"),
        },
        use_container_width=True,
        hide_index=True,
    )

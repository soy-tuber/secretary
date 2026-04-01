"""面談記録 - 誰とどんな話をしたかを記録・検索."""

import datetime

import pandas as pd
import streamlit as st

from lib.csv_store import append_row, ensure_csv, load_df

st.set_page_config(page_title="面談記録", page_icon="📝", layout="wide")
st.title("📝 面談記録")

# --- 定数 ---
MEETINGS_CSV = "data/meetings.csv"
MEETINGS_FIELDS = ["id", "date", "contact_name", "location", "summary", "action_items", "created_at"]
CONTACTS_CSV = "data/contacts.csv"
CONTACTS_FIELDS = [
    "id", "name", "organization", "department", "position",
    "email", "phone", "notes", "created_at", "updated_at",
]

ensure_csv(MEETINGS_CSV, MEETINGS_FIELDS)
ensure_csv(CONTACTS_CSV, CONTACTS_FIELDS)

meetings_df = load_df(MEETINGS_CSV, MEETINGS_FIELDS)
contacts_df = load_df(CONTACTS_CSV, CONTACTS_FIELDS)

today = datetime.date.today()

# ========== 検索 ==========
st.subheader("🔍 検索・フィルタ")
col_s1, col_s2 = st.columns(2)
search = col_s1.text_input("キーワード検索", placeholder="例: プロジェクト、予算")
contact_filter = col_s2.text_input("相手の名前で絞り込み", placeholder="例: 山田")

filtered = meetings_df
if search and not filtered.empty:
    mask = pd.Series(False, index=filtered.index)
    for col in ["summary", "action_items", "location"]:
        if col in filtered.columns:
            mask |= filtered[col].astype(str).str.contains(search, case=False, na=False)
    filtered = filtered[mask]

if contact_filter and not filtered.empty:
    filtered = filtered[
        filtered["contact_name"].astype(str).str.contains(contact_filter, case=False, na=False)
    ]

# ========== 一覧 ==========
st.subheader(f"📋 記録一覧（{len(filtered)}件）")

if not filtered.empty:
    # 新しい順
    filtered_sorted = filtered.sort_values("date", ascending=False)
    for idx, row in filtered_sorted.iterrows():
        with st.expander(f"📅 {row['date']} — **{row['contact_name']}** @ {row.get('location', '-')}"):
            st.markdown(f"**概要:** {row.get('summary', '-')}")
            st.markdown(f"**アクションアイテム:** {row.get('action_items', '-')}")
            st.caption(f"記録日: {row.get('created_at', '-')}")
else:
    st.info("面談記録がありません。")

# ========== 新規追加 ==========
st.divider()
st.subheader("➕ 新しい面談記録を追加")

with st.form("add_meeting"):
    col1, col2 = st.columns(2)
    date = col1.date_input("日付", value=today)
    contact_name = col1.text_input("相手の名前 *")
    location = col2.text_input("場所", placeholder="例: 本社会議室A、Zoom")
    summary = st.text_area("概要 *", placeholder="面談の内容を記録...")
    action_items = st.text_area("アクションアイテム", placeholder="次のステップや宿題を記録...")

    if st.form_submit_button("記録を保存", type="primary"):
        if contact_name and summary:
            new_id = int(meetings_df["id"].max()) + 1 if not meetings_df.empty else 1
            append_row(MEETINGS_CSV, MEETINGS_FIELDS, {
                "id": new_id,
                "date": date.isoformat(),
                "contact_name": contact_name,
                "location": location,
                "summary": summary,
                "action_items": action_items,
                "created_at": today.isoformat(),
            })
            st.success("面談記録を保存しました。")
            st.rerun()
        else:
            st.error("名前と概要は必須です。")

"""秘書ダッシュボード - 全体概要・To-Do・アラート."""

import datetime

import pandas as pd
import streamlit as st

from lib.csv_store import append_row, ensure_csv, load_df

st.set_page_config(page_title="秘書ダッシュボード", page_icon="📊", layout="wide")
st.title("📊 秘書ダッシュボード")

# --- 定数 ---
TODO_CSV = "data/todos.csv"
TODO_FIELDS = ["id", "title", "due_date", "priority", "status", "category", "notes", "created_at"]
SCHEDULE_CSV = "data/schedule_slots.csv"
SCHEDULE_FIELDS = [
    "id", "date", "start_time", "end_time", "status",
    "proposed_to", "subject", "notes", "created_at", "updated_at",
]
CONTACTS_CSV = "data/contacts.csv"
CONTACTS_FIELDS = [
    "id", "name", "organization", "department", "position",
    "email", "phone", "notes", "created_at", "updated_at",
]

today = datetime.date.today()

# --- データ読み込み ---
ensure_csv(TODO_CSV, TODO_FIELDS)
ensure_csv(SCHEDULE_CSV, SCHEDULE_FIELDS)
ensure_csv(CONTACTS_CSV, CONTACTS_FIELDS)

todos_df = load_df(TODO_CSV, TODO_FIELDS)
slots_df = load_df(SCHEDULE_CSV, SCHEDULE_FIELDS)
contacts_df = load_df(CONTACTS_CSV, CONTACTS_FIELDS)

# ========== サマリーカード ==========
st.subheader("📌 本日のサマリー")
col1, col2, col3, col4 = st.columns(4)

pending_todos = todos_df[todos_df["status"].isin(["未着手", "進行中"])] if not todos_df.empty else pd.DataFrame()
overdue_todos = pd.DataFrame()
if not pending_todos.empty and "due_date" in pending_todos.columns:
    pending_todos_with_date = pending_todos.dropna(subset=["due_date"])
    if not pending_todos_with_date.empty:
        overdue_todos = pending_todos_with_date[
            pd.to_datetime(pending_todos_with_date["due_date"]).dt.date < today
        ]

adjusting_slots = slots_df[slots_df["status"] == "調整中"] if not slots_df.empty else pd.DataFrame()

col1.metric("📝 未完了タスク", len(pending_todos))
col2.metric("⚠️ 期限超過", len(overdue_todos))
col3.metric("🔄 調整中の日程", len(adjusting_slots))
col4.metric("👥 登録済み連絡先", len(contacts_df))

# ========== アラート ==========
if not overdue_todos.empty:
    st.warning("⚠️ **期限超過のタスクがあります！**")
    for _, row in overdue_todos.iterrows():
        st.markdown(f"- **{row['title']}** （期限: {row['due_date']}、優先度: {row['priority']}）")

if not adjusting_slots.empty:
    st.info("🔄 **日程調整中の候補があります**")
    for _, row in adjusting_slots.iterrows():
        st.markdown(f"- {row['date']} {row['start_time']}〜{row['end_time']}：{row['proposed_to']}さんへ提示中（{row['subject']}）")

# ========== To-Do 一覧 ==========
st.divider()
st.subheader("📝 To-Do リスト")

tab_active, tab_all, tab_add = st.tabs(["未完了", "すべて", "➕ 新規追加"])

with tab_active:
    if not pending_todos.empty:
        for idx, row in pending_todos.iterrows():
            priority_badge = {"高": "🔴", "中": "🟡", "低": "🟢"}.get(row.get("priority", ""), "⚪")
            status_badge = "🔵" if row.get("status") == "進行中" else "⬜"
            col_check, col_text, col_action = st.columns([0.5, 8, 1.5])
            with col_text:
                st.markdown(
                    f"{status_badge} {priority_badge} **{row['title']}**"
                    f"　期限: {row.get('due_date', '未設定')}　カテゴリ: {row.get('category', '-')}"
                )
            with col_action:
                if st.button("✅ 完了", key=f"done_{idx}"):
                    todos_df.loc[idx, "status"] = "完了"
                    todos_df.to_csv(TODO_CSV, index=False, encoding="utf-8")
                    st.rerun()
    else:
        st.success("✨ 未完了のタスクはありません！")

with tab_all:
    if not todos_df.empty:
        st.dataframe(
            todos_df[["title", "due_date", "priority", "status", "category", "notes"]],
            use_container_width=True,
            column_config={
                "title": "タスク",
                "due_date": "期限",
                "priority": "優先度",
                "status": "ステータス",
                "category": "カテゴリ",
                "notes": "メモ",
            },
        )

with tab_add:
    with st.form("add_todo"):
        title = st.text_input("タスク名 *")
        col_d, col_p, col_c = st.columns(3)
        due_date = col_d.date_input("期限", value=today + datetime.timedelta(days=7))
        priority = col_p.selectbox("優先度", ["高", "中", "低"])
        category = col_c.selectbox("カテゴリ", ["タスク", "予約", "情報収集", "連絡", "その他"])
        notes = st.text_area("メモ")
        if st.form_submit_button("追加", type="primary"):
            if title:
                new_id = int(todos_df["id"].max()) + 1 if not todos_df.empty else 1
                append_row(TODO_CSV, TODO_FIELDS, {
                    "id": new_id,
                    "title": title,
                    "due_date": due_date.isoformat(),
                    "priority": priority,
                    "status": "未着手",
                    "category": category,
                    "notes": notes,
                    "created_at": today.isoformat(),
                })
                st.success(f"「{title}」を追加しました。")
                st.rerun()
            else:
                st.error("タスク名を入力してください。")

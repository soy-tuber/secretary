"""AIアシスタント - メール返信案作成・タスク提案."""

import datetime

import pandas as pd
import streamlit as st

from lib.csv_store import ensure_csv, load_df
from lib.gemini import ask_text

st.set_page_config(page_title="AIアシスタント", page_icon="🤖", layout="wide")
st.title("🤖 AIアシスタント")

st.markdown("AIを活用して秘書業務を効率化します。")

# --- データ読み込み（コンテキスト用） ---
TODO_CSV = "data/todos.csv"
TODO_FIELDS = ["id", "title", "due_date", "priority", "status", "category", "notes", "created_at"]
CONTACTS_CSV = "data/contacts.csv"
CONTACTS_FIELDS = [
    "id", "name", "organization", "department", "position",
    "email", "phone", "notes", "created_at", "updated_at",
]
MEETINGS_CSV = "data/meetings.csv"
MEETINGS_FIELDS = ["id", "date", "contact_name", "location", "summary", "action_items", "created_at"]

ensure_csv(TODO_CSV, TODO_FIELDS)
ensure_csv(CONTACTS_CSV, CONTACTS_FIELDS)
ensure_csv(MEETINGS_CSV, MEETINGS_FIELDS)

todos_df = load_df(TODO_CSV, TODO_FIELDS)
contacts_df = load_df(CONTACTS_CSV, CONTACTS_FIELDS)
meetings_df = load_df(MEETINGS_CSV, MEETINGS_FIELDS)

today = datetime.date.today()

# ========== 機能選択 ==========
tab_email, tab_suggest, tab_free = st.tabs(["✉️ メール返信案", "💡 タスク提案", "💬 自由質問"])

# ========== メール返信案 ==========
with tab_email:
    st.subheader("✉️ メール返信案の作成")
    st.markdown("受信メールを貼り付けると、返信案を生成します。")

    with st.form("email_form"):
        sender = st.text_input("差出人", placeholder="例: 山田太郎（ABC株式会社）")
        email_body = st.text_area("受信メールの内容 *", height=200, placeholder="メールの本文を貼り付けてください...")
        tone = st.selectbox("トーン", ["丁寧（ビジネス標準）", "フォーマル（役員向け）", "カジュアル（社内向け）"])
        extra_instructions = st.text_input("追加指示（任意）", placeholder="例: 次回の会議は来週水曜で提案して")

        if st.form_submit_button("返信案を生成", type="primary"):
            if email_body:
                # 連絡先から差出人情報を検索
                context = ""
                if sender and not contacts_df.empty:
                    match = contacts_df[
                        contacts_df["name"].astype(str).str.contains(sender.split("（")[0].split("(")[0].strip(), na=False)
                    ]
                    if not match.empty:
                        person = match.iloc[0]
                        context += (
                            f"\n差出人情報: {person.get('name', '')}、"
                            f"{person.get('organization', '')} {person.get('department', '')} {person.get('position', '')}。"
                            f"メモ: {person.get('notes', '')}"
                        )

                prompt = f"""あなたは社長の秘書です。以下の受信メールに対する返信案を作成してください。

差出人: {sender}
{context}

受信メールの内容:
{email_body}

トーン: {tone}
{f'追加指示: {extra_instructions}' if extra_instructions else ''}

丁寧で適切なビジネスメールの返信案を日本語で作成してください。
件名と本文を分けて出力してください。"""

                with st.spinner("返信案を生成中..."):
                    reply = ask_text(prompt)
                st.markdown("### 📧 返信案")
                st.markdown(reply)
            else:
                st.error("メール内容を入力してください。")

# ========== タスク提案 ==========
with tab_suggest:
    st.subheader("💡 タスク提案")
    st.markdown("現在のタスクと面談記録をもとに、次にやるべきことをAIが提案します。")

    if st.button("タスク提案を生成", type="primary"):
        # コンテキスト構築
        todo_context = ""
        if not todos_df.empty:
            active = todos_df[todos_df["status"].isin(["未着手", "進行中"])]
            if not active.empty:
                todo_context = "現在のタスク一覧:\n"
                for _, row in active.iterrows():
                    todo_context += f"- {row['title']}（期限: {row.get('due_date', '未設定')}、優先度: {row.get('priority', '-')}、ステータス: {row['status']}）\n"

        meeting_context = ""
        if not meetings_df.empty:
            recent = meetings_df.sort_values("date", ascending=False).head(5)
            meeting_context = "\n最近の面談記録:\n"
            for _, row in recent.iterrows():
                meeting_context += f"- {row['date']} {row['contact_name']}: {row.get('summary', '')}。アクション: {row.get('action_items', 'なし')}\n"

        prompt = f"""あなたは社長の秘書業務をサポートするAIです。
以下の情報をもとに、今日（{today}）やるべきタスクや注意点を提案してください。

{todo_context}
{meeting_context}

以下の観点で提案してください：
1. 期限が近い・超過しているタスクへの対応
2. 面談記録のアクションアイテムのフォローアップ
3. 今日やるべき優先事項
4. 見落としがちな事項

簡潔に箇条書きで回答してください。"""

        with st.spinner("提案を生成中..."):
            suggestions = ask_text(prompt)
        st.markdown("### 💡 AIからの提案")
        st.markdown(suggestions)

# ========== 自由質問 ==========
with tab_free:
    st.subheader("💬 自由質問")
    st.markdown("秘書業務に関する質問をAIに聞けます。")

    with st.form("free_form"):
        question = st.text_area("質問内容 *", height=150, placeholder="例: 社長のスケジュール調整で気をつけるべきポイントは？")

        if st.form_submit_button("質問する", type="primary"):
            if question:
                prompt = f"""あなたは経験豊富な秘書業務のエキスパートです。
以下の質問に丁寧かつ実用的に回答してください。

質問: {question}

具体的なアドバイスや事例を交えて回答してください。"""

                with st.spinner("回答を生成中..."):
                    answer = ask_text(prompt)
                st.markdown("### 💬 回答")
                st.markdown(answer)
            else:
                st.error("質問を入力してください。")

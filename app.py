"""秘書ダッシュボード - 全体概要・To-Do・アラート + 秘書チャット."""

import datetime
import json

import pandas as pd
import streamlit as st

from lib.csv_store import append_row, ensure_csv, load_df
from lib.gemini import chat_secretary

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
MEETINGS_CSV = "data/meetings.csv"
MEETINGS_FIELDS = ["id", "date", "contact_name", "location", "summary", "action_items", "created_at"]
INVOICE_CSV = "data/invoice.csv"
INVOICE_FIELDS = ["請求日", "支払期限", "会社名", "件名", "報酬(税抜)", "実費"]
RECEIPT_CSV = "data/receipt.csv"
RECEIPT_FIELDS = [
    "store_name", "recipient_name", "receipt_date", "subject",
    "amount_excluding_tax", "tax_amount", "amount_including_tax",
    "payment_method", "notes",
]
NIPPO_CSV = "data/nippo.csv"
NIPPO_FIELDS = ["date", "tasks_completed", "tasks_pending", "issues"]
MEALS_CSV = "data/meals.csv"
MEALS_FIELDS = ["date", "input_type", "description", "advice"]

today = datetime.date.today()

# --- データ読み込み ---
ensure_csv(TODO_CSV, TODO_FIELDS)
ensure_csv(SCHEDULE_CSV, SCHEDULE_FIELDS)
ensure_csv(CONTACTS_CSV, CONTACTS_FIELDS)
ensure_csv(MEETINGS_CSV, MEETINGS_FIELDS)
ensure_csv(INVOICE_CSV, INVOICE_FIELDS)
ensure_csv(RECEIPT_CSV, RECEIPT_FIELDS)
ensure_csv(NIPPO_CSV, NIPPO_FIELDS)
ensure_csv(MEALS_CSV, MEALS_FIELDS)

todos_df = load_df(TODO_CSV, TODO_FIELDS)
slots_df = load_df(SCHEDULE_CSV, SCHEDULE_FIELDS)
contacts_df = load_df(CONTACTS_CSV, CONTACTS_FIELDS)
meetings_df = load_df(MEETINGS_CSV, MEETINGS_FIELDS)
invoice_df = load_df(INVOICE_CSV, INVOICE_FIELDS)
receipt_df = load_df(RECEIPT_CSV, RECEIPT_FIELDS)
nippo_df = load_df(NIPPO_CSV, NIPPO_FIELDS)
meals_df = load_df(MEALS_CSV, MEALS_FIELDS)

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

# 今月の請求・レシート集計
this_month = today.strftime("%Y-%m")
month_invoice_total = 0
if not invoice_df.empty:
    invoice_df["報酬(税抜)"] = pd.to_numeric(invoice_df["報酬(税抜)"], errors="coerce").fillna(0)
    invoice_df["実費"] = pd.to_numeric(invoice_df["実費"], errors="coerce").fillna(0)
    month_invoices = invoice_df[invoice_df["請求日"].astype(str).str.startswith(this_month)]
    month_invoice_total = int((month_invoices["報酬(税抜)"] + month_invoices["実費"]).sum()) if not month_invoices.empty else 0

month_receipt_total = 0
if not receipt_df.empty:
    receipt_df["amount_including_tax"] = pd.to_numeric(receipt_df["amount_including_tax"], errors="coerce").fillna(0)
    month_receipts = receipt_df[receipt_df["receipt_date"].astype(str).str.startswith(this_month)]
    month_receipt_total = int(month_receipts["amount_including_tax"].sum()) if not month_receipts.empty else 0

col1.metric("📝 未完了タスク", len(pending_todos))
col2.metric("⚠️ 期限超過", len(overdue_todos))
col3.metric("🔄 調整中の日程", len(adjusting_slots))
col4.metric("👥 登録済み連絡先", len(contacts_df))

# 2段目のメトリクス
col5, col6, col7, col8 = st.columns(4)
col5.metric("💰 今月の請求", f"¥{month_invoice_total:,}")
col6.metric("🧾 今月の経費", f"¥{month_receipt_total:,}")
col7.metric("📋 日報件数", len(nippo_df))
col8.metric("📝 面談記録", len(meetings_df))

# ========== アラート ==========
if not overdue_todos.empty:
    st.warning("⚠️ **期限超過のタスクがあります！**")
    for _, row in overdue_todos.iterrows():
        st.markdown(f"- **{row['title']}** （期限: {row['due_date']}、優先度: {row['priority']}）")

if not adjusting_slots.empty:
    st.info("🔄 **日程調整中の候補があります**")
    for _, row in adjusting_slots.iterrows():
        st.markdown(f"- {row['date']} {row['start_time']}〜{row['end_time']}：{row['proposed_to']}さんへ提示中（{row['subject']}）")

# 直近の面談で未対応アクションアイテムがあれば表示
if not meetings_df.empty:
    recent_meetings = meetings_df[meetings_df["action_items"].astype(str).str.strip().ne("")]
    if not recent_meetings.empty:
        recent_meetings = recent_meetings.sort_values("date", ascending=False).head(3)
        st.info("📝 **直近の面談アクションアイテム**")
        for _, row in recent_meetings.iterrows():
            st.markdown(f"- {row['date']} {row['contact_name']}：{row['action_items']}")

# 今日の日報が未提出なら通知
if not nippo_df.empty:
    today_nippo = nippo_df[nippo_df["date"].astype(str) == today.isoformat()]
    if today_nippo.empty:
        st.warning("📋 **今日の日報がまだ提出されていません**")
else:
    st.warning("📋 **今日の日報がまだ提出されていません**")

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
            width="stretch",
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

# ========== 面談記録 ==========
st.divider()
st.subheader("📝 直近の面談記録")
if not meetings_df.empty:
    recent = meetings_df.sort_values("date", ascending=False).head(5)
    for _, row in recent.iterrows():
        with st.expander(f"{row['date']}　{row['contact_name']}　@{row.get('location', '-')}"):
            st.markdown(f"**概要:** {row.get('summary', '-')}")
            st.markdown(f"**アクションアイテム:** {row.get('action_items', '-')}")
else:
    st.info("面談記録はまだありません。")

# ========== 経理サマリー ==========
st.divider()
st.subheader("💰 経理サマリー（今月）")
col_inv, col_rcpt = st.columns(2)

with col_inv:
    st.markdown("**請求書**")
    if not invoice_df.empty:
        month_inv = invoice_df[invoice_df["請求日"].astype(str).str.startswith(this_month)]
        if not month_inv.empty:
            for _, row in month_inv.iterrows():
                amt = int(row.get("報酬(税抜)", 0))
                st.markdown(f"- {row['会社名']}：{row['件名']}　¥{amt:,}")
        else:
            st.caption("今月の請求書はありません。")
    else:
        st.caption("請求データはまだありません。")

with col_rcpt:
    st.markdown("**レシート・経費**")
    if not receipt_df.empty:
        month_rcp = receipt_df[receipt_df["receipt_date"].astype(str).str.startswith(this_month)]
        if not month_rcp.empty:
            for _, row in month_rcp.iterrows():
                amt = int(row.get("amount_including_tax", 0))
                st.markdown(f"- {row['store_name']}：{row['subject']}　¥{amt:,}")
        else:
            st.caption("今月のレシートはありません。")
    else:
        st.caption("レシートデータはまだありません。")

# ========== 日報・食事 ==========
st.divider()
col_nippo, col_meals = st.columns(2)

with col_nippo:
    st.subheader("📋 直近の日報")
    if not nippo_df.empty:
        nippo_sorted = nippo_df.copy()
        nippo_sorted["date"] = pd.to_datetime(nippo_sorted["date"], errors="coerce")
        nippo_sorted = nippo_sorted.dropna(subset=["date"]).sort_values("date", ascending=False).head(3)
        for _, row in nippo_sorted.iterrows():
            with st.expander(str(row["date"].date())):
                st.markdown(f"**完了:** {row.get('tasks_completed', '-')}")
                st.markdown(f"**未完了:** {row.get('tasks_pending', '-')}")
                st.markdown(f"**課題:** {row.get('issues', '-')}")
    else:
        st.info("日報はまだありません。")

with col_meals:
    st.subheader("🍽️ 直近の食事")
    if not meals_df.empty:
        meals_sorted = meals_df.copy()
        meals_sorted["date"] = pd.to_datetime(meals_sorted["date"], errors="coerce")
        meals_sorted = meals_sorted.dropna(subset=["date"]).sort_values("date", ascending=False).head(3)
        for _, row in meals_sorted.iterrows():
            st.markdown(f"- **{row['date'].date()}** {row.get('description', '-')}")
    else:
        st.info("食事記録はまだありません。")

# ========== 秘書チャット ==========
st.divider()
st.subheader("🤖 秘書チャット")
st.caption("テキストでもファイルでも何でも投げてください。対話で仕分け・登録します。")

# ファイルアップロード
uploaded_files = st.file_uploader(
    "ファイルを添付（任意）",
    accept_multiple_files=True,
    type=["png", "jpg", "jpeg", "gif", "webp", "pdf", "csv", "txt", "md", "xlsx", "xls"],
    key="chat_files",
    label_visibility="collapsed",
)
if uploaded_files:
    cols = st.columns(min(len(uploaded_files), 4))
    for i, f in enumerate(uploaded_files):
        with cols[i % 4]:
            if f.type and f.type.startswith("image/"):
                st.image(f, caption=f.name, width="stretch")
            else:
                st.caption(f"📄 {f.name} ({f.size / 1024:.1f} KB)")

CSV_DEFS = {
    "todos": {"path": TODO_CSV, "fields": TODO_FIELDS, "label": "タスク"},
    "contacts": {"path": CONTACTS_CSV, "fields": CONTACTS_FIELDS, "label": "連絡先"},
    "schedule_slots": {"path": SCHEDULE_CSV, "fields": SCHEDULE_FIELDS, "label": "日程"},
    "meetings": {"path": MEETINGS_CSV, "fields": MEETINGS_FIELDS, "label": "面談記録"},
    "invoice": {"path": INVOICE_CSV, "fields": INVOICE_FIELDS, "label": "請求書"},
    "receipt": {"path": RECEIPT_CSV, "fields": RECEIPT_FIELDS, "label": "レシート"},
    "nippo": {"path": NIPPO_CSV, "fields": NIPPO_FIELDS, "label": "日報"},
    "meals": {"path": MEALS_CSV, "fields": MEALS_FIELDS, "label": "食事"},
}


def _csv_context() -> str:
    parts = []
    for key, conf in CSV_DEFS.items():
        df = load_df(conf["path"], conf["fields"])
        if df.empty:
            parts.append(f"【{conf['label']}】データなし")
        else:
            parts.append(f"【{conf['label']}】{len(df)}件")
            parts.append(df.to_string(index=False, max_rows=50))
    return "\n\n".join(parts)


def _system_prompt(csv_ctx: str) -> str:
    return f"""\
あなたは社長の専属秘書「アシスタント」です。
丁寧かつ的確に、秘書業務全般をサポートしてください。

## あなたの役割
- 予定調整: 空きスロットを把握し、候補日時を提案する
- タスク管理: 状況を把握し、優先順位のアドバイスや期限アラートを出す
- メール返信案: ビジネスメールの返信文を作成する
- 請求書作成: 対話的にヒアリングして請求データをまとめる
- 人脈管理: 連絡先情報の検索・整理
- 日報: その日の業務をまとめる
- 全般的な秘書業務の相談に回答する

## データ登録機能
ユーザーとの会話の中でデータ登録が必要と判断した場合、通常の返答に加えて、
メッセージ末尾に以下のJSON形式のブロックを付けてください。
複数件あれば配列に複数入れてください。
登録不要な通常の会話では付けないでください。

```csv_register
[{{"category": "カテゴリ名", "data": {{カラムに対応するデータ}}, "summary": "登録内容の説明"}}]
```

カテゴリとカラム:
- todos: title, due_date(YYYY-MM-DD), priority(高/中/低), status(未着手), category(タスク/予約/情報収集/連絡/その他), notes
- contacts: name, organization, department, position, email, phone, notes
- schedule_slots: date(YYYY-MM-DD), start_time(HH:MM), end_time(HH:MM), status(空き/調整中/確定), proposed_to, subject, notes
- meetings: date(YYYY-MM-DD), contact_name, location, summary, action_items
- invoice: 請求日(YYYY-MM-DD), 支払期限(YYYY-MM-DD), 会社名, 件名, 報酬(税抜)(数値), 実費(数値)
- receipt: store_name, recipient_name, receipt_date(YYYY-MM-DD), subject, amount_excluding_tax, tax_amount, amount_including_tax, payment_method, notes
- nippo: date(YYYY-MM-DD), tasks_completed, tasks_pending, issues
- meals: date(YYYY-MM-DD), input_type(text), description

## ルール
- 日付の相対表現は今日 {today.isoformat()} を基準に絶対日付に変換すること
- 登録前に必ず内容を確認してもらうこと（「〜で登録してよろしいですか？」）
- ユーザーが承認したら csv_register ブロックを付けて返答すること
- データの検索を求められたら、下記の現在のデータから回答すること
- 簡潔に、しかし必要な情報は漏らさず回答すること

## 現在のデータ
{csv_ctx}
"""


def _parse_register(text: str):
    import re
    match = re.search(r"```csv_register\s*\n(.*?)\n```", text, re.DOTALL)
    if not match:
        return text, []
    display = text[:match.start()].rstrip() + text[match.end():]
    try:
        items = json.loads(match.group(1))
        return display.strip(), items if isinstance(items, list) else [items]
    except json.JSONDecodeError:
        return text, []


def _save_item(cat: str, data: dict) -> bool:
    conf = CSV_DEFS.get(cat)
    if not conf:
        return False
    ensure_csv(conf["path"], conf["fields"])
    df = load_df(conf["path"], conf["fields"])
    row = {}
    if "id" in conf["fields"]:
        row["id"] = int(df["id"].max()) + 1 if not df.empty and df["id"].notna().any() else 1
    if "created_at" in conf["fields"]:
        row["created_at"] = today.isoformat()
    if "updated_at" in conf["fields"]:
        row["updated_at"] = today.isoformat()
    for field in conf["fields"]:
        if field not in row:
            row[field] = data.get(field, "")
    append_row(conf["path"], conf["fields"], row)
    return True


# セッション初期化
if "chat_messages" not in st.session_state:
    st.session_state.chat_messages = []
if "pending_items" not in st.session_state:
    st.session_state.pending_items = []

# 会話履歴表示
for msg in st.session_state.chat_messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["display"])

# 登録待ちデータ
if st.session_state.pending_items:
    st.markdown("#### 📦 登録待ち")
    for i, item in enumerate(st.session_state.pending_items):
        cat = item.get("category", "")
        conf = CSV_DEFS.get(cat, {})
        summary = item.get("summary", "")
        col_t, col_y, col_n = st.columns([6, 1, 1])
        with col_t:
            st.markdown(f"**{conf.get('label', cat)}**: {summary}")
        with col_y:
            if st.button("✅ 登録", key=f"reg_{i}"):
                if _save_item(cat, item["data"]):
                    st.session_state.pending_items.pop(i)
                    st.session_state.chat_messages.append({
                        "role": "assistant",
                        "content": f"登録しました: {summary}",
                        "display": f"✅ **{conf.get('label', cat)}**に登録しました: {summary}",
                    })
                    st.rerun()
        with col_n:
            if st.button("❌", key=f"cancel_{i}"):
                st.session_state.pending_items.pop(i)
                st.rerun()

# チャット入力
if prompt := st.chat_input("何でもお聞きください（予定確認、メール返信、ファイル仕分け…）"):
    # ファイルがあればテキストに埋め込み
    full_prompt = prompt
    file_names = []
    if uploaded_files:
        for f in uploaded_files:
            f.seek(0)
            data = f.read()
            mime = f.type or "application/octet-stream"
            file_names.append(f.name)
            if mime.startswith("text/") or mime in ("application/csv", "text/csv"):
                try:
                    full_prompt += f"\n\n--- {f.name} の内容 ---\n{data.decode('utf-8')}"
                except UnicodeDecodeError:
                    full_prompt += f"\n\n[添付ファイル: {f.name} (バイナリ)]"
            else:
                full_prompt += f"\n\n[添付ファイル: {f.name} ({mime})]"

    display_prompt = prompt
    if file_names:
        display_prompt += f"\n\n📎 {', '.join(file_names)}"

    st.session_state.chat_messages.append({"role": "user", "content": full_prompt, "display": display_prompt})
    with st.chat_message("user"):
        st.markdown(display_prompt)

    with st.chat_message("assistant"):
        with st.spinner("考え中..."):
            csv_ctx = _csv_context()
            sys_prompt = _system_prompt(csv_ctx)
            api_msgs = [{"role": m["role"], "content": m["content"]} for m in st.session_state.chat_messages]
            response = chat_secretary(api_msgs, sys_prompt)

        display_text, register_items = _parse_register(response)
        st.markdown(display_text)

        if register_items:
            st.session_state.pending_items.extend(register_items)

    st.session_state.chat_messages.append({"role": "assistant", "content": response, "display": display_text})

    if register_items:
        st.rerun()

# サイドバーに会話クリアボタン
with st.sidebar:
    if st.button("🗑️ チャットをクリア"):
        st.session_state.chat_messages = []
        st.session_state.pending_items = []
        st.rerun()

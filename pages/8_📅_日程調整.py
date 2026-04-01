"""日程調整 - 空き時間の在庫管理・候補日のダブルブッキング防止."""

import datetime

import pandas as pd
import streamlit as st

from lib.csv_store import append_row, ensure_csv, load_df

st.set_page_config(page_title="日程調整", page_icon="📅", layout="wide")
st.title("📅 日程調整")

# --- 定数 ---
CSV_PATH = "data/schedule_slots.csv"
FIELDS = [
    "id", "date", "start_time", "end_time", "status",
    "proposed_to", "subject", "notes", "created_at", "updated_at",
]

STATUS_COLORS = {
    "空き": "🟢",
    "調整中": "🟡",
    "確定": "🔴",
    "終了": "⚫",
}

STATUS_OPTIONS = list(STATUS_COLORS.keys())

ensure_csv(CSV_PATH, FIELDS)
df = load_df(CSV_PATH, FIELDS)
today = datetime.date.today()

# ========== カレンダービュー（週間） ==========
st.subheader("📆 週間スロット一覧")

col_nav1, col_nav2, col_nav3 = st.columns([1, 3, 1])
if "week_offset" not in st.session_state:
    st.session_state.week_offset = 0

with col_nav1:
    if st.button("◀ 前週"):
        st.session_state.week_offset -= 1
        st.rerun()
with col_nav3:
    if st.button("翌週 ▶"):
        st.session_state.week_offset += 1
        st.rerun()

week_start = today - datetime.timedelta(days=today.weekday()) + datetime.timedelta(weeks=st.session_state.week_offset)
week_dates = [week_start + datetime.timedelta(days=i) for i in range(7)]

with col_nav2:
    st.markdown(f"**{week_start.strftime('%Y/%m/%d')} 〜 {week_dates[-1].strftime('%Y/%m/%d')}**")

# 日ごとにスロットを表示
day_names = ["月", "火", "水", "木", "金", "土", "日"]
day_cols = st.columns(7)

for i, (d, col) in enumerate(zip(week_dates, day_cols)):
    with col:
        is_today = d == today
        header = f"**{'📍' if is_today else ''}{day_names[i]} {d.day}日**"
        st.markdown(header)

        day_slots = pd.DataFrame()
        if not df.empty and "date" in df.columns:
            day_slots = df[df["date"] == d.isoformat()]

        if not day_slots.empty:
            for idx, slot in day_slots.iterrows():
                color = STATUS_COLORS.get(slot.get("status", ""), "⚪")
                label = f"{color} {slot['start_time']}–{slot['end_time']}"
                if slot.get("status") == "調整中":
                    label += f"\n→{slot.get('proposed_to', '')}"
                elif slot.get("status") == "確定":
                    label += f"\n✓{slot.get('subject', '')}"
                st.caption(label)
        else:
            st.caption("—")

# ========== 調整中の案件一覧 ==========
st.divider()
st.subheader("🔄 調整中の案件")

if not df.empty:
    adjusting = df[df["status"] == "調整中"]
    if not adjusting.empty:
        # proposed_to ごとにグループ化
        for person, group in adjusting.groupby("proposed_to"):
            with st.expander(f"👤 **{person}** — {len(group)}件の候補を提示中"):
                for idx, row in group.iterrows():
                    col_info, col_action = st.columns([6, 2])
                    with col_info:
                        st.markdown(
                            f"📅 {row['date']} {row['start_time']}〜{row['end_time']}"
                            f"　件名: {row.get('subject', '-')}"
                        )
                    with col_action:
                        if st.button("✅ 確定", key=f"confirm_{idx}"):
                            df.loc[idx, "status"] = "確定"
                            df.loc[idx, "updated_at"] = today.isoformat()
                            # 同じ人の他の候補を「空き」に戻す
                            same_person = df[
                                (df["proposed_to"] == person) &
                                (df.index != idx) &
                                (df["status"] == "調整中")
                            ]
                            for other_idx in same_person.index:
                                df.loc[other_idx, "status"] = "空き"
                                df.loc[other_idx, "proposed_to"] = ""
                                df.loc[other_idx, "subject"] = ""
                                df.loc[other_idx, "updated_at"] = today.isoformat()
                            df.to_csv(CSV_PATH, index=False, encoding="utf-8")
                            st.success(f"{row['date']} {row['start_time']} で確定しました。他の候補は空きに戻しました。")
                            st.rerun()
    else:
        st.success("現在調整中の案件はありません。")
else:
    st.info("スロットが登録されていません。")

# ========== スロット管理 ==========
st.divider()
st.subheader("⚙️ スロット管理")

tab_add, tab_propose, tab_all = st.tabs(["➕ スロット追加", "📨 候補日を提示", "📋 全スロット一覧"])

with tab_add:
    st.markdown("空き時間のスロットを登録します。")
    with st.form("add_slot"):
        col1, col2, col3 = st.columns(3)
        slot_date = col1.date_input("日付", value=today + datetime.timedelta(days=1))
        start_time = col2.time_input("開始時刻", value=datetime.time(10, 0))
        end_time = col3.time_input("終了時刻", value=datetime.time(11, 0))
        slot_notes = st.text_input("メモ（任意）")

        if st.form_submit_button("スロットを追加", type="primary"):
            new_id = int(df["id"].max()) + 1 if not df.empty and not pd.isna(df["id"].max()) else 1
            append_row(CSV_PATH, FIELDS, {
                "id": new_id,
                "date": slot_date.isoformat(),
                "start_time": start_time.strftime("%H:%M"),
                "end_time": end_time.strftime("%H:%M"),
                "status": "空き",
                "proposed_to": "",
                "subject": "",
                "notes": slot_notes,
                "created_at": today.isoformat(),
                "updated_at": today.isoformat(),
            })
            st.success(f"{slot_date} {start_time.strftime('%H:%M')}〜{end_time.strftime('%H:%M')} のスロットを追加しました。")
            st.rerun()

with tab_propose:
    st.markdown("空きスロットから候補日を選んで相手に提示します。")

    available = df[df["status"] == "空き"] if not df.empty else pd.DataFrame()
    if not available.empty:
        with st.form("propose_slots"):
            proposed_to = st.text_input("提示先（相手の名前） *")
            subject = st.text_input("件名", placeholder="例: 定例ミーティング")

            st.markdown("**候補日を選択してください：**")
            selected_indices = []
            for idx, row in available.iterrows():
                label = f"{row['date']} {row['start_time']}〜{row['end_time']}"
                if row.get("notes"):
                    label += f" ({row['notes']})"
                if st.checkbox(label, key=f"sel_{idx}"):
                    selected_indices.append(idx)

            if st.form_submit_button("候補日を提示（仮押さえ）", type="primary"):
                if proposed_to and selected_indices:
                    for idx in selected_indices:
                        df.loc[idx, "status"] = "調整中"
                        df.loc[idx, "proposed_to"] = proposed_to
                        df.loc[idx, "subject"] = subject
                        df.loc[idx, "updated_at"] = today.isoformat()
                    df.to_csv(CSV_PATH, index=False, encoding="utf-8")
                    st.success(
                        f"{proposed_to}さんに{len(selected_indices)}件の候補日を提示しました。"
                        "スロットは「調整中」にマークされました。"
                    )
                    st.rerun()
                else:
                    st.error("提示先と候補日を選択してください。")
    else:
        st.warning("空きスロットがありません。まずスロットを追加してください。")

with tab_all:
    if not df.empty:
        display_df = df.copy()
        display_df["ステータス"] = display_df["status"].map(lambda s: f"{STATUS_COLORS.get(s, '')} {s}")
        st.dataframe(
            display_df[["date", "start_time", "end_time", "ステータス", "proposed_to", "subject", "notes"]],
            use_container_width=True,
            column_config={
                "date": "日付",
                "start_time": "開始",
                "end_time": "終了",
                "ステータス": "ステータス",
                "proposed_to": "提示先",
                "subject": "件名",
                "notes": "メモ",
            },
        )
    else:
        st.info("スロットが登録されていません。")

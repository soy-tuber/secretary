"""人脈データベース - 連絡先・役職・昇格情報を一元管理."""

import datetime

import pandas as pd
import streamlit as st

from lib.csv_store import append_row, ensure_csv, load_df

st.set_page_config(page_title="人脈データベース", page_icon="👤", layout="wide")
st.title("👤 人脈データベース")

# --- 定数 ---
CSV_PATH = "data/contacts.csv"
FIELDS = [
    "id", "name", "organization", "department", "position",
    "email", "phone", "notes", "created_at", "updated_at",
]

ensure_csv(CSV_PATH, FIELDS)
df = load_df(CSV_PATH, FIELDS)

today = datetime.date.today().isoformat()

# ========== 検索・フィルタ ==========
st.subheader("🔍 検索")
search = st.text_input("名前・組織名・メモで検索", placeholder="例: 山田、ABC")

filtered = df
if search:
    mask = pd.Series(False, index=df.index)
    for col in ["name", "organization", "department", "position", "notes"]:
        if col in df.columns:
            mask |= df[col].astype(str).str.contains(search, case=False, na=False)
    filtered = df[mask]

# ========== 一覧表示 ==========
st.subheader(f"📋 連絡先一覧（{len(filtered)}件）")

if not filtered.empty:
    for idx, row in filtered.iterrows():
        with st.expander(f"**{row['name']}** — {row.get('organization', '')} {row.get('position', '')}"):
            col1, col2 = st.columns(2)
            col1.markdown(f"**組織:** {row.get('organization', '-')}")
            col1.markdown(f"**部署:** {row.get('department', '-')}")
            col1.markdown(f"**役職:** {row.get('position', '-')}")
            col2.markdown(f"**Email:** {row.get('email', '-')}")
            col2.markdown(f"**電話:** {row.get('phone', '-')}")
            st.markdown(f"**メモ:** {row.get('notes', '-')}")
            st.caption(f"登録日: {row.get('created_at', '-')} / 更新日: {row.get('updated_at', '-')}")

            # インライン編集
            with st.form(f"edit_{idx}"):
                st.markdown("##### ✏️ 編集")
                ec1, ec2 = st.columns(2)
                new_org = ec1.text_input("組織", value=row.get("organization", ""), key=f"org_{idx}")
                new_dept = ec1.text_input("部署", value=row.get("department", ""), key=f"dept_{idx}")
                new_pos = ec1.text_input("役職", value=row.get("position", ""), key=f"pos_{idx}")
                new_email = ec2.text_input("Email", value=row.get("email", ""), key=f"email_{idx}")
                new_phone = ec2.text_input("電話", value=row.get("phone", ""), key=f"phone_{idx}")
                new_notes = st.text_area("メモ", value=row.get("notes", ""), key=f"notes_{idx}")
                if st.form_submit_button("保存"):
                    df.loc[idx, "organization"] = new_org
                    df.loc[idx, "department"] = new_dept
                    df.loc[idx, "position"] = new_pos
                    df.loc[idx, "email"] = new_email
                    df.loc[idx, "phone"] = new_phone
                    df.loc[idx, "notes"] = new_notes
                    df.loc[idx, "updated_at"] = today
                    df.to_csv(CSV_PATH, index=False, encoding="utf-8")
                    st.success("更新しました。")
                    st.rerun()
else:
    st.info("該当する連絡先がありません。")

# ========== 新規追加 ==========
st.divider()
st.subheader("➕ 新規連絡先を追加")

with st.form("add_contact"):
    ac1, ac2 = st.columns(2)
    name = ac1.text_input("名前 *")
    org = ac1.text_input("組織名")
    dept = ac1.text_input("部署")
    pos = ac1.text_input("役職")
    email = ac2.text_input("Email")
    phone = ac2.text_input("電話番号")
    notes = st.text_area("メモ（昇格情報・経歴など）")
    if st.form_submit_button("追加", type="primary"):
        if name:
            new_id = int(df["id"].max()) + 1 if not df.empty else 1
            append_row(CSV_PATH, FIELDS, {
                "id": new_id,
                "name": name,
                "organization": org,
                "department": dept,
                "position": pos,
                "email": email,
                "phone": phone,
                "notes": notes,
                "created_at": today,
                "updated_at": today,
            })
            st.success(f"「{name}」を追加しました。")
            st.rerun()
        else:
            st.error("名前を入力してください。")

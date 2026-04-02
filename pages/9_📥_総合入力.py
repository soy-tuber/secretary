"""総合入力 - テキスト＋ファイルをまとめてAIに投げるマルチモーダル入力画面."""

import streamlit as st

from lib.gemini import ask_lite

st.set_page_config(page_title="総合入力", page_icon="📥", layout="wide")
st.title("📥 総合入力")
st.caption("テキストやファイルをまとめてAI（Gemini Flash Lite）に送信できます。")

# ========== 入力エリア ==========
prompt_text = st.text_area(
    "何でも入力してください",
    height=260,
    placeholder=(
        "例:\n"
        "・このメールの要点を箇条書きにして\n"
        "・添付の名刺を読み取って連絡先情報を整理して\n"
        "・この議事録からアクションアイテムを抽出して\n"
        "・添付画像の表をCSV形式に変換して"
    ),
)

uploaded_files = st.file_uploader(
    "ファイルをドラッグ＆ドロップ、または選択",
    accept_multiple_files=True,
    type=["png", "jpg", "jpeg", "gif", "webp", "pdf", "csv", "txt", "md"],
    help="画像・PDF・テキストファイルなどを複数まとめてアップロードできます",
)

# アップロードされたファイルのプレビュー
if uploaded_files:
    st.markdown(f"**{len(uploaded_files)}件のファイルが添付されています:**")
    cols = st.columns(min(len(uploaded_files), 4))
    for i, f in enumerate(uploaded_files):
        with cols[i % 4]:
            if f.type and f.type.startswith("image/"):
                st.image(f, caption=f.name, use_container_width=True)
            else:
                st.markdown(f"📄 **{f.name}**")
                st.caption(f"{f.type or '不明'} — {f.size / 1024:.1f} KB")

# ========== 送信 ==========
if st.button("送信", type="primary", use_container_width=True):
    if not prompt_text and not uploaded_files:
        st.error("テキストかファイルのどちらかを入力してください。")
    else:
        # ファイルを (bytes, mime_type) のリストに変換
        file_parts: list[tuple[bytes, str]] = []
        for f in uploaded_files:
            data = f.read()
            mime = f.type or "application/octet-stream"
            # テキスト系ファイルはプロンプトに直接埋め込む
            if mime.startswith("text/") or mime in ("application/csv", "text/csv"):
                try:
                    text_content = data.decode("utf-8")
                    prompt_text_extra = f"\n\n--- {f.name} の内容 ---\n{text_content}"
                    prompt_text  # noqa: keep reference
                except UnicodeDecodeError:
                    file_parts.append((data, mime))
            else:
                file_parts.append((data, mime))

        # テキストファイルの内容をプロンプトに追加
        full_prompt = prompt_text or ""
        for f in uploaded_files:
            if f.type and (f.type.startswith("text/") or f.type in ("application/csv", "text/csv")):
                f.seek(0)
                try:
                    text_content = f.read().decode("utf-8")
                    full_prompt += f"\n\n--- {f.name} の内容 ---\n{text_content}"
                except UnicodeDecodeError:
                    pass

        if not full_prompt.strip() and not file_parts:
            st.error("送信する内容がありません。")
        else:
            with st.spinner("AIが処理中..."):
                result = ask_lite(full_prompt, files=file_parts if file_parts else None)

            st.divider()
            st.subheader("💬 AIの回答")
            st.markdown(result)

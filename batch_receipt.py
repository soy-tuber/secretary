"""レシート一括読取CLI: 複数ファイルをThreadPoolExecutorで同時処理 → CSV蓄積."""

import argparse
import csv
import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from google import genai
from google.genai import types

APP_ROOT = Path(__file__).resolve().parent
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
    ".pdf": "application/pdf",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
}

SUPPORTED_EXTS = set(MIME_MAP.keys())


def get_client() -> genai.Client:
    return genai.Client()


def get_model() -> str:
    return os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")


def process_one(client: genai.Client, model: str, filepath: Path) -> dict:
    """1枚のレシートを読み取り、結果dictを返す。"""
    mime = MIME_MAP[filepath.suffix.lower()]
    file_bytes = filepath.read_bytes()

    resp = client.models.generate_content(
        model=model,
        contents=[types.Part.from_bytes(data=file_bytes, mime_type=mime), PROMPT],
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            temperature=0.0,
        ),
    )
    return json.loads(resp.text)


def ensure_csv(path: str, fields: list[str]) -> None:
    if not os.path.exists(path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", newline="", encoding="utf-8") as f:
            csv.DictWriter(f, fieldnames=fields).writeheader()


def append_row(path: str, fields: list[str], row: dict) -> None:
    with open(path, "a", newline="", encoding="utf-8") as f:
        csv.DictWriter(f, fieldnames=fields).writerow(row)


def collect_files(paths: list[str]) -> list[Path]:
    """引数のパス一覧からサポート対象ファイルを収集する。ディレクトリなら中身を走査。"""
    files: list[Path] = []
    for p in paths:
        path = Path(p)
        if path.is_dir():
            for ext in SUPPORTED_EXTS:
                files.extend(path.glob(f"*{ext}"))
        elif path.is_file() and path.suffix.lower() in SUPPORTED_EXTS:
            files.append(path)
        else:
            print(f"⚠ スキップ: {p} (未対応の形式またはファイルが見つかりません)")
    return sorted(files)


def main() -> None:
    parser = argparse.ArgumentParser(description="レシート一括読取CLI")
    parser.add_argument(
        "paths", nargs="+",
        help="レシートファイル or フォルダのパス (PDF/PNG/JPG)",
    )
    parser.add_argument(
        "-w", "--workers", type=int, default=10,
        help="同時処理数 (デフォルト: 10)",
    )
    parser.add_argument(
        "-o", "--output", default=CSV_PATH,
        help=f"出力CSVパス (デフォルト: {CSV_PATH})",
    )
    args = parser.parse_args()

    files = collect_files(args.paths)
    if not files:
        print("対象ファイルが見つかりません。")
        sys.exit(1)

    print(f"対象: {len(files)} 件 / 同時処理数: {args.workers}")

    ensure_csv(args.output, FIELDS)

    client = get_client()
    model = get_model()
    ok, ng = 0, 0

    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = {
            pool.submit(process_one, client, model, f): f for f in files
        }

        for future in as_completed(futures):
            filepath = futures[future]
            try:
                data = future.result()
                row = {field: data.get(field, "") for field in FIELDS}
                append_row(args.output, FIELDS, row)
                amt = int(data.get("amount_including_tax") or 0)
                print(f"  ✓ {filepath.name}: {data.get('store_name', '?')} / ¥{amt:,}")
                ok += 1
            except Exception as e:
                print(f"  ✗ {filepath.name}: {e}")
                ng += 1

    print(f"\n完了: 成功 {ok} 件 / 失敗 {ng} 件")
    print(f"CSV: {args.output}")


if __name__ == "__main__":
    main()

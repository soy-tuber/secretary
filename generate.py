"""請求書 Markdown 生成: CSV → 個別 Markdown ファイル."""

import json
import math
import os

import pandas as pd

BASE = os.path.dirname(__file__)
CSV_PATH = os.path.join(BASE, "data", "invoice.csv")
SETTINGS_PATH = os.path.join(BASE, "config", "invoice_settings.json")
TEMPLATE_PATH = os.path.join(BASE, "config", "invoice_template.md")
OUTPUT_DIR = os.path.join(BASE, "output")


def load_settings() -> dict:
    with open(SETTINGS_PATH, encoding="utf-8") as f:
        return json.load(f)


def load_template() -> str:
    with open(TEMPLATE_PATH, encoding="utf-8") as f:
        return f.read()


def fmt(n: int) -> str:
    return f"{n:,}"


def main():
    if not os.path.exists(CSV_PATH):
        print("data/invoice.csv が見つかりません。先にアプリからデータを入力してください。")
        return

    df = pd.read_csv(CSV_PATH, encoding="utf-8")
    if df.empty:
        print("CSV にデータがありません。")
        return

    settings = load_settings()
    template = load_template()
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    tax_rate = settings["tax_rate"]
    wh_rate = settings["withholding_rate"]
    issuer = settings["issuer"]
    bank = settings["bank"]

    count = 0
    for _, row in df.iterrows():
        houshu = int(row.get("報酬(税抜)", 0) or 0)
        jitsuhi = int(row.get("実費", 0) or 0)
        tax = math.floor(houshu * tax_rate)
        wh = math.floor(houshu * wh_rate)
        total = houshu + tax + jitsuhi - wh

        md = template
        md = md.replace("{{請求日}}", str(row["請求日"]))
        md = md.replace("{{支払期限}}", str(row["支払期限"]))
        md = md.replace("{{会社名}}", str(row["会社名"]))
        md = md.replace("{{件名}}", str(row.get("件名", "")))
        md = md.replace("{{発行者名}}", issuer["name"])
        md = md.replace("{{登録番号}}", issuer["registration_number"])
        md = md.replace("{{報酬}}", fmt(houshu))
        md = md.replace("{{消費税}}", fmt(tax))
        md = md.replace("{{税率表示}}", f"{tax_rate*100:.0f}%")
        md = md.replace("{{源泉徴収}}", fmt(wh))
        md = md.replace("{{実費}}", fmt(jitsuhi))
        md = md.replace("{{合計}}", fmt(total))
        md = md.replace("{{銀行名}}", bank["bank_name"])
        md = md.replace("{{支店名}}", bank["branch_name"])
        md = md.replace("{{口座種別}}", bank["account_type"])
        md = md.replace("{{口座番号}}", bank["account_number"])
        md = md.replace("{{口座名義}}", bank["account_holder"])

        date_str = str(row["請求日"]).replace("-", "")
        fname = f"{row['会社名']}_{date_str}_請求書.md"
        out_path = os.path.join(OUTPUT_DIR, fname)
        with open(out_path, "w", encoding="utf-8") as f:
            f.write(md)
        count += 1
        print(f"  生成: {fname}")

    print(f"\n完了: {count}件 → {OUTPUT_DIR}/")


if __name__ == "__main__":
    main()

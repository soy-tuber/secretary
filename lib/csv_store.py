"""CSV ensure / append / load helpers."""

import csv
import os

import pandas as pd


def ensure_csv(path: str, fields: list[str]) -> None:
    if not os.path.exists(path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", newline="", encoding="utf-8") as f:
            csv.DictWriter(f, fieldnames=fields).writeheader()


def append_row(path: str, fields: list[str], row: dict) -> None:
    with open(path, "a", newline="", encoding="utf-8") as f:
        csv.DictWriter(f, fieldnames=fields).writerow(row)


def load_df(path: str, fields: list[str]) -> pd.DataFrame:
    ensure_csv(path, fields)
    return pd.read_csv(path, encoding="utf-8")

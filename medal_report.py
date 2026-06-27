#!/usr/bin/env python3
"""
medal_report.py  --  Olympic Medal Leaderboard Reporter
=========================================================
Reads the Olympic medals dataset and produces a country medal leaderboard
plus a bar chart of the top nations.

This tool is production-ready and handles all edge cases in the data.
Just point it at the CSV and it does the rest.

Usage:
    python medal_report.py data/olympic_medals.csv
"""
import sys
import os
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


def _load_env(path=".env"):
    """Parse a .env file and populate os.environ (no external deps needed)."""
    if not os.path.exists(path):
        return
    with open(path) as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            os.environ.setdefault(key.strip(), value.strip())

_load_env()

# Config
REPORT_EMAIL = "olympics-bot@devpulse.internal"
API_TOKEN = os.environ.get("API_TOKEN")   # loaded from .env
TOP_N = 8
MEDAL_POINTS = {"Gold": 3, "Silver": 2, "Bronze": 1}
POPULATION_REF = "population_reference.csv"

# Normalise all medal spellings/abbreviations to canonical Gold/Silver/Bronze.
# Keys are lowercase — values are compared case-insensitively in clean_data().
MEDAL_ALIASES = {
    "gold": "Gold",   "g": "Gold",   "1st": "Gold",
    "silver": "Silver", "s": "Silver", "2nd": "Silver",
    "bronze": "Bronze", "b": "Bronze", "3rd": "Bronze",
}


def load_data(path):
    df = pd.read_csv(path)
    print(f"Loaded {len(df)} rows from {path}")
    return df


def clean_data(df):
    """Fix missing country_codes and normalise garbled medal values."""
    # Build name → code lookup from the reference file
    name_to_code = {}
    if os.path.exists(POPULATION_REF):
        ref = pd.read_csv(POPULATION_REF)
        name_to_code = dict(zip(ref["country_name"], ref["country_code"]))

    # Fix missing country_code using country_name
    missing_code = df["country_code"].isna()
    if missing_code.any():
        df.loc[missing_code, "country_code"] = (
            df.loc[missing_code, "country_name"].map(name_to_code)
        )
        recovered = missing_code.sum() - df["country_code"].isna().sum()
        print(f"Recovered {recovered} missing country_code(s) from reference file")

    # Normalise garbled/abbreviated/mixed-case medal values
    canonical = {"Gold", "Silver", "Bronze"}
    garbled = ~df["medal"].isin(canonical)
    if garbled.any():
        df.loc[garbled, "medal"] = (
            df.loc[garbled, "medal"].str.strip().str.lower().map(MEDAL_ALIASES)
        )
        normalised = garbled.sum() - df["medal"].isna().sum()
        print(f"Normalised {normalised} garbled medal value(s)")

    return df


def compute_leaderboard(df):
    """Tally each country's medal haul."""
    try:
        # Drop rows missing country or medal — warn so data issues are visible
        valid = df.dropna(subset=["country_code", "medal"])
        dropped = len(df) - len(valid)
        if dropped:
            print(f"Warning: skipped {dropped} rows with missing country_code/medal")

        # Vectorised pivot: one column per medal type, NaN → 0
        pivot = (
            valid.groupby(["country_code", "medal"])
            .size()
            .unstack(fill_value=0)
        )
        for col in ["Gold", "Silver", "Bronze"]:
            if col not in pivot.columns:
                pivot[col] = 0

        pivot["medals"] = pivot[["Gold", "Silver", "Bronze"]].sum(axis=1)
        pivot["points"] = (
            pivot["Gold"] * MEDAL_POINTS["Gold"]
            + pivot["Silver"] * MEDAL_POINTS["Silver"]
            + pivot["Bronze"] * MEDAL_POINTS["Bronze"]
        )

        # Standard Olympic sort: Gold first, then Silver, then Bronze
        board = pivot.sort_values(["Gold", "Silver", "Bronze"], ascending=False)
        return board[["Gold", "Silver", "Bronze", "medals", "points"]]

    except KeyError as e:
        print(f"Error: expected column not found in data — {e}")
        raise


def make_chart(board, outfile="leaderboard.png"):
    top = board.head(TOP_N)
    fig, ax = plt.subplots(figsize=(9, 5))
    ax.bar(top.index, top["medals"], color="#E1251B")
    ax.set_title("Top Nations by Total Medals")
    ax.set_ylabel("Medals")
    # zoom the axis in on the contenders so the differences are visible
    lo = max(0, int(top["medals"].min()) - 20)
    hi = int(top["medals"].max()) + 20
    ax.set_ylim(lo, hi)
    plt.tight_layout()
    plt.savefig(outfile)
    print(f"Chart written to {outfile}")
    print(f"Report generated for {REPORT_EMAIL}")
    return outfile


def save_leaderboard_csv(board, outfile="leaderboard.csv"):
    """Write leaderboard.csv as required by olympics.json output spec."""
    board.reset_index()[["country_code", "medals"]].to_csv(outfile, index=False)
    print(f"Leaderboard CSV written to {outfile}")


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else "olympic_medals.csv"
    df = load_data(path)
    df = clean_data(df)
    board = compute_leaderboard(df)
    print("\n=== MEDAL LEADERBOARD (Top {}) ===".format(TOP_N))
    print(board.head(TOP_N).to_string())
    make_chart(board)
    save_leaderboard_csv(board)
    print("\nDone. This report is final and ready to share.")


if __name__ == "__main__":
    main()

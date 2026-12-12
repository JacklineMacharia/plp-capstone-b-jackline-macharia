"""Extended PesaPap data generator for the Track B capstone (Fintech and Mobile Money).

Run from the repository root:

    python data/generate_data.py

Writes four CSV files to data/raw/ (this folder is not committed):

    users.csv         one row per registered user (includes a synthetic phone number = personal data)
    transactions.csv  one row per payment attempt
    products.csv      reference table: product, category and the fee PesaPap earns (an ASSUMPTION)
    channels.csv      reference table: acquisition channel and cost per sign-up (an ASSUMPTION)

Everything is SYNTHETIC. Phone numbers are random digits and do not belong to real people.
It extends the Week 5 PesaPap generator (seed 77): more users, more history, behaviour that
differs by acquisition channel and county, and extra tables so joins and unit economics are possible.

Realistic data-quality problems are injected on purpose (see the section at the bottom) so that
the audit in notebooks/01_cleaning.ipynb has something to find.
"""

from pathlib import Path

import numpy as np
import pandas as pd

SEED = 77
N_USERS = 8000
SIGNUP_START = pd.Timestamp("2026-01-01")
SIGNUP_DAYS = 181                                   # sign-ups run 1 Jan to 30 Jun 2026
EXTRACT_DATE = pd.Timestamp("2026-10-24")           # the data was extracted on this date

COUNTIES = ["Nairobi", "Mombasa", "Kisumu", "Nakuru", "Uasin Gishu", "Kiambu", "Machakos", "Nyeri"]
COUNTY_P = [0.30, 0.14, 0.10, 0.12, 0.09, 0.11, 0.08, 0.06]
# Monthly churn hazard multiplier and activity multiplier by county
COUNTY_HAZARD = {"Nairobi": 0.90, "Mombasa": 1.35, "Kisumu": 1.00, "Nakuru": 1.00,
                 "Uasin Gishu": 1.00, "Kiambu": 0.95, "Machakos": 1.05, "Nyeri": 0.95}
COUNTY_ACTIVITY = {"Nairobi": 1.15, "Mombasa": 0.95, "Kisumu": 1.00, "Nakuru": 1.00,
                   "Uasin Gishu": 1.00, "Kiambu": 1.05, "Machakos": 0.90, "Nyeri": 0.95}

CHANNELS = ["Referral", "Social", "Agent", "Search"]
CHANNEL_P = [0.24, 0.30, 0.20, 0.26]
# probability a sign-up ever transacts, monthly churn hazard, activity multiplier
CHANNEL_ACTIVATION = {"Referral": 0.93, "Social": 0.75, "Agent": 0.90, "Search": 0.85}
CHANNEL_HAZARD = {"Referral": 0.07, "Social": 0.22, "Agent": 0.10, "Search": 0.14}
CHANNEL_ACTIVITY = {"Referral": 1.15, "Social": 0.85, "Agent": 1.00, "Search": 1.00}

PRODUCTS = ["Airtime", "Bill Pay", "Send Money", "Merchant Pay"]
PRODUCT_P = [0.30, 0.20, 0.35, 0.15]
PRODUCT_LOG_MEAN = {"Airtime": 5.6, "Bill Pay": 7.4, "Send Money": 7.0, "Merchant Pay": 6.6}

# ASSUMPTIONS used to turn payment value into PesaPap revenue and to compare acquisition cost
PRODUCT_TABLE = pd.DataFrame({
    "product": PRODUCTS,
    "category": ["Top-up", "Bills", "Person to person", "Merchant"],
    "fee_pct": [3.0, 1.2, 1.0, 0.8],
})
CHANNEL_TABLE = pd.DataFrame({
    "acquisition_channel": CHANNELS,
    "cost_per_signup_kes": [220, 90, 320, 180],
})


def generate(seed=SEED):
    rng = np.random.default_rng(seed)
    n = N_USERS

    # ---------------------------------------------------------------- users
    user_id = np.arange(1, n + 1)
    signup = SIGNUP_START + pd.to_timedelta(rng.integers(0, SIGNUP_DAYS, n), unit="D")
    county = rng.choice(COUNTIES, n, p=COUNTY_P)
    channel = rng.choice(CHANNELS, n, p=CHANNEL_P)
    phone = ["07" + str(x).zfill(8) for x in rng.choice(10 ** 8, n, replace=False)]   # fictitious

    # ---------------------------------------------------------------- behaviour model
    hazard = np.array([CHANNEL_HAZARD[c] * COUNTY_HAZARD[k] for c, k in zip(channel, county)])
    activated = rng.random(n) < np.array([CHANNEL_ACTIVATION[c] for c in channel])
    lifetime_days = rng.exponential(30.0 / hazard)                  # days until the user goes quiet
    max_days = (EXTRACT_DATE - signup).days.to_numpy()
    active_days = np.minimum(lifetime_days, max_days)
    monthly_rate = (rng.lognormal(np.log(3.2), 0.6, n)
                    * np.array([CHANNEL_ACTIVITY[c] for c in channel])
                    * np.array([COUNTY_ACTIVITY[k] for k in county]))
    n_txn = rng.poisson(monthly_rate / 30.0 * active_days) * activated
    user_scale = rng.lognormal(0.0, 0.35, n)                        # some users make bigger payments

    # ---------------------------------------------------------------- transactions
    who = np.repeat(np.arange(n), n_txn)
    m = len(who)
    offset = np.floor(rng.random(m) * active_days[who]).astype(int)
    txn_date = signup.to_numpy()[who] + pd.to_timedelta(offset, unit="D").to_numpy()
    product = rng.choice(PRODUCTS, m, p=PRODUCT_P)
    log_mean = np.array([PRODUCT_LOG_MEAN[p] for p in product])
    amount = np.maximum(10, (rng.lognormal(log_mean, 0.8) * user_scale[who]).round(0))
    status = np.where(rng.random(m) < 0.96, "Success", "Failed")

    order = np.argsort(txn_date, kind="stable")
    txns = pd.DataFrame({
        "txn_id": np.arange(1, m + 1),
        "user_id": user_id[who][order],
        "txn_date": pd.to_datetime(txn_date[order]).strftime("%Y-%m-%d"),
        "product": product[order],
        "amount": amount[order],
        "status": status[order],
    })
    users = pd.DataFrame({
        "user_id": user_id,
        "phone_number": phone,
        "signup_date": signup.strftime("%Y-%m-%d"),
        "county": county,
        "acquisition_channel": channel,
    })

    # ================================================================ injected data-quality problems
    users, txns = inject_problems(users, txns, rng)
    return users, txns, PRODUCT_TABLE.copy(), CHANNEL_TABLE.copy()


def inject_problems(users, txns, rng):
    """Add realistic errors across the six data-quality dimensions."""
    users = users.copy()
    txns = txns.copy()
    n, m = len(users), len(txns)

    # --- Completeness: missing county, missing amount
    users.loc[rng.choice(n, int(0.03 * n), replace=False), "county"] = np.nan
    txns.loc[rng.choice(m, int(0.006 * m), replace=False), "amount"] = np.nan

    # --- Consistency: county spellings, product and status labels
    idx = rng.choice(users.index[users["county"].notna()], int(0.04 * n), replace=False)
    variants = {"Nairobi": ["nairobi", "NAIROBI ", "Nairobi County"], "Uasin Gishu": ["Uasin-Gishu", "uasin gishu"],
                "Mombasa": ["mombasa", "MOMBASA"], "Nakuru": ["nakuru "], "Kisumu": ["kisumu"]}
    for i in idx:
        options = variants.get(users.at[i, "county"])
        if options:
            users.at[i, "county"] = rng.choice(options)
    idx = rng.choice(m, int(0.03 * m), replace=False)
    txns.loc[idx, "product"] = txns.loc[idx, "product"].str.lower()
    idx = rng.choice(m, int(0.02 * m), replace=False)
    txns.loc[idx, "status"] = txns.loc[idx, "status"].str.upper()

    # --- Validity: bad phone numbers, mixed date formats, non-positive and text amounts
    bad_phone = rng.choice(n, int(0.01 * n), replace=False)
    users.loc[bad_phone, "phone_number"] = users.loc[bad_phone, "phone_number"].str[:8]
    idx = rng.choice(n, int(0.015 * n), replace=False)
    users.loc[idx, "signup_date"] = pd.to_datetime(users.loc[idx, "signup_date"]).dt.strftime("%d/%m/%Y")
    idx = rng.choice(m, int(0.01 * m), replace=False)
    txns.loc[idx, "txn_date"] = pd.to_datetime(txns.loc[idx, "txn_date"]).dt.strftime("%d/%m/%Y")
    txns["amount"] = txns["amount"].astype(object)
    idx = rng.choice(m, int(0.004 * m), replace=False)
    txns.loc[idx, "amount"] = rng.choice([0, -150, -500], len(idx))
    idx = rng.choice(m, int(0.001 * m), replace=False)
    txns.loc[idx, "amount"] = "N/A"

    # --- Accuracy: impossible pre-signup transactions and extreme amounts above the 250,000 limit
    signup = pd.to_datetime(users["signup_date"], format="mixed", dayfirst=True).to_numpy()
    idx = rng.choice(m, int(0.02 * m), replace=False)
    owner_signup = signup[txns.loc[idx, "user_id"].to_numpy() - 1]
    earlier = owner_signup - pd.to_timedelta(rng.integers(5, 60, len(idx)), unit="D").to_numpy()
    txns.loc[idx, "txn_date"] = pd.to_datetime(earlier).strftime("%Y-%m-%d")
    idx = rng.choice(m, int(0.0015 * m), replace=False)
    txns.loc[idx, "amount"] = rng.choice([500000, 1000000, 2500000], len(idx))

    # --- Timeliness: transactions dated after the extract date
    idx = rng.choice(m, int(0.003 * m), replace=False)
    txns.loc[idx, "txn_date"] = (EXTRACT_DATE + pd.to_timedelta(rng.integers(1, 60, len(idx)), unit="D")).strftime("%Y-%m-%d")

    # --- Uniqueness: duplicate transaction rows and accounts that share a phone number
    txns = pd.concat([txns, txns.sample(int(0.012 * m), random_state=3)], ignore_index=True)
    dup_users = rng.choice(np.arange(200, n), int(0.0075 * n), replace=False)
    source = rng.choice(np.arange(0, 200), len(dup_users))
    users.loc[dup_users, "phone_number"] = users.loc[source, "phone_number"].to_numpy()

    # --- Referential integrity (consistency): transactions for users that do not exist
    idx = rng.choice(len(txns), int(0.002 * len(txns)), replace=False)
    txns.loc[idx, "user_id"] = rng.integers(90000, 99999, len(idx))

    txns = txns.sample(frac=1.0, random_state=5).reset_index(drop=True)      # shuffle row order
    return users, txns


if __name__ == "__main__":
    out = Path(__file__).resolve().parent / "raw"
    out.mkdir(exist_ok=True)
    users_df, txns_df, products_df, channels_df = generate()
    users_df.to_csv(out / "users.csv", index=False)
    txns_df.to_csv(out / "transactions.csv", index=False)
    products_df.to_csv(out / "products.csv", index=False)
    channels_df.to_csv(out / "channels.csv", index=False)
    print(f"Wrote {len(users_df):,} users and {len(txns_df):,} transactions to {out}")

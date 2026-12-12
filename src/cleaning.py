"""Reusable data audit and cleaning for the PesaPap capstone.

Public functions
----------------
audit_data(users, txns, products, extract_date)
    Six-dimension data-quality audit of the RAW tables -> DataFrame.
clean_pesapap_data(users, txns, products, extract_date, ...)
    Clean the raw tables -> (clean_tables, log).
pseudonymise(values, salt)
    Keyed hash (HMAC-SHA256) used to replace phone numbers.

No rule below refers to a row number or a specific ID, so the same code can be re-run
on a fresh extract. Rows that fail a rule are moved to a quarantine table with the reason,
not silently deleted.
"""

import hashlib
import hmac
import os
import re

import numpy as np
import pandas as pd

# ---- Assumptions and defaults ------------------------------------------------------------
MAX_TXN_AMOUNT = 250_000          # ASSUMED platform limit for a single transaction (KES)
PHONE_PATTERN = r"^07\d{8}$"      # Kenyan mobile number written as 07XXXXXXXX
DEFAULT_SALT = "capstone-demo-salt-change-me"   # demo only; real projects keep the key outside the repo
DATE_FORMATS = ("%Y-%m-%d", "%d/%m/%Y")


# ---- Helpers -----------------------------------------------------------------------------
def pseudonymise(values, salt=None):
    """Replace identifiers with a keyed hash (HMAC-SHA256, first 16 hex characters).

    The same input always gives the same output, so records can still be linked, but the
    original value cannot be recovered without the secret key. Missing values stay missing.
    """
    key = (salt or os.environ.get("PESAPAP_SALT", DEFAULT_SALT)).encode()

    def _hash(value):
        if pd.isna(value):
            return np.nan
        return hmac.new(key, str(value).encode(), hashlib.sha256).hexdigest()[:16]

    return pd.Series(values).map(_hash)


def parse_mixed_dates(series, formats=DATE_FORMATS):
    """Parse a column that mixes date formats; anything that fits no format becomes NaT."""
    text = series.astype("string").str.strip()
    parsed = pd.Series(pd.NaT, index=series.index, dtype="datetime64[ns]")
    for fmt in formats:
        todo = parsed.isna() & text.notna()
        if not todo.any():
            break
        parsed = parsed.fillna(pd.to_datetime(text.where(todo), format=fmt, errors="coerce"))
    return parsed


def _normalise_county_key(series):
    return (series.astype("string").str.strip().str.lower()
            .str.replace("-", " ", regex=False)
            .str.replace(r"\s+county$", "", regex=True))


def _coerce_keys(users, txns):
    """Return copies with integer IDs, whether the CSV was read as text or as numbers."""
    users = users.copy()
    txns = txns.copy()
    users["user_id"] = pd.to_numeric(users["user_id"]).astype("int64")
    txns["user_id"] = pd.to_numeric(txns["user_id"]).astype("int64")
    txns["txn_id"] = pd.to_numeric(txns["txn_id"]).astype("int64")
    return users, txns


def _numeric_amount(series):
    return pd.to_numeric(series.astype("string").str.strip(), errors="coerce")


# ---- Audit -------------------------------------------------------------------------------
def audit_data(users, txns, products, extract_date):
    """Audit the raw tables against the six data-quality dimensions.

    Returns a DataFrame with columns dimension, check, table, column, rows_affected and
    pct_of_table. Nothing is changed; this only measures.
    """
    extract_date = pd.Timestamp(extract_date)
    users, txns = _coerce_keys(users, txns)
    rows = []

    def add(dimension, check, table, column, mask, total):
        n = int(mask.sum())
        rows.append({"dimension": dimension, "check": check, "table": table, "column": column,
                     "rows_affected": n, "pct_of_table": round(100 * n / total, 2)})

    nu, nt = len(users), len(txns)
    amount_num = _numeric_amount(txns["amount"])
    amount_text = txns["amount"].astype("string").str.strip()
    user_signup = parse_mixed_dates(users["signup_date"])
    txn_date = parse_mixed_dates(txns["txn_date"])

    # Completeness: required values present
    add("Completeness", "County is missing", "users", "county", users["county"].isna(), nu)
    add("Completeness", "Amount is missing", "transactions", "amount", txns["amount"].isna(), nt)

    # Uniqueness: no repeated records
    add("Uniqueness", "Duplicate transaction rows (same txn_id)", "transactions", "txn_id",
        txns.duplicated("txn_id", keep="first"), nt)
    valid_phone = users["phone_number"].astype("string").str.match(PHONE_PATTERN, na=False)
    add("Uniqueness", "Accounts sharing a phone number with another account", "users", "phone_number",
        valid_phone & users.duplicated("phone_number", keep=False), nu)

    # Consistency: same thing written the same way, and references that resolve
    county_key = _normalise_county_key(users["county"])
    top_spelling = users.assign(key=county_key).groupby("key")["county"].agg(lambda s: s.value_counts().index[0])
    is_variant = users["county"].notna() & (users["county"] != county_key.map(top_spelling))
    add("Consistency", "County written in a non-standard form (case, spaces, hyphen, 'County')", "users", "county",
        is_variant, nu)
    canonical_products = set(products["product"])
    add("Consistency", "Product label differs from the reference list (case)", "transactions", "product",
        ~txns["product"].isin(canonical_products), nt)
    add("Consistency", "Status written in a non-standard form (case)", "transactions", "status",
        txns["status"] != txns["status"].astype("string").str.strip().str.title(), nt)
    add("Consistency", "Transaction refers to a user_id that does not exist", "transactions", "user_id",
        ~txns["user_id"].isin(users["user_id"]), nt)

    # Validity: values in the right format and range
    add("Validity", "Phone number is not a valid 07XXXXXXXX number", "users", "phone_number",
        ~valid_phone & users["phone_number"].notna(), nu)
    iso_signup = pd.to_datetime(users["signup_date"], format="%Y-%m-%d", errors="coerce")
    add("Validity", "Signup date not in ISO YYYY-MM-DD format", "users", "signup_date",
        iso_signup.isna() & users["signup_date"].notna(), nu)
    iso_txn = pd.to_datetime(txns["txn_date"], format="%Y-%m-%d", errors="coerce")
    add("Validity", "Transaction date not in ISO YYYY-MM-DD format", "transactions", "txn_date",
        iso_txn.isna() & txns["txn_date"].notna(), nt)
    add("Validity", "Amount is not a number", "transactions", "amount",
        amount_num.isna() & amount_text.notna(), nt)
    add("Validity", "Amount is zero or negative", "transactions", "amount", amount_num <= 0, nt)

    # Accuracy: values that are possible but wrong
    merged = txns[["user_id"]].assign(txn_date=txn_date).merge(
        pd.DataFrame({"user_id": users["user_id"], "signup": user_signup}), on="user_id", how="left")
    add("Accuracy", "Transaction dated before the user signed up", "transactions", "txn_date",
        pd.Series((merged["txn_date"] < merged["signup"]).to_numpy(), index=txns.index), nt)
    add("Accuracy", f"Amount above the assumed single-transaction limit (KES {MAX_TXN_AMOUNT:,})",
        "transactions", "amount", amount_num > MAX_TXN_AMOUNT, nt)

    # Timeliness: data is not from the future and covers the expected period
    add("Timeliness", f"Transaction dated after the extract date ({extract_date.date()})", "transactions",
        "txn_date", txn_date > extract_date, nt)
    add("Timeliness", f"Signup dated after the extract date ({extract_date.date()})", "users", "signup_date",
        user_signup > extract_date, nu)

    audit = pd.DataFrame(rows)
    order = ["Completeness", "Uniqueness", "Consistency", "Validity", "Accuracy", "Timeliness"]
    audit["dimension"] = pd.Categorical(audit["dimension"], order, ordered=True)
    return audit.sort_values("dimension", kind="stable").reset_index(drop=True)


# ---- Cleaning ----------------------------------------------------------------------------
def clean_pesapap_data(users, txns, products, extract_date, max_txn_amount=MAX_TXN_AMOUNT, salt=None):
    """Clean the raw PesaPap tables.

    Parameters
    ----------
    users, txns, products : DataFrame
        Raw tables as read from CSV (``users`` has a ``phone_number`` column).
    extract_date : date-like
        The date the data was extracted; later dates are impossible.
    max_txn_amount : float
        Assumed platform limit for one transaction (KES).
    salt : str, optional
        Secret key for pseudonymisation (defaults to the PESAPAP_SALT environment variable).

    Returns
    -------
    tables : dict of DataFrames
        ``users`` (phone number replaced by ``user_key``), ``transactions`` (clean, with an
        ``is_outlier`` flag) and ``rejected`` (rows removed, with ``reject_reason``).
    log : DataFrame
        One row per cleaning rule: step, table, rule, action, rows_affected, rows_after, justification.
    """
    extract_date = pd.Timestamp(extract_date)
    log = []

    def record(step, table, rule, action, affected, rows_after, why):
        log.append({"step": step, "table": table, "rule": rule, "action": action,
                    "rows_affected": int(affected), "rows_after": int(rows_after), "justification": why})

    u, t = _coerce_keys(users, txns)
    record("U0", "users", "Rows received", "none", len(u), len(u), "Starting point.")
    record("T0", "transactions", "Rows received", "none", len(t), len(t), "Starting point.")

    # ================= USERS =================
    # U1 county spelling: group by a normalised key and use the most common spelling in each group
    key = _normalise_county_key(u["county"])
    top = u.assign(key=key).dropna(subset=["county"]).groupby("key")["county"].agg(lambda s: s.value_counts().index[0])
    standard = key.map(top)
    changed = (u["county"].notna() & (u["county"] != standard)).sum()
    u["county"] = standard.astype(object)
    record("U1", "users", "County spelling variants", "standardised to the most common spelling", changed, len(u),
           "Case, spacing, hyphens and a trailing 'County' split one county into several groups.")

    # U2 missing county
    missing_county = u["county"].isna()
    u["county_missing"] = missing_county
    u["county"] = u["county"].fillna("Unknown")
    record("U2", "users", "County missing", "kept; county set to 'Unknown' and flagged", missing_county.sum(), len(u),
           "The county cannot be inferred, and dropping the user would lose their activity. 'Unknown' keeps them visible.")

    # U3 signup dates
    iso_ok = pd.to_datetime(u["signup_date"], format="%Y-%m-%d", errors="coerce").notna()
    signup = parse_mixed_dates(u["signup_date"])
    record("U3", "users", "Signup date in a second format (dd/mm/yyyy)", "parsed to a proper date", (~iso_ok & signup.notna()).sum(), len(u),
           "Both formats are unambiguous here (ISO has the year first), so no information is lost.")
    unparseable = signup.isna()
    future = signup > extract_date
    u["signup_date"] = signup
    record("U3b", "users", "Signup date unparseable or after the extract date", "set to missing", (unparseable | future).sum(), len(u),
           "A signup cannot be in the future; none were expected after parsing.")
    u.loc[future, "signup_date"] = pd.NaT

    # U4 phone numbers: validate, flag shared numbers, pseudonymise, drop the raw number
    valid = u["phone_number"].astype("string").str.match(PHONE_PATTERN, na=False)
    u["phone_valid"] = valid
    record("U4", "users", "Phone number not a valid 07XXXXXXXX number", "flagged (phone_valid = False)", (~valid).sum(), len(u),
           "Kept: the account and its transactions are still real. It just cannot be used to link accounts.")
    shared = valid & u.duplicated("phone_number", keep=False)
    u["shared_phone"] = shared
    record("U5", "users", "Several accounts share one phone number", "kept and flagged (shared_phone = True)", shared.sum(), len(u),
           "May be one person who registered twice, or a shared SIM. We cannot tell, so accounts are not merged.")
    phone_key = pseudonymise(u["phone_number"].where(valid), salt)
    fallback = pseudonymise("account-" + u["user_id"].astype(str), salt)
    u["user_key"] = phone_key.fillna(fallback)
    u = u.drop(columns=["phone_number"])
    record("U6", "users", "Raw phone number (personal data)", "replaced by user_key (HMAC-SHA256) and dropped", len(u), len(u),
           "Data minimisation: analysis needs to link records, not to know who someone is.")

    # ================= TRANSACTIONS =================
    # T1 duplicates
    dup = t.duplicated("txn_id", keep="first")
    t = t[~dup].copy()
    record("T1", "transactions", "Duplicate rows (same txn_id)", "removed (first copy kept)", dup.sum(), len(t),
           "An identical repeated row would double-count payments.")

    # T2 labels
    canonical = {p.casefold(): p for p in products["product"]}
    relabelled = (~t["product"].isin(products["product"])).sum()
    t["product"] = t["product"].astype("string").str.strip().str.casefold().map(canonical)
    record("T2", "transactions", "Product label in the wrong case", "mapped to the reference list", relabelled, len(t),
           "Matching is case-insensitive against the products table.")
    status_fixed = (t["status"] != t["status"].str.title()).sum()
    t["status"] = t["status"].astype("string").str.strip().str.title()
    record("T3", "transactions", "Status in the wrong case", "standardised to Success / Failed", status_fixed, len(t),
           "One label per outcome.")

    # T4 dates
    iso_ok = pd.to_datetime(t["txn_date"], format="%Y-%m-%d", errors="coerce").notna()
    t["txn_date"] = parse_mixed_dates(t["txn_date"])
    record("T4", "transactions", "Transaction date in a second format (dd/mm/yyyy)", "parsed to a proper date",
           (~iso_ok & t["txn_date"].notna()).sum(), len(t), "Same reasoning as signup dates.")

    # T5 amounts
    amount = _numeric_amount(t["amount"])
    text_amounts = amount.isna() & t["amount"].notna()
    t["amount"] = amount
    record("T5", "transactions", "Amount is text, not a number (for example 'N/A')", "converted to missing",
           text_amounts.sum(), len(t), "Needed before any arithmetic; the row is judged in step T6.")

    # T6 quarantine: rows that cannot be used, each with a reason (first matching reason wins)
    signup_by_user = u.set_index("user_id")["signup_date"]
    t["_signup"] = t["user_id"].map(signup_by_user)
    reasons = pd.Series("", index=t.index)
    rules = [
        ("unknown_user", ~t["user_id"].isin(u["user_id"]), "Transaction for a user that does not exist (broken link)."),
        ("future_date", t["txn_date"] > extract_date, "Dated after the extract date, which is impossible."),
        ("before_signup", t["txn_date"] < t["_signup"], "Dated before the user signed up, which is impossible."),
        ("missing_or_invalid_amount", t["amount"].isna() | (t["amount"] <= 0), "No usable amount, so value and revenue cannot be calculated."),
        ("over_limit", t["amount"] > max_txn_amount, f"Above the assumed limit of KES {max_txn_amount:,} for one transaction: likely a keying error."),
    ]
    for reason, mask, why in rules:
        mask = mask.fillna(False) & (reasons == "")
        reasons[mask] = reason
        record("T6", "transactions", f"Rejected: {reason}", "moved to quarantine (rejected table)", mask.sum(),
               (reasons == "").sum(), why)
    rejected = t[reasons != ""].assign(reject_reason=reasons[reasons != ""]).drop(columns="_signup")
    t = t[reasons == ""].drop(columns="_signup").copy()

    # T7 statistical outliers: flag only
    q1, q3 = t["amount"].quantile([0.25, 0.75])
    fence = q3 + 1.5 * (q3 - q1)
    t["is_outlier"] = t["amount"] > fence
    record("T7", "transactions", f"Amount above the IQR fence (KES {fence:,.0f})", "kept and flagged (is_outlier = True)", t["is_outlier"].sum(), len(t),
           "Payment amounts are naturally right-skewed, so large values are real. Flagged for transparency, not removed.")

    t["txn_date"] = pd.to_datetime(t["txn_date"])
    t["amount"] = t["amount"].astype(float)
    t["is_outlier"] = t["is_outlier"].astype(bool)
    for col in ("product", "status"):
        t[col] = t[col].astype(object)
    t = t.reset_index(drop=True)
    u = u.reset_index(drop=True)
    record("U7", "users", "Rows after cleaning", "none", 0, len(u), "No users were removed.")
    record("T8", "transactions", "Rows after cleaning", "none", 0, len(t), "Clean transactions available for analysis.")

    for col in ("county_missing", "phone_valid", "shared_phone"):
        u[col] = u[col].astype(bool)
    u["acquisition_channel"] = u["acquisition_channel"].astype(object)
    u["user_key"] = u["user_key"].astype(object)
    users_clean = u[["user_id", "user_key", "signup_date", "county", "acquisition_channel",
                     "county_missing", "phone_valid", "shared_phone"]]
    txns_clean = t[["txn_id", "user_id", "txn_date", "product", "amount", "status", "is_outlier"]]
    return {"users": users_clean, "transactions": txns_clean, "rejected": rejected}, pd.DataFrame(log)

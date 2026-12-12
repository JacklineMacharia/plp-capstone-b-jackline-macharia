# Data

## Source, licence and date accessed

| | |
|---|---|
| **Source** | **Synthetic data** created by `data/generate_data.py` (random seed 77). It extends the Week 5 PesaPap generator with more users, behaviour that differs by acquisition channel and county, two reference tables and injected data-quality problems. |
| **Licence** | Released with this repository under the MIT licence (see `LICENSE`). The data contains no real people. |
| **Date accessed** | Generated in December 2026. The same seed always produces identical files. The simulated extract date is 24 October 2026. |
| **Size** | 8,000 users and about 125,000 payment records, so well above 5,000 rows, with four related tables and date columns. |

## How to get the data

The raw files are **not committed** (they are re-created in seconds):

```
python data/generate_data.py      # writes data/raw/users.csv, transactions.csv, products.csv, channels.csv
```

`notebooks/01_cleaning.ipynb` runs the generator automatically if the raw files are missing, then builds `data/pesapap.db` (also not committed).

## Tables, grain and fields used

| Table | One row per | Key | Fields used |
|---|---|---|---|
| `users` | registered user | `user_id` | `phone_number` (personal data, removed), `signup_date`, `county`, `acquisition_channel` |
| `transactions` | payment attempt | `txn_id` (FK `user_id`, `product`) | `txn_date`, `product`, `amount` (KES), `status` |
| `products` | product | `product` | `category`, `fee_pct` (**assumption**: share of the amount PesaPap earns) |
| `channels` | acquisition channel | `acquisition_channel` | `cost_per_signup_kes` (**assumption**: marketing cost per sign-up) |

## Known data-quality problems (injected on purpose)

The raw data contains realistic errors in all six quality dimensions: missing values, duplicate rows, inconsistent spellings, invalid formats and numbers, impossible and implausible values, and out-of-period dates. The audit that finds them is in `notebooks/01_cleaning.ipynb` and the rules that fix them are in `src/cleaning.py`.

---

# Ethics and Privacy Statement

**Scope.** The data is synthetic, so no real person is affected. It is nevertheless treated as if it were real mobile-money data, because that is how the same pipeline would be used in practice and because the Kenya Data Protection Act, 2019 applies to personal data of people in Kenya.

## Personal and sensitive fields

| Field | Why it is personal or sensitive | Treatment |
|---|---|---|
| `phone_number` | A **direct identifier**: it identifies a person, and in mobile money it is also the account. | Replaced by `user_key`, a keyed hash (HMAC-SHA256, first 16 hex characters), **before the data is saved to the database**. The raw number is dropped. |
| `user_id` | An internal sequential ID: not identifying on its own, but it links records. | Used only inside the database for joins. **Never published.** |
| `county`, `signup_date`, `acquisition_channel` | **Quasi-identifiers**: in a very small group they could single someone out. | Only shown in aggregates. Groups below 30 users are suppressed in published tables (`MIN_GROUP` in `src/build_reports.py`), and county-by-channel results show only groups with at least 60 users. |
| `amount`, `txn_date`, `product` | **Financial behaviour**: sensitive in combination with an identity. | Never published at transaction level. Only totals, rates and percentages appear. |

## What was removed or pseudonymised

- **Removed:** the raw phone number (data minimisation: the analysis needs to link records, not to know who someone is).
- **Pseudonymised:** `user_key` is an HMAC of the phone number. The same number always gives the same key, so repeat users can be linked, but the number cannot be recovered without the secret key. The repository uses a **demo key**; in a real project the key lives outside the code (environment variable `PESAPAP_SALT`) and is stored separately from the data.
- **Checked:** `01_cleaning.ipynb` asserts that no raw phone number survives in the cleaned data.

## Why published outputs cannot identify individuals

1. Every figure in the executive summary, visual report, slides, Excel file and dashboard data is an **aggregate** (counts, sums, rates) over groups of at least 30 users.
2. **No user IDs, user keys, phone numbers or transaction-level records** are published. The Excel file is checked to contain no identifier columns, and the dashboard data is aggregated by month, county and channel.
3. The user-level table used for the statistical tests (`q11` in `sql/queries.sql`) is used in memory in the notebook only and is never displayed or exported.

## If this were real data

PesaPap would need a lawful basis and a stated purpose for the analysis, to collect and keep only what is needed, to secure the data (access control, encryption, the hashing key stored separately), to limit how long it is kept, and to check obligations under the Kenya Data Protection Act, 2019 (including registration with the Office of the Data Protection Commissioner and a data protection impact assessment for large-scale processing). A data-protection officer or lawyer should confirm the details.

# Looker Studio dashboard guide

This guide builds the PesaPap dashboard from `dashboard/pesapap_dashboard_data.csv`. It needs **no calculated fields**, which avoids the most common Looker Studio problems.

## The data file

One row per **month, county and channel** (360 rows). Columns: `month` (text such as 2026-06), `month_start`, `month_yyyymmdd`, `county`, `channel`, `signups`, `active_users`, `payments`, `gpv_kes`, `net_revenue_kes`. It is aggregated, with no user-level data.

> **Reading `active_users`:** it counts distinct users in that month, county and channel. Summing it across **several months** counts a person once per month, so use it only with **one month selected** (it then equals monthly active users).

## Steps

1. Go to **lookerstudio.google.com** with a personal Google account. Click **Create**, then **Data source**, then the **CSV file upload** connector. Click **Add data set**, upload `pesapap_dashboard_data.csv`, select it and click **Connect**.
2. In the field list make sure `signups`, `active_users`, `payments`, `gpv_kes` and `net_revenue_kes` are **Numbers** and everything else is **Text**. (Leave `month_start` and `month_yyyymmdd` alone.) Click **Create report**.
3. **Scorecards (top row):** add four scorecards: **Net revenue** (sum of `net_revenue_kes`), **Payment value** (sum of `gpv_kes`), **Successful payments** (sum of `payments`) and **Sign-ups** (sum of `signups`). Give them clear titles with "KES".
4. **Trend:** add a **column chart** with dimension `month` and metric sum of `net_revenue_kes`, sorted by `month` ascending. Title it with the finding (for example "Net revenue rose to June, then fell"). The months sort correctly as text, so no date field is needed.
5. **Breakdowns:** add a **bar chart** of net revenue by `channel` and another by `county`, both sorted largest first with data labels on. Add a **table** with `county` and `channel` as dimensions and net revenue and `active_users` as metrics (use it with one month selected).
6. **Filter controls:** add **drop-down list** controls for `month`, `county` and `channel`. Place them at the top.
7. **Style:** grey bars with one accent colour, chart titles that state the finding, units in the titles, and no pie charts.
8. **Share:** click **Share**, then **Manage access**, choose **Anyone with the link can view**, copy the link into the `README.md`, and check that the data source uses **Owner's credentials**. Open the link in a private window.
9. **Screenshots:** save a full-dashboard screenshot as `reports/dashboard.png` (and one with a filter applied).

## Check your dashboard against the notebook

With no filter applied the dashboard should show:

| Item | Expected value |
|---|---|
| Net revenue | KES 1,868,194 |
| Payment value | KES 152,465,205 |
| Successful payments | 115,175 |
| Sign-ups | 8,000 |
| Net revenue by month (Jan to Oct, KES) | 01: 33,018 / 02: 89,193 / 03: 146,640 / 04: 189,702 / 05: 237,544 / 06: 279,146 / 07: 275,821 / 08: 249,450 / 09: 216,642 / 10: 151,038 |
| Net revenue by channel (KES) | Referral: 684,055 / Search: 464,239 / Agent: 405,979 / Social: 313,921 |
| Net revenue by county (KES) | Nairobi: 635,456 / Kiambu: 207,462 / Mombasa: 205,715 / Nakuru: 200,169 / Kisumu: 178,689 / Uasin Gishu: 153,157 / Machakos: 124,378 / Nyeri: 105,838 / Unknown: 57,331 |
| Active users, September only | 3,330 |

If a number differs, the usual causes are a filter left on or a field imported as text.

*October is a partial month (the data stops on 24 October), so its totals are lower than a full month.*

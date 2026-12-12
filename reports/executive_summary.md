# PesaPap growth analytics: executive summary

**Prepared for:** the Head of Growth, PesaPap  |  **Data to:** 24 October 2026 (extract date; synthetic data)  |  **Track B: Fintech and Mobile Money**

## Big Idea

**PesaPap is paying to acquire the wrong mix of users and then losing them too early.** Referral sign-ups earn about 2.7 times what Social sign-ups earn and stay far longer, while the Agent channel costs more than it returns. Moving money toward the channels that keep their users, and fixing early retention where users leak away, would raise profit without raising total acquisition spend.

## Key findings

1. **Acquisition pays for itself overall, but not everywhere.** PesaPap earned KES 1.87M in net revenue from KES 152M of payments, 1.2 times what it spent acquiring users. By channel the payback ranges from **1.6x (Referral) to 0.82x (Agent)**: Agent has lost about KES 88,374 on 1,545 sign-ups.
2. **Retention differs enormously by channel.** 75% of Referral users are still paying 61 to 90 days after signing up against 40% of Social users, a gap of 34 percentage points (95% CI 31 to 37). The channel effect on retention is large and statistically clear (chi-square p < 0.001, Cramer's V = 0.26).
3. **Churn is concentrated in Social and in Mombasa.** Overall 53% of paying users have gone quiet for 30+ days. Mombasa's churn is 64% against 51% in the other counties (difference 12.7 points, 95% CI 9.2 to 16.2), and the gap holds within every channel.
4. **Revenue depends on a core of loyal users.** "Champions" are 35% of users and earn 68% of net revenue; the top 10% of users earn 41%. 20% of sign-ups never paid at all.
5. **Activity has fallen since Jun 2026.** Monthly active users went from a peak of 4,419 to 3,330 in Sep 2026 (25% lower). There are no sign-ups after June in the data, so this shows how fast existing users leave, not a drop in acquisition performance.

## Recommendations

| # | Recommendation | Quantified impact | How to test it |
|---|---|---|---|
| 1 | **Shift acquisition spend from Agent to Referral** (in stages) | About **KES 189,600** more profit for every 1,000 sign-ups moved | Raise the referral reward for one month in two counties and compare payback with a control |
| 2 | **Fix the first months for Social users and for Mombasa** | A 10-point gain in Social day-90 retention is worth about **KES 56,023**; bringing Mombasa to the other counties' churn level about **KES 26,131** | Randomly offer an onboarding nudge sequence to half of new Social users and compare day-90 retention |
| 3 | **Win back the 829 "Loyal, cooling" users before they become "At risk"** | They hold KES 250,906 of net revenue; each 10% reactivated protects about **KES 25,091** | Send an offer to half of them and compare reactivation after 30 days |

## Business impact

- **Recommendation 1 is the one with a clear profit figure:** about **KES 189,600** of extra profit (net revenue minus acquisition cost) for every 1,000 sign-ups moved from Agent to Referral, and it needs no extra budget because Referral also costs less per sign-up (KES 220 against KES 320).
- **Recommendations 2 and 3 protect revenue from users already acquired.** Together they put about **KES 132,335** of net revenue at stake in a first round (a 10-point Social retention gain, Mombasa at the other counties' churn level, and 20% of cooling users won back). These are revenue, not profit, and they overlap (Mombasa has many Social users), so they should be read as the size of each opportunity and not added to recommendation 1.
- **Scale:** all figures are for this sample of 8,000 sign-ups, so they are best read as the size of the prize per 1,000 users, not a forecast.

## Limitations

- **Synthetic data.** The data was generated with behaviour that differs by channel and county, so the analysis demonstrates the method; the findings must be re-checked on real PesaPap data before money moves.
- **Assumptions.** Fee percentages by product and cost per sign-up by channel are assumptions. They change the money figures (for example Agent's loss) but not the retention and churn findings.
- **Association, not causation.** Users were not randomly assigned to channels or counties, so differences may reflect who each channel attracts. Each recommendation therefore comes with a controlled test.
- **Cleaning.** 4,032 payment records (3.2%) were quarantined and 1,489 duplicates removed; reported values are conservative.
- **Definitions.** "Churn" means no successful payment in 30 days, which can overstate churn for users who pay monthly. 112 accounts share a phone number and are counted as separate users.

*Privacy: phone numbers were replaced by a keyed hash before analysis, and all published outputs are aggregated; see `data/README.md`.*

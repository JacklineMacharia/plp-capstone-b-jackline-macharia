# Presentation notes: ten minutes (seven of story, three of code) plus five of questions

**Slides:** `reports/slides.pdf` (ten slides; each has speaker notes in `slides.pptx`). **Practise with a timer.**

## Part 1: The story (7 minutes, about 6:45 as written)

| Slide | Time | What to say |
|---|---|---|
| 1 Title | 0:20 | "PesaPap is paying to acquire the wrong mix of users and losing them too early. In seven minutes I will show where and what to do." |
| 2 The question | 0:35 | Stakeholder: the Head of Growth. Decision: where to put acquisition budget and retention effort. Four questions. |
| 3 The data | 0:35 | "The data is synthetic: 8,000 users, 125,635 payment records. Phone numbers were hashed and dropped before analysis, and everything I publish is aggregated." |
| 4 Data quality | 0:40 | Six-dimension audit found problems in every dimension. 1,489 duplicates removed, 4,032 impossible rows quarantined with a reason. "96% usable." |
| 5 Scorecard | 0:35 | Overall profitable (1.2x payback) but 53% of paying users have gone quiet. |
| 6 Channels | 0:55 | Referral earns 2.7x what Social earns. Agent loses money because of its cost. |
| 7 Retention | 0:55 | 75% vs 40% at day 90; chi-square test, large effect. Cohorts: grey cells are incomplete months, not churn. |
| 8 Churn | 0:45 | Mombasa 64% vs 51%; gap holds within every channel. Cause is not in the data. |
| 9 Recommendations | 1:00 | Three recommendations, each with an impact and a test. Say that figures assume today's patterns continue. |
| 10 Limitations | 0:25 | Synthetic data, assumptions, association not causation, no sign-ups after June. "Questions?" |

## Part 2: Live code walk-through (3 minutes)

Have the three notebooks open and already run. Show **three moments**, one minute each.

1. **Cleaning pipeline (notebook 01 or `src/cleaning.py`).** Show the audit table by dimension, then the cleaning log. Say: "Every rule is in code with a justification; bad rows go to a quarantine table, not the bin; phone numbers are hashed before saving." Point at the quality-gate cell that asserts no raw phone number survives.
2. **A SQL window query (`sql/queries.sql`, q4 or q8).** Show the CTE, `LAG`, and the `CASE WHEN` that flags partial months. Say: "The last month is partial, so growth uses revenue per day; the cohort query flags incomplete cells."
3. **A statistical test (notebook 03, section 7).** Show the chi-square cell: hypotheses, test choice (yes/no outcome, four independent groups), result, effect size, and the pairwise confidence intervals. Say: "With 8,000 users any gap is significant, so I report the size (Cramer's V) and intervals, and I do not claim cause."

## Questions to expect, with short answers

1. **Is this real data?** No, it is synthetic, generated with differences by channel and county. The value is the method and the pipeline, which would run unchanged on real data.
2. **Why did you exclude those transactions?** They are impossible (before signup, future-dated, no usable amount, broken link). They are quarantined with a reason, not deleted, and the log shows how many.
3. **How do you know Referral causes better retention?** I do not. Users are not randomly assigned to channels. I recommend a controlled test (for example a referral-reward test in two counties).
4. **What are the assumptions?** Fee percentage by product and cost per sign-up by channel. They change the money figures (for example Agent's loss) but not the retention or churn findings.
5. **Why chi-square and Kruskal-Wallis?** Retention is a yes/no outcome in four groups (chi-square). Revenue per user is heavily skewed, so I compare distributions without assuming normality (Kruskal-Wallis).
6. **Why is the p-value not enough?** With 8,000 users tiny differences are significant, so I also report effect sizes and confidence intervals.
7. **Did you correct for multiple comparisons?** Yes, a Bonferroni correction for the six pairwise channel comparisons.
8. **Why is activity falling?** There are no sign-ups after June in the data, so activity can only fall; it shows how fast existing users leave, not weaker acquisition.
9. **How did you protect privacy?** Phone numbers are hashed with a keyed hash (HMAC-SHA256) and dropped before saving; outputs are aggregated; groups under 30 are suppressed; no IDs are published.
10. **What would you do next?** Run the referral and onboarding tests, add real cost data, and refresh the dashboard monthly.

## Before Demo Day

- [ ] Log in ten minutes early; test screen share and audio.
- [ ] Open `slides.pdf`, the three notebooks (already run), `sql/queries.sql` and the dashboard link.
- [ ] Rehearse once with a timer: 7 minutes of story, then 3 minutes of code.
- [ ] Post your repository link, dashboard link and slides on the PLP LMS.

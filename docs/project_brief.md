# Project brief: PesaPap growth analytics

**Track:** B, Fintech and Mobile Money  |  **Analyst:** Jackline Nyambura Macharia  |  **Status:** ready for instructor sign-off (Day 1)

## Stakeholder

The **Head of Growth at PesaPap**, a Kenyan digital-payments start-up that sells airtime, bill payment, person-to-person transfers and merchant payments through a mobile app. She owns the acquisition budget and the retention programme and reports to the CEO.

## Business problem

PesaPap has grown quickly, but nobody has had time to look properly at *which users are worth acquiring and why users leave*. The growth team spends money on four acquisition channels (Referral, Social, Agent, Search) in eight counties, and does not know which spend pays back or where churn is concentrated.

## Decision this project informs

**Where should PesaPap put its acquisition budget and its retention effort next?** Concretely: which channels to fund or cut, and which groups of users to target with a retention programme.

## Analytical questions

1. **Channel value:** which acquisition channels bring users who earn more net revenue than they cost to acquire?
2. **Churn:** where is churn concentrated, by county and by channel, and are the differences real or chance?
3. **Retention over time:** how loyal are users from the month they sign up (cohorts), and how is activity trending?
4. **User value:** which users matter most (RFM segments, revenue concentration), and who is slipping away?
5. **Evidence:** do channels differ in day-90 retention and in revenue per sign-up (statistical tests)?

## Success criteria

- A **KPI scorecard** with precise definitions that the Head of Growth can reuse.
- A **ranked view of the four channels** on payback (net revenue per sign-up divided by cost per sign-up).
- At least one **statistical test with a correct interpretation** for each of questions 2 and 5.
- **Three recommendations, each with a quantified impact** and a way to test it.
- Everything **reproducible**: a reviewer can clone the repository, install the requirements and re-run every notebook.
- Personal data (phone numbers) **pseudonymised**, and published outputs aggregated so no individual can be identified.

## Data

Synthetic extended PesaPap data (8,000 users, about 125,000 payment records, Jan to Oct 2026) from `data/generate_data.py`, as suggested for Track B. Fee percentages and cost per sign-up are assumptions. See `data/README.md`.

## Deliverables

Reusable cleaning module, three notebooks, SQL queries, executive summary, visual report, slides, filterable Excel summary and a Looker Studio dashboard.

## Instructor sign-off

- [ ] Track and dataset approved  |  Instructor: ______________________  |  Date: ____________

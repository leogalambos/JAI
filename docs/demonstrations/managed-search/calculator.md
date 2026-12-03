# Internal bid workbook

The supplier's Bid Sponsor, Estimation Lead, Resource Manager and finance team use this workbook to compare delivery choices before committing capacity or price. It connects planned role-days to capacity, labour, change and operating charges, margin and cash timing. The published values are fictional.

[Open the interactive browser workbook](workbook.html){ .md-button .md-button--primary }
[Download the exercise spreadsheet (.xlsx)](acme-bid-model.xlsx){ .md-button }

The browser opens the reviewed assumptions from the run. Use the six tabs to follow the calculations, change inputs and restore the baseline. Changes stay on the page. The spreadsheet is an optional copy with the original formulas and stored results. Its operating horizon is fixed at twelve months in the cash-flow sheet. The browser rebuilds the cash schedule for the operating horizon you select.

| Sheet | Who uses it and what to look for |
| --- | --- |
| **Readme** | The Bid Sponsor and reviewer check the timing units, price rounding, invoice timing, assumptions and exclusions. |
| **Inputs** | Estimation, finance and resource leads edit role rates and availability, target margin, reserve, platform and pilot costs, nominal FTE, stress and support assumptions. Delivery platform and other RTB cost are separate fields, as in the workbook. |
| **Delivery** | The Delivery Lead edits role-days by month and checks labour cost and role headroom. Headroom is the smallest allowance left across the five roles. A negative value marks a shortage. |
| **Options** | The Bid Sponsor sees duration, person-days, peak FTE, labour and the one-time Change the Business (CTB) price for each option. |
| **Prices** | Pricing and commercial assurance compare the six rollout and support combinations. Monthly Run the Business (RTB), the comparable total, base margin and downside margin have separate columns. |
| **Cash flow** | Finance selects a delivery option and a support tier. Monthly invoices, receipts, supplier costs and cumulative cash show the difference between billing and collection. |

## Try the exercise's capacity shock

In **Inputs**, reduce Engineer availability from 16 to 14 effective days per month. In **Delivery**, Option A then shows a two-day shortage in months 3 and 4. Option B shows a one-day shortage in month 3. Option C stays within the revised engineering cap. The run's stress check reduced **only A's month 3 allocation cap**, from 128 to 112 hours. In the browser, editing a role cap changes every period and option. To explore mitigation, edit the affected role-days in **Delivery** and inspect the resulting labour costs and prices. Changing role-days alone does not establish that the revised work can still meet the scope and schedule.

Select **Restore reviewed inputs** to return to the reviewed comparison basis for this demonstration, then open **Prices**. The baseline uses 12 operating months and excludes tax.

| Option | Delivery periods | Person-days | Peak FTE | CTB (EUR) | Total with S1 (EUR) | Total with S2 (EUR) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A · accelerated | 4 | 185 | 2.80 | 182,022.40 | 240,262.48 | 295,302.40 |
| B · standard staged | 5 | 199 | 2.20 | 196,074.67 | 254,314.75 | 309,354.67 |
| C · sequential | 6 | 203 | 1.95 | 201,868.80 | 260,108.88 | 315,148.80 |

S1 business-hours support is EUR 4,853.34 per month. S2 extended hours by arrangement is EUR 9,440.00 per month. In **Cash flow**, CTB is invoiced against three milestones at 20%, 30% and the balance. RTB starts after the full handover. The model collects each invoice one period later.

The workbook can expose a cost or capacity assumption for review. The case still requires supported estimates, confirmed staffing and coverage, and a separate decision to issue the bid. See the [decision pack](decision-pack.md), [client proposal](proposal.md) and [executive summary](summary.md).

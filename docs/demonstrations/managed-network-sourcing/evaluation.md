# Bid evaluation and sensitivity

The Procurement Authority and evaluation panel use this page to compare like-for-like offers. The three-year cost is setup plus three annual payments plus the exit allowance, in EUR. The supplied technical scores are fixture values. The evaluation uses **45% technical fit, 35% cost and 20% exit readiness**.

Cost points before weighting equal the cheapest total in the same scenario divided by the bid's total, multiplied by 100. Exit readiness has four equal checks: export specification, receiving evidence, return deadline and binding cap. The fictional response grid awards full, half or zero credit per check. Missing evidence earns zero.

| Bid | Setup EUR | Annual EUR | Exit allowance EUR | Three-year EUR | Technical | Exit readiness | Weighted base |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| A | 24,000 | 18,000 | 9,000 | 87,000 | 80 | 75 | 84.59 |
| B | 19,000 | 21,000 | 18,000 | 100,000 | 87 | 50 | 78.38 |
| C | 30,000 | 16,000 | 5,500 | 83,500 | 78 | 87.5 | 87.60 |

A had evidence for the export format, receiving method and return deadline, with no cap evidence. B also lacked receiving evidence. C had the same three full checks as A and received half credit for the cap criterion in the fictional grid. The exercise supplies no draft or binding cap terms.

For C the base calculation is 78 × 0.45 + 100 × 0.35 + 87.5 × 0.20 = **87.60 points**. Adding EUR 16,000 to C's exit allowance makes A the cheapest and changes cost points for all bids.

| Bid | Stressed three-year EUR | Weighted stress score | Rank |
| --- | ---: | ---: | ---: |
| A | 87,000 | 86.00 | 1 |
| C | 99,500 | 83.20 | 2 |
| B | 100,000 | 79.60 | 3 |

![Weighted bid scores under initial allowances and a 16,000 euro exit surcharge for C](bid-sensitivity.png)

Holding all other inputs fixed, A and C tie at approximately **EUR 7,667.66** additional cost for C above its EUR 5,500 allowance. This is a ranking sensitivity, not a recommended commercial cap. If prices, criteria or evidence change, recompute all bids on the same basis. See the [decision and negotiation record](decision.md).

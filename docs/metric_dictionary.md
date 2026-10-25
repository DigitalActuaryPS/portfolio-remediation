# Metric dictionary and accounting-basis limitations

Approved definitions. Anything not listed here is not reported as a result. Values are for the validated 2003 cohort (C1), 32,111 policy-year records.

| Metric | Definition | 2003 value | Basis and limits |
|---|---|---:|---|
| Recorded annual premium | `PremTot`, annual-basis premium per policy-year record | 421.8 avg | Not earned premium. Exposure duration unknown. Currency not stated in source. |
| Claims count per recorded policy-year | Sum of the six guarantee counts per policy-year record | 0.1412 | A frequency proxy. Not an annualised exposure-based frequency. |
| Observed claim payments | Sum of `Payment` for claims occurring in the year | 5,496,932 | Paid to an unknown date. Not ultimate. No reserves, no IBNR. |
| Average observed payment | Observed payments / claims | 1,212 (median 412) | Includes 169 zero payments. |
| Claims payment per recorded policy-year | Observed payments / policy-year records | 171.2 | Annual-policy-year proxy. |
| Premium per recorded policy-year | `PremTot` / records | 421.8 | As above. |
| Indicative payment-to-premium ratio | Observed payments / `PremTot` | 40.6% | NOT a loss ratio. Numerator is paid-to-date, denominator is annual-basis written. Used only to rank and sense-check. |
| Claims-testable premium (headline basis) | `PremTot` minus `PremLegal`, `PremServ`, `PremAcc1`, `PremAcc2` | 10,629,252 total (78.5% of premium) | Legal and service (14.9% of premium) have no claim guarantee. Acc1 and Acc2 show no claim linkage in the cover-holding test below. Premium whose claims cannot be observed is removed so it cannot flatter the adequacy test. Two wider bases are shown as sensitivities in S10. |
| Capped observed payment | `Payment` capped per claim at 30,000 | 4,612,280 | Excess over the cap (884,652) is handled by a portfolio load, not segment by segment. |
| Technical expected loss cost | Model prediction of annual claims cost per policy-year (S09) | n/a until S09 | Model output, conditional on the data. |
| Conditional technical premium | (Expected cost x development factor + fixed expense) / (1 - commission - variable expense - target margin) (S11) | n/a until S11 | Synthetic loadings. Conditional on paid-to-date data. |
| Conditional technical rate adequacy | Conditional technical premium / claims-covered premium minus 1 | n/a until S11 | Positive means a premium shortfall under the stated assumptions. |
| Scenario underwriting margin | 1 - (claims + commission + expenses) / premium in a forward scenario (S14) | n/a until S14 | A scenario result with synthetic assumptions, not a historical result. |

## Rules that follow from the limits

1. Annual premium is never called earned premium.
2. Observed payments over annual premium is called an indicative payment-to-premium ratio, never a loss ratio.
3. Frequency is "claims per recorded policy-year". A Poisson model with no exposure offset is reported as a model of that proxy.
4. IBNR is not estimated. A development factor is an explicit synthetic assumption (config/assumptions.yaml).
5. Multi-vehicle policies: one policy stem can hold several IDpol. Each IDpol is treated as one risk, and splits group by stem.

## Cover-holding test (which premium component belongs to which guarantee)

Claim frequency among holders of each premium component versus non-holders, 2003 validated cohort. The table is `outputs/tables/s05_cover_holding_test.csv`.

| guarantee | component | holders | freq_holders | freq_non_holders | lift | pct_of_guarantee_claims_on_holders |
|---|---|---|---|---|---|---|
| Damage | PremWindscreen | 27,640 | 0.016 | 0.002 | 8.816 | 98.198 |
| Damage | PremDamAll | 15,974 | 0.026 | 0.002 | 16.241 | 94.144 |
| Damage | PremFire | 23,086 | 0.019 | 0.002 | 12.007 | 96.847 |
| Damage | PremAcc1 | 12,099 | 0.013 | 0.014 | 0.950 | 36.486 |
| Damage | PremAcc2 | 9,698 | 0.015 | 0.013 | 1.109 | 32.432 |
| Damage | PremTheft | 22,962 | 0.019 | 0.002 | 10.658 | 96.396 |
| Fire | PremWindscreen | 27,640 | 0.000 | 0.000 | 1.779 | 91.667 |
| Fire | PremDamAll | 15,974 | 0.001 | 0.000 | 2.020 | 66.667 |
| Fire | PremFire | 23,086 | 0.000 | 0.000 | 4.300 | 91.667 |
| Fire | PremAcc1 | 12,099 | 0.000 | 0.000 | 1.181 | 41.667 |
| Fire | PremAcc2 | 9,698 | 0.000 | 0.000 | 0.770 | 25.000 |
| Fire | PremTheft | 22,962 | 0.000 | 0.000 | 4.383 | 91.667 |
| Theft | PremWindscreen | 27,640 | 0.009 | 0.001 | 13.102 | 98.780 |
| Theft | PremDamAll | 15,974 | 0.011 | 0.005 | 2.303 | 69.512 |
| Theft | PremFire | 23,086 | 0.010 | 0.001 | 13.347 | 97.154 |
| Theft | PremAcc1 | 12,099 | 0.008 | 0.008 | 1.041 | 38.618 |
| Theft | PremAcc2 | 9,698 | 0.010 | 0.007 | 1.405 | 37.805 |
| Theft | PremTheft | 22,962 | 0.010 | 0.001 | 13.604 | 97.154 |
| Windscreen | PremWindscreen | 27,640 | 0.057 | 0.002 | 28.146 | 99.429 |
| Windscreen | PremDamAll | 15,974 | 0.057 | 0.041 | 1.386 | 57.841 |
| Windscreen | PremFire | 23,086 | 0.057 | 0.028 | 2.024 | 83.810 |
| Windscreen | PremAcc1 | 12,099 | 0.048 | 0.050 | 0.964 | 36.825 |
| Windscreen | PremAcc2 | 9,698 | 0.049 | 0.049 | 1.007 | 30.349 |
| Windscreen | PremTheft | 22,962 | 0.057 | 0.029 | 1.988 | 83.302 |

Reading: Damage claims sit on `PremDamAll` holders (lift 16.2); `PremAcc1` and `PremAcc2` holders show a lift of at most 1.1 for Damage, so those two components are not treated as damage cover and are not mapped to a guarantee. Legal and service components have no matching claim guarantee. The premium-to-guarantee mapping is concluded in S10.

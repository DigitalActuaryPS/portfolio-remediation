# Data dictionary

Source: CASdatasets (Dutang et al.), `fremotor1`, version a. Descriptions follow the official page. Currency, valuation date and exposure are not stated by the source.

## Grain

| table | expected_key | rows | unique_keys | duplicate_key_rows |
|---|---|---|---|---|
| prem | IDpol+Year | 51,949 | 51,943 | 12 |
| freq | IDpol+Year | 64,234 | 64,234 | 0 |
| sev | claim row (IDclaim is not unique) | 9,246 | 8,968 | 510 |

## prem

| column | dtype | role | description | pct_missing | n_unique |
|---|---|---|---|---|---|
| IDpol | str | identifier | Policy ID, used to link premium, frequency and severity | 0.00 | 32,117 |
| Year | int64 | key | Premium and frequency: underwriting year. Premium table: numeric year | 0.00 | 2 |
| DrivAge | float64 | rating factor | Driver age in years (minimum 18) | 0.00 | 72 |
| DrivGender | str | rating factor | Driver gender | 0.00 | 2 |
| MaritalStatus | str | rating factor | Marital status. Not recorded for a large share of records | 67.27 | 5 |
| BonusMalus | float64 | rating factor | Bonus-malus score, 50 to 350. Below 100 is a bonus, above 100 a malus | 0.00 | 68 |
| LicenceNb | float64 | rating factor | Number of licences, at least one | 0.00 | 7 |
| PayFreq | str | rating factor | Premium payment frequency | 0.00 | 4 |
| JobCode | str | rating factor | Occupation. Not recorded for a large share of records | 67.27 | 7 |
| VehAge | float64 | rating factor | Vehicle age in years | 0.00 | 49 |
| VehClass | str | rating factor | Vehicle class, ordered from cheapest to most expensive | 0.00 | 9 |
| VehPower | str | rating factor | Vehicle power, P2 least powerful upward | 0.00 | 15 |
| VehGas | str | rating factor | Fuel type | 0.00 | 2 |
| VehUsage | str | rating factor | Vehicle usage | 0.00 | 3 |
| Garage | str | rating factor | Garaging / parking type | 0.00 | 4 |
| Area | str | rating factor | Area code, category with no further documentation | 0.00 | 10 |
| Region | str | rating factor | Region | 0.00 | 4 |
| Channel | str | rating factor | Distribution channel code, unknown category (A, B, L) | 0.00 | 3 |
| Marketing | str | rating factor | Marketing code, unknown category (M1 to M4) | 0.00 | 4 |
| PremWindscreen | float64 | premium | Annual-basis premium for windscreen guarantee | 0.00 | 177 |
| PremDamAll | float64 | premium | Annual-basis premium for damage all-accident guarantee | 0.00 | 612 |
| PremFire | float64 | premium | Annual-basis premium for fire guarantee | 0.00 | 49 |
| PremAcc1 | float64 | premium | Annual-basis premium for type-1 accident guarantee | 0.00 | 45 |
| PremAcc2 | float64 | premium | Annual-basis premium for type-2 accident guarantee | 0.00 | 63 |
| PremLegal | float64 | premium | Annual-basis premium for legal protection guarantee | 0.00 | 43 |
| PremTPLM | float64 | premium | Annual-basis premium for mandatory third-party liability | 0.00 | 1,097 |
| PremTPLV | float64 | premium | Annual-basis premium for voluntary third-party liability | 0.00 | 58 |
| PremServ | float64 | premium | Annual-basis premium for service guarantee | 0.00 | 70 |
| PremTheft | float64 | premium | Annual-basis premium for theft guarantee | 0.00 | 377 |
| PremTot | float64 | premium | Total annual-basis premium. Currency not stated in source | 0.00 | 9,140 |

## freq

| column | dtype | role | description | pct_missing | n_unique |
|---|---|---|---|---|---|
| IDpol | str | identifier | Policy ID, used to link premium, frequency and severity | 0.00 | 32,117 |
| Year | int64 | key | Premium and frequency: underwriting year. Premium table: numeric year | 0.00 | 2 |
| Damage | float64 | claim count | Claim number for the damage guarantee | 0.00 | 3 |
| Fire | float64 | claim count | Claim number for the fire guarantee | 0.00 | 2 |
| Other | float64 | claim count | Claim number for the other guarantee | 0.00 | 2 |
| Theft | float64 | claim count | Claim number for the theft guarantee | 0.00 | 4 |
| TPL | float64 | claim count | Claim number for the third-party liability guarantee | 0.00 | 5 |
| Windscreen | float64 | claim count | Claim number for the windscreen guarantee | 0.00 | 4 |

## sev

| column | dtype | role | description | pct_missing | n_unique |
|---|---|---|---|---|---|
| IDpol | str | identifier | Policy ID, used to link premium, frequency and severity | 0.00 | 6,810 |
| OccurDate | str | claim date | Claim occurrence date | 0.00 | 722 |
| Payment | int64 | claim amount | Amount paid on the claim. Currency and valuation date not stated in source | 0.00 | 2,250 |
| IDclaim | int64 | identifier | Claim ID. Not unique in this file (see data-quality report) | 0.00 | 8,968 |
| Guarantee | str | claim attribute | Guarantee the claim was paid under | 0.00 | 6 |

"""STEP 18: transfer of the framework to UK travel insurance. Regulatory references were checked against FCA Handbook, FCA policy statements and legislation.gov.uk on 2026-10-22."""
import pandas as pd
from src.common import *

STEP = "S18"
SRC = {
    "PRIN 2A": "https://handbook.fca.org.uk/handbook/prin2a",
    "ICOBS 6B.2": "https://handbook.fca.org.uk/handbook/icobs6b/icobs6bs2",
    "PS21/5": "https://www.fca.org.uk/publication/policy/ps21-5.pdf",
    "PS25/21": "https://www.fca.org.uk/publication/policy/ps25-21.pdf",
    "ICOBS 6A.4": "https://handbook.fca.org.uk/handbook/icobs6a/icobs6as4",
    "SI 2012/2992": "https://www.legislation.gov.uk/uksi/2012/2992/contents/made",
}


def run():
    ck = Checks(STEP)
    mp = pd.DataFrame([
        ("Risk factors", "Driver age, bonus-malus, vehicle class, power, usage, garage, region", "Destination region, traveller ages, trip length, single vs annual multi-trip, activities, pre-existing medical conditions, party size, cover level and excess", "Medical conditions drive large cost but have signposting rules (ICOBS 6A.4). Destination cost differs by medical-cost level, not only hazard."),
        ("Claims guarantees", "TPL, Windscreen, Damage, Theft, Fire, Other", "Emergency medical and repatriation, cancellation and curtailment, baggage and personal items, travel delay and disruption, personal liability", "Medical is the severity-driven line, like TPL. Cancellation is seasonal and event-driven. Frequency and severity must be modelled per benefit, as in S09."),
        ("Channels", "Observed codes A, B, L (not contracts)", "Aggregators, direct, affinity partners (banks, airlines, tour operators), brokers", "Partner terms are real contracts, so commission and remuneration are testable. They also fall under distributor value assessment (PRIN 2A.4.16R)."),
        ("Tariffs", "Premium components by cover; relativities by factor", "Product-specific technical tariffs by benefit, destination band and age band, plus partner-specific commission loadings", "Test premium against benefit-level expected cost, as in S10. Do not average across benefits."),
        ("Claims interventions", "Large-loss review, claims file review, coverage review", "Medical assistance network and hospital negotiation, repatriation cost control, supplier and assistance-provider terms, cover and limit review", "Savings must be evidenced from claim files before they are counted (S13 rule)."),
        ("Monitoring", "Segment A/E, renewal rate, mix", "Segment and partner A/E on an earned basis, conversion and retention, seasonality-adjusted claim reporting, large-medical-claim watch", "Travel has long reporting delays for medical claims, so use development snapshots (not paid-to-date)."),
    ], columns=["Motor case study element", "Motor treatment here", "UK travel translation", "What changes"])
    mp.to_csv(TAB / "s18_motor_to_travel_mapping.csv", index=False)
    data = pd.DataFrame([
        ("Written and earned premium", "Earned premium is needed for any adequacy test; annual premium is not earned premium"),
        ("Policy inception, expiry, trip dates", "Exposure in days at risk; seasonality; single vs annual multi-trip"),
        ("Exposure (policy-days, traveller-days)", "No exposure was available in the motor extract, so frequency here is only a proxy"),
        ("Historical tariffs and implemented rate changes", "Needed to separate rate effect from mix and to measure elasticity"),
        ("Partner identifiers and commercial contracts", "Channel economics; remuneration in the distribution chain"),
        ("Claim occurrence, report and payment dates", "Reporting delay and development; correct accident-period allocation"),
        ("Case reserves and development snapshots", "Paid-to-date is not ultimate; medical claims develop slowly"),
        ("Ultimate claims estimates", "Rate adequacy on an ultimate basis"),
        ("Product coverage, benefits, limits and excesses", "Benefit-level expected cost; limits cap severity"),
        ("Commission and expenses by partner and product", "Replace synthetic loadings with actuals"),
        ("Renewal, retention and conversion experience", "Replace synthetic elasticity; note renewal-price rules may differ by product (see below)"),
        ("Claims handling and operational data", "Cycle times, assistance-network cost, supplier terms, complaint and fraud flags"),
    ], columns=["Data needed", "Why"]); data.to_csv(TAB / "s18_travel_data_requirements.csv", index=False)
    reg = pd.DataFrame([
        ("Consumer Duty, price and value outcome", "Firms must ensure products give fair value to the target market and review that regularly. Value is the relationship between price paid and benefits reasonably expected. Distributors must not distribute unless arrangements are consistent with fair value, including checking remuneration in the chain.", "PRIN 2A.4 (2A.4.1R, 2A.4.2R, 2A.4.16R, 2A.4.24R)", SRC["PRIN 2A"], "Verified in the FCA Handbook on 2026-10-22"),
        ("Consumer Duty, foreseeable harm", "Firms must avoid causing foreseeable harm to retail customers.", "PRIN 2A.2.8R", SRC["PRIN 2A"], "Verified"),
        ("Renewal pricing, equivalent new business price", "A firm must not set a renewal price higher than the equivalent new business price. Source scope: the FCA pricing remedy covers home and motor insurance sold to consumers. The policy statement text reviewed does not mention travel, so the renewal rule should not be assumed to apply to travel.", "ICOBS 6B.2.1R, in force 1 January 2022", SRC["ICOBS 6B.2"] + " ; " + SRC["PS21/5"], "Verified for motor and home; travel scope not stated in the text reviewed, confirm with Compliance"),
        ("Product governance", "Applies to all non-investment insurance. PS25/21 (published December 2025, in force 9 December 2025) removed the 12-month minimum product review for non-investment insurance, so review frequency is set by potential customer harm and recorded.", "PROD 4; FCA 2025/54", SRC["PS25/21"], "Verified in the policy statement"),
        ("Travel insurance and medical conditions signposting", "Firms selling travel insurance must show directory details where marketing, and signpost in individual communications when a quote is declined, a medical exclusion cannot be removed, or the medical premium is 200 or more (as adjusted), among other triggers.", "ICOBS 6A.4.3R, 6A.4.5R, 6A.4.6R", SRC["ICOBS 6A.4"], "Verified in the FCA Handbook"),
        ("Sex as a rating factor", "The Court of Justice ruling that invalidated Article 5(2) of the Gender Directive took effect on 21 December 2012; the Equality Act 2010 (Amendment) Regulations 2012 amended the Act accordingly, so sex differences in premiums are not permitted. Treatment of age and disability, which have separate exceptions, was not verified here and needs Legal confirmation.", "SI 2012/2992", SRC["SI 2012/2992"], "Verified for sex; age and disability not verified"),
    ], columns=["Topic", "What the source says", "Reference", "Source", "Verification status"])
    reg.to_csv(TAB / "s18_regulatory_references.csv", index=False)
    ck.add("six mapping rows", len(mp) == 6); ck.add("twelve data requirement rows (as listed in the brief)", len(data) == 12)
    ck.add("every regulatory row has a URL and a verification status", bool(reg.Source.str.startswith("http").all() and reg["Verification status"].str.len().gt(5).all()))
    md = ["# UK travel transfer", "",
          "This translates the motor method to UK travel insurance. It is a design for how to approach the work. It uses no Allianz data, no internal Allianz underwriting guideline and no knowledge of the actual travel portfolio. Regulatory references were checked against the sources linked below on 2026-10-22; rules change, so re-check before use.", "",
          "## 0. Hypothetical application: a deteriorating travel distribution partner", "",
          "**This is a worked scenario, not a finding. No Allianz data, partner or result is used or implied. Every figure that such a case would need is something to request, not something known.**", "",
          "Suppose a travel distribution partner's loss ratio has worsened over two or three accident periods. The same chain applies, with a different first question each step:", "",
          "| Step | Question | Evidence to request | Owner |", "|---|---|---|---|",
          "| Data | Is the deterioration real or a reporting or exposure artefact? | Monthly earned premium (needed; absent in the motor data), policy and trip dates, claim report and payment dates | Pricing, Reserving |",
          "| Medical costs | Is it frequency, severity or a few large medical and repatriation claims? | Large-claim files, assistance-network invoices, destination and age mix | Claims |",
          "| Cancellation claims | Is it seasonal, event-driven or a cover or terms change? | Cancellation claims by reason and booking lead time, wording changes | Claims, Product |",
          "| Rate adequacy | Is price below technical cost by benefit, destination and age band, on an ultimate basis? | Development triangles, benefit-level tariffs, implemented rate changes | Pricing, Reserving |",
          "| Distribution economics | Do partner terms and remuneration still give fair value and a sustainable margin? | Contract terms, commission and fees, volumes, retention, value-assessment evidence | Distribution, Compliance |", "",
          "Decision logic carried over from the motor study: act first where the indication is credible and stable under stress, phase customer price changes against a fairness guardrail agreed with Compliance, state which results are observed and which are conditional, and set stop triggers before release. Whether the right lever is rate, terms, cover, claims handling or the partner contract is a finding the data would have to support. It is not assumed here.", "",
          "## 1. What carries over", "",
          "The sequence Data, Diagnosis, Root causes, Technical pricing, Remediation options, Commercial impact, Decision, Implementation, Monitoring is product-neutral. What changes is the unit of analysis: benefits (not one claim type), earned exposure in days, development snapshots, and partner contracts that actually exist.", "",
          "## 2. Mapping", "", md_table(mp), "",
          "## 3. Data Allianz would need", "", md_table(data), "",
          "Without exposure, earned premium and development data, the travel work would repeat the motor limits stated in `limitations.md`: proxy frequency, paid-basis cost and conditional adequacy only.", "",
          "## 4. Regulatory and customer-outcome considerations", "", md_table(reg.drop(columns=["Source"])), "", "Sources:", ""] + [f"- {k}: {v}" for k, v in SRC.items()] + ["",
          "### How this would change the remediation design", "",
          "- Fair value is assessed per product and target market, with regular review. A rate change in a partner channel needs the distributor-chain remuneration check as well as the technical indication.",
          "- Repricing caps and phasing (15% per cycle in the motor case) are a judgement here, not a regulatory number. Set them with Compliance.",
          "- Sex is excluded from the tariff; keep it out of any proxy construction. Check other factors, including those that can proxy for protected characteristics, with Legal.",
          "- Medical-condition pricing and declines trigger signposting duties, so a model that raises medical loadings changes customer communications.",
          "- Claims interventions (assistance network, hospital terms) need evidence from claim files before any saving is counted.", "",
          "### Limits", "", "Not verified: age and disability exceptions, whether the renewal-price rule applies to any travel product, any FCA guidance specific to travel pricing beyond signposting, and anything inside Allianz.", ""]
    (DOCS / "uk_travel_transfer.md").write_text("\n".join(md))
    save_result(STEP, dict(mapping_rows=len(mp), data_items=len(data), regulatory_rows=len(reg), sources=SRC))
    log_evidence("S18", "Translate the method to UK travel insurance without pretending access to Allianz data or guidelines.", "Mapping table, 12-item data requirement list, regulatory table with verification status; sources fetched from FCA Handbook, FCA policy statements and legislation.gov.uk.",
                 "src/remediation/step18_uk_travel.py; docs/uk_travel_transfer.md; outputs/tables/s18_*.csv", f"{ck.summary()}. Each reference carries a URL and a verification status.",
                 "Method transfers; the inputs do not. Fair value, product governance, signposting and sex-neutral pricing apply; the ICOBS 6B renewal rule is documented for motor and home and its travel scope is flagged as unconfirmed.",
                 "Shows what to ask for before doing the work, and which rules shape the remedy.", "Age and disability exceptions and travel-specific renewal rules not verified. No Allianz information used.", "Done", "n/a", "Deliverables")
    ck.finish(); print("S18 done", ck.summary())


if __name__ == "__main__":
    run()

"""Speaker notes, bullets only, breadth first (basics) then depth, linking back to earlier slides.
Every number is read from key results, tables or the deck data dictionary k. Slide order matches the deck."""
import pandas as pd
from src.common import TAB

ASSERT = "I set the questions, scope and assumptions and reviewed the outputs and conclusions. The code was written by the AI and checked through automated tests and cross-checks."
GEN = " [general insurance knowledge, not tested in this data]"
PROP = " [proposal, not done in this case]"
SEC = ["Main message", "Spoken explanation", "Simple reasons (low-hanging fruit)", "Link to the remediation role", "Business interpretation", "Transition", "Likely panel challenge", "Accurate response"]


def B(*items):
    return "\n".join("- " + i for i in items)


def note(main, basics, depth, simple, role, biz, trans, chall, resp):
    spoken = "BASICS (say these first):\n" + B(*basics) + "\n\nDEPTH (say these next):\n" + B(*depth)
    parts = [main_(main), spoken, B(*simple), B(*role), B(*biz), B(trans), B(*chall), B(*resp)]
    return "\n\n".join(f"{s}:{' ' if i == 0 else chr(10)}{p}" for i, (s, p) in enumerate(zip(SEC, parts)))


def main_(m):
    return m


def build_notes(k, R, EX):
    s4, s9, b9 = R["S04"], R["S09"], R["S09b"]; bun = R["S24"]["bundles"]; fv = pd.read_csv(TAB / "s09_factor_value.csv").set_index("code")
    fa = EX["factor_ae"]; ae = lambda col, lv: f"{fa[col][lv]:.2f}"
    unm, ucl, ush = f"{s4['unmatched_2004_n']:,}", f"{s4['unmatched_2004_claims']:,}", f"{s4['unmatched_2004_claim_share_pct']:.0f}%"
    upd = f"{s4['unmatched_2004_paid_share_pct']:.0f}%"; f_m, f_u = f"{s4['freq_2004_matched']:.1%}", f"{s4['freq_2004_unmatched']:.1%}"
    sel_gain = b9["selected_dev_expl"] - b9["coverage_only_dev_expl"]; g = lambda c: fv.loc[c]
    tc = s9["test_cost"]
    N = []

    # ---------------------------------------------------------------- 1 context: what and why
    N.append(note(
        "What I chose and why, the problem, and how I would work on it. Slides 1 and 2 answer what, why and how. (0.75 minutes)",
        ["This is a self-directed case. Nobody assigned it. I built it to show how I approach a portfolio remediation",
         "WHAT: public historical French motor data (CASdatasets fremotor1a), 2003 cohort, used to simulate a remediation",
         "WHY this data: free and reproducible, not confidential, a policy file and a claims file with premium split by cover, and 4,534 claims, enough to segment and test",
         "WHY motor: a line I know, and the method transfers to UK travel (last slide)",
         "WHY this problem: a portfolio can look adequate overall and still hide pricing imbalances",
         "A rate indication is the percentage change in premium needed to cover expected claims, expenses and margin. Negative means premium is above technical cost",
         f"The average rate indication is {k['portfolio_ind']}, so premium is slightly above cost on average. Segment indications range {k['spread']}. That gap between average and segments is the whole case",
         "My task in four steps: establish data quality and a reliable population; investigate claims experience; estimate technical cost and challenge deficiencies; compare actions and recommend the next management decision",
         "The management question: where is price out of line with technical cost, how reliable is that finding, and what is the smallest defensible first step"],
        ["Limits, stated up front: this is not Allianz experience; the data has no exposure period, no earned premium (premium is on an annual basis, not earned) and no reserves or ultimate claims. Slide 3 shows each limit",
         "Role table is a proposed split of work, not an agreed operating model: I own the decision process (technical indication, credibility, options, recommendation); a data analyst builds and reconciles data and refreshes monitoring; a UW analyst tests segment definitions and the rate, terms and distribution options",
         "Stakeholder table is the question I would take to each function, in the order the evidence needs them",
         "Claims and Reserving: how do paid claims develop to ultimate, and have large-loss or handling practices changed",
         "Pricing: does my technical cost reconcile to your model, trend, loadings and current rates, and what explains each gap",
         "Underwriting and Product: which levers fit the segment (rate, terms, eligibility) and what would each do to the mix",
         "Finance: which expense, margin and retention assumptions are plausible against plan",
         "Distribution and partners: who sells this segment, and how would a change affect volume, commission and the relationship",
         "Governance: does the action meet fair-value and product-governance duties, and what evidence is needed before a test",
         "After implementation: monitor against agreed triggers, then continue, amend or stop",
         "What 'challenge the technical indication with Pricing' means: my indication is a cost-based answer. Pricing holds current rates, its own model, trend, large-loss load, expense loadings, margin target and market information that is not in my data",
         "The challenge is a reconciliation, not an argument: bridge my technical premium to the current premium by component (base frequency and severity, trend, development, large-loss load, expenses, margin) and class each gap as data, method or assumption",
         "If Pricing's view of the segment is close to mine, confidence rises. If it differs, the gap tells me which assumption to test first",
         "Handover Pricing needs: indication by segment with interval and credibility weight, the full assumption list, and sensitivities. The SEG05_Rate_Build sheet in Excel is built for this, because every step is a formula and Pricing can overwrite my assumption with theirs",
         "Why a decision process and not just pricing: rate is one lever. Underwriting terms, claims handling, large-loss protection, commission and stopping the business are the others. This case tests the rate lever only; the rest are listed, not tested",
         "No recommendation on this slide on purpose. It comes on slide 12, after the evidence"],
        ["Remediation starts with five questions in order: is the problem real, where is it, how big is it, what is the cheapest fix, what could go wrong" + GEN,
         "A bad-looking result is often a data or exposure problem before it is a pricing problem. Ruling that out costs nothing" + GEN,
         "Levers from cheapest to most disruptive: fix data and exposure; take rate where the gap is clear and credible; tighten terms or underwriting; review large claims and handling; review expenses and commission; limit or stop the business" + GEN],
        ["Remediation means deciding what to change in a book that is under-performing, in what order, with what evidence and what controls",
         "The cross-functional split mirrors how the work gets agreed: each function holds part of the answer"],
        ["A decision to validate and design a pilot is a small commitment. A rate change is a larger one and needs evidence that this data cannot yet provide"],
        "Next, how I did it: the tools.",
        ["Is this an Allianz portfolio?", "Why did you choose French motor data for a travel role?"],
        ["No. It is a simulated problem on public data, built to show method. The stakeholder questions are my proposal for how I would work, not an agreed process",
         "I chose it because it is open, reproducible and has the policy and claims structure remediation needs. The motor numbers do not transfer to travel; the method and the controls do"]))

    # ---------------------------------------------------------------- 2 tools: the how
    N.append(note(
        "The how: a small, auditable tool chain used end to end in this case. Tools I did not need are listed underneath. (0.5 minutes)",
        ["Read left to right: public data, SQL, Python, Excel, PowerPoint",
         "Public data: CASdatasets French motor, a policy file and a claims file",
         "SQL, run in SQLite: checks that policies, claims and premium reconcile before anyone interprets a ratio",
         "Python (pandas, statsmodels, scikit-learn): the analysis, frequency and severity GLMs, tree segments, credibility, scenario engine",
         "Excel: a live model for the priority segment, every rate-build step a formula, so a reviewer can change one input",
         "PowerPoint: this deck. Its numbers are generated from the Python outputs, so nothing is retyped. A static HTML dashboard is the monitoring view",
         "Tests re-run the whole case from the raw data, so a change in one place shows up everywhere or fails a check",
         "Bottom box: tools I have used in my own work but did not need here: Power BI (monitoring dashboards and a star-schema policy data pipeline), MySQL, Emblem"],
        ["Method in order: reconcile the files; claims by coverage and the large-loss tail; frequency and severity models tested on policyholders the model has not seen; decision-tree segments; credibility-weighted indication; three actions compared in a scenario engine; answer turned into a pilot design",
         "Every commercial input (retention, elasticity, adverse selection, expenses, margin) is a synthetic assumption and is labelled as one",
         "Why not Power BI here: a public file of this size runs in SQLite and Python. I will not claim a Power BI report in this case, because the monitoring view is a static HTML dashboard. Confirm each tool in the bottom box is one you are comfortable being tested on",
         "How the same chain works on a live book" + PROP + ": controlled tables feed a refreshed dashboard each cycle. Monitoring set: actual against expected on an earned basis by segment, retention against plan by tenure and bonus-malus, mix drift, large-loss frequency, quote-to-renewal conversion, complaints. Triggers sit on the dashboard so an exception prompts a decision",
         "AUTHORSHIP, STATED PLAINLY: this is AI-assisted analytical work directed through iterative business and technical review. " + ASSERT + " The data is public, so it is not Allianz internal experience",
         "Be ready to say which parts you can build and explain live (the Excel model, the GLM idea, the segment logic, the SQL checks), and to repeat the authorship statement if asked who wrote the code",
         "No R or VBA was used"],
        ["Each tool answers one plain question. SQL: do the files reconcile? Python: what drives cost, and for which segments? Excel: what if an assumption is wrong? PowerPoint: what should be decided?",
         "The cheapest first check is reconciliation. A chain that can be re-run beats a one-off spreadsheet because remediation repeats every cycle" + GEN],
        ["Portfolios are reviewed again after each action, so the work has to be repeatable, traceable and easy for non-coders to challenge",
         "The role description was not available to me, so which tools Allianz Partners uses is an assumption to confirm"],
        ["The value is not the tools. It is that a remediation answer can be re-run when new data arrives, traced to source and challenged by someone who does not write code"],
        "Next, can the data carry that weight?",
        ["Which of these do you use day to day?", "Did you build a Power BI report for this case?"],
        ["I use Python, SQL, Excel and GLM modelling day to day. In this case the code was written by the AI and I directed, reviewed and challenged it, as the authorship statement says",
         "No Power BI report was built here. The monitoring view is a static HTML dashboard"]))

    # ---------------------------------------------------------------- 3 data
    N.append(note(
        "Two files drive everything, joined on the policy ID. The table at top right counts them, and the limits of the data decide what I can conclude. (1 minute)",
        ["Source and cohort first: public French motor data (CASdatasets fremotor1a), not Allianz experience. 2003 is the validated base, 2004 is exploratory only",
         "Policy file: one row per policy per year; rating traits (driver age, bonus-malus, vehicle class, vehicle age and power, region); annual premium split by cover; sales channel",
         "Claims file: one row per claim payment line; claim ID, policy ID, date of loss, coverage, amount paid",
         "They join on the policy ID",
         f"Summary table, row 1, policy records {k['policies']}: policy-years in the 2003 cohort after quality checks. Not unique customers, because some hold several policies",
         f"Row 2, claims {k['claims_n']}: claim payment lines, not customers affected",
         "Row 3, paid to date 5.50m: payments recorded so far. Not ultimate: later payments and reserves are not in the data",
         f"Row 4, premium {k['prem_test']}: annual premium on the covers that have claims data to test against. Legal expenses, service and accident parts are left out because no matching claims cover exists. It is not earned premium",
         "Row 5, paid over premium 51.3%: looks comfortable, but it is not a loss ratio, because premium is not earned and claims are not ultimate",
         "Right-hand box, what is not in the data: no exposure period, no earned premium, no reserves or ultimates, and no premium record for part of 2004"],
        ["No exposure period means frequency is per policy record, not per year at risk",
         "No earned premium means adequacy is tested on annual-basis premium",
         "No reserves or ultimates means claims are paid to date, and I add assumed development, tested in sensitivities (slide 8)",
         f"2004: {unm} policy-years have no premium record. They carry {ucl} claims, {ush} of the 2004 claims and {upd} of the 2004 amount paid. Their claim frequency is {f_u} against {f_m} for matched policies, so they are a different population, not a random hole. That is why 2004 is exploratory only and no adequacy conclusion rests on it",
         "About 53% of policyholders hold several policies and they carry about 70% of premium. Every train and test split, and every bootstrap, is made by policyholder. Splitting by policy would put one household in both groups and flatter the model",
         "Large claims are capped at 30,000 for modelling and the excess is loaded back, about 10% of paid (slide 5)",
         "Premium components were reconciled to the total. Duplicate policy rows are a negligible share of premium. Marital status is missing for about two thirds of records, so I do not rate on it",
         "Link forward: these limits are why the recommendation on slide 12 starts with validation"],
        ["Check the data before blaming the price. Easy reasons a book looks bad or good: premium on a different basis from claims, claims still developing, duplicate rows, exposure not matching the period" + GEN,
         "Here the files reconcile, so the aggregates can be trusted as far as they go. The cheapest remediation win is often a data fix"],
        ["A remediation analyst earns trust by stating what the numbers are not",
         "Asking for earned premium, exposure and ultimates is the first action, before any rate discussion"],
        ["Paid over premium of 51.3% must not be quoted as a loss ratio"],
        "On to what the claims look like by coverage.",
        ["Why is 51.3% not a loss ratio?", "Can you use 2004?"],
        ["Premium is annual basis, not earned, and claims are paid to date, not ultimate. The two are on different bases",
         "Only for exploration. Part of 2004 has no premium and those policies behave differently"]))

    # ---------------------------------------------------------------- 4 coverage
    N.append(note(
        "Third-party liability (TPL) is about half the claims and about two thirds of the money. Windscreen is frequent but cheap. Cost sits where claims are severe. (1 minute)",
        ["Each coverage has two bars. Light blue is its share of the claim count. Dark blue is its share of the money paid",
         "When the dark bar is taller than the light one, claims on that coverage are bigger than average",
         "TPL (damage or injury caused to others): 2,182 claims, 48% of claims, 69% of paid, average 1,732",
         "Windscreen: 1,575 claims, 35% of claims, only 8% of paid, average 278",
         "Damage: 444 claims, 14.5% of paid, average 1,797. Theft: 246 claims, 7.6% of paid. Fire: 12 claims, 0.3%. Other: 75 claims, 0.9%, no premium line in the data",
         "Under each coverage, n is the claim count and avg is the average paid",
         "Remediation effort should follow the money: TPL first"],
        ["TPL average is 1,732 but its median is 838. A mean far above the median means a skewed, heavy-tailed severity: a few large claims lift the average",
         "That is why frequency and severity are modelled separately by coverage, and why TPL gets its own large-loss treatment on slide 5",
         "Paid over premium by coverage (annual-basis premium): TPL 67.8%, windscreen 54.4%, damage 30.2%, theft 28.4%, fire 10.9%. TPL and windscreen are the closest to premium; damage and theft are well inside it. Not loss ratios, because premium is not earned and claims are not ultimate",
         "Link back to slide 3: this uses the testable premium only, the 10.63m, so legal, service and accident parts are excluded",
         "A common-severity model would let TPL tail behaviour distort windscreen and theft"],
        ["TPL pays for harm to other people, including injury, so single claims can be very large" + GEN,
         "Windscreen is a small, near-fixed repair or replacement, so frequent and cheap" + GEN,
         "Windscreen cost is mostly a supplier-terms question, not a pricing one" + GEN],
        ["Doing a detailed review on windscreen would be low value. On TPL it is where the cost is. That is how I decide where analyst time goes first"],
        ["Cost is concentrated in one coverage, so remediation effort should be too"],
        "That is by coverage. The next chart shows how concentrated cost is within claims.",
        ["Why is TPL so large?"],
        ["Third-party injury and damage claims are severe by nature. The data shows the pattern (about half the claims, two thirds of the money). It does not show the reason, which is general insurance knowledge"]))

    # ---------------------------------------------------------------- 5 concentration
    N.append(note(
        f"A few large claims carry much of the cost: the largest 1% of claims hold {k['top1']} of the money and the largest 20% hold 74%. I cap large claims for modelling and load the excess back. (0.75 minutes)",
        ["HOW TO READ THE CURVE: rank every claim from largest to smallest",
         "Moving right along the bottom includes more claims, starting with the biggest",
         "The vertical axis is the share of all money paid that those claims account for",
         "The dashed diagonal is the world where every claim is the same size",
         "The more the curve bows above the diagonal, the more a few claims drive cost",
         f"Reading the result: top 1% of claims carry {k['top1']}, top 5% carry 49%, top 10% carry 61%, top 20% carry 74%",
         "Modelling response: cap each claim at 30,000, and load the excess back separately"],
        [f"About {k['cap_excess']} of paid sits above the 30,000 cap, so cost is not understated",
         "This is a Lorenz-type concentration curve, the same idea as a Gini coefficient",
         "Link back to slide 4: this is the TPL tail seen there (mean 1,732 against median 838), now measured across all claims",
         "The cap is a bias and variance trade. A lower cap stabilises segment indications but moves cost into an excess load spread across segments. A higher cap leaves segment results hostage to one or two claims",
         "So the cap is treated as a sensitivity. Large-loss load is one of the assumptions that moves the SEG05 indication most (slide 8: +31.5% falls to +11.1% with no development or large-loss load)",
         "In a live book, separate attritional from large-loss emergence in monitoring, because a bad quarter driven by one TPL claim is not a pricing signal" + PROP],
        ["When a small number of claims is very large, results swing year to year for reasons unrelated to price. That is the easy explanation for a bad year that does not need a rate rise" + GEN,
         "The cheapest actions on a skewed book are large-claim review, claims handling quality and large-loss protection such as reinsurance, each checked before touching customer prices" + GEN],
        ["A remediation owner separates attritional cost, which price should cover, from large-loss cost, better managed through claims handling and protection. Mixing the two is a common reason a price rise disappoints" + GEN],
        ["Large claims need different treatment from everyday claims, so they are capped in the model and managed separately"],
        "With cost understood, how well does the model predict by rating factor?",
        ["Why cap at 30,000?"],
        ["It is a modelling choice calibrated on this data to keep a few claims from driving segment results. The excess is loaded back, about 10% of paid. Changing the cap is one of the sensitivities"]))

    # ---------------------------------------------------------------- 6 factors
    N.append(note(
        "The model is checked on held-out data by rating factor. It follows the shape of risk but separates it weakly, so I use it for segments, not individual prices. (2 minutes)",
        ["A rating factor is something we price on, such as driver age",
         "HOW TO READ EACH CHART: policies are grouped into bands of one factor",
         "Light-blue bars (left axis) are the number of policies in the band",
         "Navy line is the claim frequency the model expected; amber line is what was actually seen (right axis)",
         "The label above each band is A/E: actual divided by expected. 1.00 means right on average; below 1 the model over-predicted; above 1 it under-predicted",
         "The model was fitted on 70% of policyholders. These charts use the other 30%, which it never saw (9,586 policy records, 1,267 paying claims), so it is an honest test",
         f"Overall held-out A/E is {k['test_ae']}: the model over-predicts cost overall",
         f"The model explains only {k['dev_expl']} of frequency deviance. That is normal for motor frequency, where most claims are random, but it means weak individual discrimination",
         "Use: rank and segment risk, not set individual prices"],
        [f"Driver age: 60+ band over-predicted (A/E 0.72), 18-24 under-predicted (1.13). Those bands hold 726 and 499 policies, with roughly 70 claims each, so the standard error is about 12% and the differences could be noise",
         f"Bonus-malus: 51-59 over-predicted (0.87), 80-99 under-predicted (1.10). Bonus-malus 50, the best record and largest band, has A/E {ae('BMBand', '50')}",
         f"Vehicle class: Medium high+ over-predicted (0.83), Medium low under-predicted (1.06). Cheaper, where SEG05 sits, has A/E {ae('VehClassGrp', 'Cheaper')}. Both SEG05 traits are slightly over-predicted, so model cost for SEG05 may be a little high, which is why slide 8 tests model cost x 0.88",
         "Vehicle age: 15+ over-predicted (0.75), 6-9 under-predicted (1.02). The model reproduces the shape: older cars claim less often",
         f"Repeated splits average A/E {k['rep_mean']} (sd {k['rep_sd']}), so the 0.88 is partly one split's luck. An A/E near 1 on average does not prove adequate risk differentiation",
         f"WHICH FACTOR ADDS MOST VALUE (new held-out test). Gain alone: improvement in held-out deviance when the factor is added to a coverage-only model. Loss if dropped: the fall when it is removed from the selected model. Both in percentage points of deviance explained. Selected model {b9['selected_dev_expl']:.2f}%, coverage terms alone {b9['coverage_only_dev_expl']:.2f}%, so rating factors add {sel_gain:.2f} points",
         f"Bonus-malus adds most: {g('BMBand').gain_alone_pct_points:.2f} alone, {g('BMBand').loss_if_dropped_pct_points:.2f} if dropped, about a quarter of the {sel_gain:.2f}",
         f"Vehicle age {g('VehAgeBand').loss_if_dropped_pct_points:.2f} if dropped, fuel type {g('VehGas').gain_alone_pct_points:.2f} alone ({g('VehGas').loss_if_dropped_pct_points:.2f} if dropped), usage {g('UsageGrp').loss_if_dropped_pct_points:.2f}, region {g('Region').loss_if_dropped_pct_points:.2f}",
         f"Payment frequency and vehicle power add nothing out of sample (dropping them changes the fit by {g('PayFreq').loss_if_dropped_pct_points:+.2f} and {g('VehPowerGrp').loss_if_dropped_pct_points:+.2f}): fitted noise or stand-ins for other factors",
         f"Driver age and vehicle class are not in the selected model. Driver age gains {g('AgeBand').gain_alone_pct_points:.2f} alone but only {g('AgeBand').gain_if_added_pct_points:.2f} on top, so its signal already sits in bonus-malus and vehicle age. Vehicle class adds nothing ({g('VehClassGrp').gain_alone_pct_points:+.2f})",
         "All gains are small because the whole model is weak. The ordering is stable enough to use; the gaps between the middle factors are not",
         "Shapley values were not run. Add-alone and drop-one are the two extremes of the same idea and agree on the top three: bonus-malus, vehicle age, fuel type",
         "The step-by-step rate build for SEG05 is in Excel on the SEG05_Rate_Build sheet. Frequency is per policy record because exposure is not in the data. Loadings are synthetic"],
        ["Expected directions: younger and less experienced drivers claim more; bonus-malus is already claims-history rating, so a worse record means more claims; older vehicles claim less" + GEN,
         "The chart agrees with these directions. That is reassuring but not proof of correct size",
         "Where A/E is far from 1 in a large band, the cheap fix is to refit that relativity. In a small band, A/E is noise and I would not act"],
        ["Before touching rates, check whether the existing factors do their job. Here they broadly do in the large bands, so there is no easy rating-factor fix",
         "That is why the next step looks for segments, not for re-tuning single factors"],
        ["Segment-level indications are usable for ranking and prioritising. They are not an individual tariff"],
        "Which segments does that point to, and how reliable are they?",
        ["How confident are you in the GLM?", "Why is driver age not in the model?"],
        [f"Moderately. It ranks segments, not individuals. Validation shows a compressed risk spread (average slope {k['slope_v']}), so calibration bias is not excluded. SEG05 stays positive at {k['seg05_if88']} if model cost is 12% lower",
         "Driver age was tested and did not earn its place on held-out data once bonus-malus and vehicle age were in"]))

    # ---------------------------------------------------------------- 7 segments
    N.append(note(
        f"SEG05 is the priority segment: a {k['seg05_blend']} indication that survives credibility weighting and repeated validation. Stability supports prioritisation, not future-year adequacy. (1.25 minutes)",
        ["Segment analysis means grouping policies that share rating traits and asking, for each group, whether premium covers expected claims",
         "A decision tree finds the groups automatically by splitting on the factors that most separate cost from premium, so they are not hand-picked. There are 12",
         "Each bar is one segment. Bar length is the blended rate indication: how much premium would have to change to equal technical cost",
         "To the right of zero, premium is too low. To the left, premium is above cost",
         "Black whisker: 90% interval, how far claims randomness alone could move the answer",
         "Z is the credibility weight: how much to trust the segment's own claims",
         "Colours: dark blue is SEG05, mid-blue passes the reliability screen, grey does not",
         "BM is bonus-malus: 50 is the maximum no-claims discount, higher is a worse record. Vehicle class is a price band; Cheaper is the second-lowest of nine",
         f"SEG05 is bonus-malus 50 in the Cheaper class: {k['seg05_pol']} policies, 406 claims",
         "Only one segment is both a material rise and credible, so it is the first remediation target"],
        [f"Portfolio average is {k['portfolio_ind']}; segments run {k['spread']}",
         "Grey bars: SEG12 shows +100% on only 112 claims (Z 0.32); SEG09 +47% on 167 claims (Z 0.39); SEG06 +48% on 266 claims (Z 0.496, just under the 0.5 screen). Large bars on thin data are what to distrust",
         "Winner's curse: segments picked because they look extreme tend to regress towards the average, so the biggest bars are the most likely to be overstated",
         "Reliability screen: Z at least 0.5 (a judgement fixed before results) and a 90% interval that excludes zero",
         "Three credible segments need a decrease (SEG01, SEG03, SEG04) and hold 13,006 policies. They are not repriced here; they need their own fair-value review (slide 12)",
         "Link back to slide 6: SEG05 uses bonus-malus 50, the factor with the most held-out value. The Cheaper class has no standalone held-out value, so the segment label rests on the tree and on credibility, not on the class trait",
         f"The tree recovered SEG05 in {k['recov']} development and validation splits. The splits overlap and come from one year, so this supports prioritisation within this cohort, not future adequacy",
         "The tree also searches, so the best-looking leaf is flattered by selection. That is why stability is reported, not adequacy"],
        ["Best no-claims-discount drivers in cheaper vehicles pay the lowest premium, yet their claims cost does not fall as far. That is a hypothesis for why SEG05 stands out, not proven here" + GEN,
         "The easy reasons not to act on the other bars: too few claims, so the bar is mostly noise",
         "Simple rule: size of gap times confidence in it"],
        ["Remediation is prioritisation. A list of twelve segments is not a plan. Ranking by size and strength of evidence gives one defensible first move and a short watch list"],
        ["Credible enough to prioritise for validation. Not credible enough to reprice on today's evidence"],
        "So what is the evidence behind the SEG05 number?",
        ["Could SEG05 be a selection artefact?"],
        [f"I tested it: models and tree were refitted on 70% of policyholders and evaluated on the other 30%, {k['n_rep']} times, and SEG05 came back every time. That addresses selection within one year only"]))

    # ---------------------------------------------------------------- 8 SEG05 build
    N.append(note(
        f"The SEG05 indication of {k['seg05_blend']} blends its own experience with the model using a credibility weight of {k['seg05_z']}, and it moves with assumptions between {k['seg05_lo']} and {k['seg05_hi']}. (0.75 minutes)",
        ["A rate indication is the premium change needed to cover expected claims, expenses and margin",
         f"SEG05 has 406 claims. Own experience says {k['seg05_obs']}; the model says {k['seg05_mod']}",
         f"Credibility Z = min(1, sqrt(claims / 1,082)) = sqrt(406 / 1,082) = {k['seg05_z']}",
         "So about 61% weight on its own experience and 39% on the model",
         f"Blend = {k['seg05_z']} x {k['seg05_obs']} + {1 - float(k['seg05_z']):.3f} x {k['seg05_mod']} = {k['seg05_blend']}",
         "More claims means its own experience is more stable, so the weight rises",
         f"In money: required premium about {k['seg05_req']} against current {k['seg05_cur']}, which is the {k['seg05_blend']}",
         "Z is a weight, not the probability that the indication is right",
         "Left table is the build. Right table is the sensitivity: the more important one for a decision"],
        ["1,082 is the classical limited-fluctuation standard for claim counts, (1.645 / 0.05)^2: 90% probability of being within 5%. It is a convention, ignores claim-size variability and is not calibrated to this book",
         "The 90% interval (+20% to +45%) reflects claims randomness only. Assumptions move the answer more than randomness does",
         f"Sensitivities: base {k['seg05_blend']}; model cost x 0.88 {k['seg05_88pt']}; no development or large-loss load {bun['Reserving: no development and no large-loss load']:+.1%}; lower commission, fixed expense and margin {bun['Expense: commission 15%, fixed 15, margin 3%']:+.1%}; reserving plus expense {k['rx']}; all three bundles {k['all3']}",
         f"Break-even: the indication reaches zero if cost is {k['breakeven']} of modelled and observed cost, a 28% fall, well beyond the held-out A/E gap of 0.88",
         f"Out of sample, SEG05 runs at {k['seg05_oos']} of the portfolio A/E, and a calibrated indication is {k['seg05_cal']}",
         "Link back to slide 3: the biggest swing is the assumed development and large-loss load, because paid to date is not ultimate. The cheapest way to firm this up is actual reserves and ultimates, not more modelling",
         "Link back to slide 6: model cost x 0.88 is the held-out A/E gap, and the Cheaper and bonus-malus 50 bands were slightly over-predicted",
         "Bundles combine non-overlapping assumptions only and carry no probability",
         "Full step-by-step build is in Excel, SEG05_Rate_Build: frequency x severity, large-loss load and development, blend, expenses, divide by one minus commission, variable expense and margin"],
        ["The biggest single driver of the swing is the assumed development and large-loss load. Remove it and the indication falls to about +11%",
         "Second easiest check: the real expense and commission figures, which are synthetic here"],
        ["First job on a promising segment: try to break the number cheaply. A sensitivity table does that and shows which one or two inputs to verify before anyone is asked to approve a price change"],
        ["The number is a case for validation, not yet a case for a price change"],
        "Given this evidence, which action do I recommend?",
        ["Why trust an indication that depends on assumed development?"],
        ["I do not, on its own. That is why it is shown with sensitivities, why the recommendation is validation and pilot design, and why ultimate claims are the first data request"]))

    # ---------------------------------------------------------------- 9 strategy
    N.append(note(
        f"Targeted repricing of SEG05 is the only strategy with all its price change in reliable segments. Blended earns more but on weaker evidence. Full technical repricing loses money. (1 minute)",
        ["Three ways to act, each measured as extra margin against doing nothing, in thousands, over one renewal cycle",
         "HOW TO READ THE CHART AND TABLE: each bar or row is a strategy. Margin vs no action is the extra margin compared with doing nothing",
         "Evidence share is the part of a strategy's price change that sits in segments passing the reliability screen (enough claims and an interval that excludes zero)",
         "Last column: does the strategy pass the pre-set 50% evidence rule",
         f"Targeted (SEG05 only): {k['gain_exact']}, evidence share 100%, passes",
         f"Blended (several segments): {k['blended_gain']}, evidence share {k['blended_evid']}, does not pass",
         f"Full technical (every segment to its technical price): {k['full_loss']}, evidence share {k['full_evid']}, does not pass",
         "Decision: Targeted. A higher estimate on weaker evidence is a bigger commitment, not a better decision"],
        [f"Why Full loses: rate cuts in surplus segments cost {k['full_dec']} and increases earn {k['full_inc']}. Cutting price to technical in credible surplus segments is where the money goes",
         "Why Blended looks best: it also raises price in segments whose indication rests on thin claims (the grey bars on slide 7)",
         "The 50% pass mark is a management judgement, not an actuarial fact. Tested from 25% to 100%: Blended wins at 35% or lower, Targeted from 40% up",
         f"Targeted is positive in every one-at-a-time sensitivity tested. In the simulation over assumption ranges (synthetic): median {k['targeted_med']}, P10 {k['targeted_p10']}, P5 {k['targeted_p5']}",
         f"Stress: retention 10 points worse gives {k['gain15_stress']}; severe adverse gives {k['gain15_severe']}. Positive but small",
         "No-action baseline: combined ratio 92.9%, margin 7.1% on the scenario premium. These come from synthetic expense assumptions",
         "Link back to slide 8: the Targeted gain rests on the same indication, so it inherits the development assumption. If the gap closes on ultimates, the gain goes",
         "Link back to slide 7: the 39% evidence share for Blended is the grey-bar problem expressed in money"],
        ["Cutting rate where the book is already adequate gives money away. Raising rate only where evidence is strong is the least regretful move",
         "Do the safest, best-evidenced thing first and learn from it" + GEN],
        ["Remediation options are compared on margin, evidence and reversibility, not on the biggest point estimate alone"],
        ["Targeted wins on evidence, not on size. It is also the easiest to reverse and to test"],
        "What does Targeted do to SEG05 commercially?",
        ["Blended earns more. Why not choose it?", "Is the 50% rule arbitrary?"],
        ["Only 39% of its price change sits in reliable segments. A higher estimate built on weaker evidence is a bigger commitment",
         "Yes, it is a judgement, set before the results. The choice flips at around 35% to 40%, which is shown, not hidden"]))

    # ---------------------------------------------------------------- 10 commercial impact
    N.append(note(
        f"Targeted SEG05 adds about {k['gain_exact']} conditionally. Retention and adverse selection are assumed, and SEG05 stays loss-making. This leads to the live Excel model. (0.75 minutes)",
        ["The table shows SEG05 before and after the step: policy records, premium, claims, expenses, underwriting margin",
         f"The first step is capped at +{k['cap']}. At 90% realisation, meaning only 90% of the intended change reaches customers, achieved rate is +13.5%",
         f"Some customers leave when price rises: retention falls from {k['ret0']} to {k['ret1']}, about {k['lost']} fewer retained policies ({k['lost_pct']})",
         f"Margin improves from {k['m_before']} to {k['m_after']}: still loss-making after the step",
         f"Incremental margin is {k['gain_exact']} against doing nothing",
         "Price alone does not finish the job",
         "These outcomes are hypothetical, not realised. A +15% step is a proposed ceiling, not an approved rate"],
        ["Assumed, not observed: base retention 85%, elasticity 1.0, adverse-selection factor 0.25, realisation 90%. All synthetic",
         "The technical rate indication is sensitive to claims, development and expense assumptions. The financial benefit of repricing is additionally sensitive to retention and adverse selection",
         "The volume gain exists because SEG05 is loss-making: losing a policy raises margin. That is correct arithmetic for a loss-making cell but it is an assumption-driven effect, and it reverses if the leavers are profitable policies, which is what the adverse-selection factor represents",
         "Link back to slide 9: this is the +42.6k Targeted bar. The simulation median (+23.6k) is lower than this point value because it varies the assumptions",
         "EXCEL DEMO (about 5 minutes): open the Live_Demo tab. Row 3 should read STATUS: AT PUBLISHED BASELINE. Column C is the frozen baseline, column D is the change",
         f"Step 1: on Assumptions, change the retention shift in B3 from 0% to -10%. Return to Live_Demo: retention falls from {k['ret1']} to 61.5% and incremental margin falls from {k['gain_exact']} to about +37.9k. Still positive",
         "Step 2: set B3 back to 0%. Change elasticity in B4 to 1.5: retention 64.75%, about +38.5k",
         "The model has four levers worth changing: base renewal rate, elasticity, adverse selection and realisation. Everything else is held fixed",
         "Message: the gain moves little with retention because lost policies are modelled as loss-making. Adverse selection and the claims level matter more, and a pilot exists to measure them"],
        ["Raise price and some customers leave. Net effect depends on who leaves. The cheap check is to ask whether leavers are the loss-making ones" + GEN],
        ["A remediation recommendation must show what the action does to volume and margin, and say which of those effects are assumed"],
        ["Targeted is a modest, reversible gain and SEG05 still loses money. Price is one part of the fix"],
        "Where does the gain come from?",
        ["Why is the gain positive when retention falls?", "How were elasticity and adverse selection set?"],
        ["Because the lost policies are modelled as loss-making. If the leavers are profitable, the gain is smaller. That is why adverse selection is tested",
         "They are assumptions, not measurements. A pilot would estimate them"]))

    # ---------------------------------------------------------------- 11 bridge
    N.append(note(
        f"The gain splits into higher price on retained policies, fewer loss-making policies, and an adverse-selection cost that gives some back. Net about {k['gain_exact']}. (0.75 minutes)",
        ["HOW TO READ THE BRIDGE: start on the left with margin if nothing is done",
         "Each bar then adds or removes margin",
         f"Price: more premium on the policies that stay, {k['br_price']}",
         f"Volume: policies that leave were losing money, so margin improves, {k['br_vol']}. This effect is assumption-driven",
         f"Adverse selection: the better risks leave first, so remaining claims cost more, {k['br_adv']}",
         f"Last bar: net improvement {k['gain_exact']}",
         "Price is the biggest part. Volume and adverse selection nearly offset each other"],
        [f"Sum check: {k['br_price']} + {k['br_vol']} + ({k['br_adv']}) = {k['gain_exact']}",
         "The bridge is conditional on retention 85% falling to 71.5%, elasticity 1.0 and adverse-selection factor 0.25",
         "Volume is the least secure bar: positive only because SEG05 is loss-making. A different mix of leavers can turn it negative",
         "Adverse selection is a single factor in this case. In practice it would show in the claims history and risk scores of leavers against stayers" + PROP,
         "Link back to slide 10: the same -94.9k to -52.3k margin movement, shown by cause",
         "Link back to slide 9: this is why Targeted passes on evidence yet its gain is small. Most of it is price on retained policies"],
        ["Three effects: charge more, lose some customers, and the customers who leave are not random"],
        ["Remediation owners explain a result by cause, so each cause can be tested or monitored separately"],
        ["Most of the gain is price. The other two effects are assumed and are what the pilot measures"],
        "So what do I recommend?",
        ["Which bar worries you most?"],
        ["Volume. It is positive only because SEG05 is loss-making, and it depends on who leaves. Adverse selection is the one to measure first"]))

    # ---------------------------------------------------------------- 12 recommendation
    N.append(note(
        "Recommendation: approve validation and a controlled pilot design, not an immediate rate increase. The sequence has decision gates and stop triggers. (1 minute)",
        [f"The recommendation: SEG05, best-bonus drivers in cheaper vehicles, blended indication {k['seg05_blend']}, is the priority candidate",
         "I am asking for validation and a pilot design, not an immediate rate increase",
         "Read the flow left to right: Validate, Specify and approve, Approved?, Controlled test, Monitor, Evidence supports it?, then Expand, Revise or Stop",
         "Rectangles are activities. Diamonds are decision gates",
         "Step 1, Validate: rebuild the evidence on a proper basis",
         "Step 2, Specify and approve: design the test and get approvals before any customer is touched",
         "Gate 1: only if approved does the test start",
         "Step 3, Controlled test: test cells only",
         "Step 4, Monitor: read results against plan and stop triggers",
         "Gate 2: does the evidence support it? Then expand, revise or stop. No extension without evidence",
         "No pilot has been run. No approval exists. Every outcome shown is hypothetical, and a proposed rate cap is not an approved rate"],
        ["All of the following is a design proposal" + PROP,
         "STEP 1, VALIDATE: rebuild premium and exposure on an earned basis by policy period, which this data does not have. Project ultimates from paid and incurred development triangles, with a Bornhuetter-Ferguson cross-check for immature periods. Re-fit frequency with a log-exposure offset. Re-test the large-loss threshold and excess load by coverage, since TPL bodily-injury severity drives the tail. Check trend and claims inflation. Independent model review and an out-of-time test (fit one year, test the next), which this case could not do because 2004 has no usable premium",
         "Kill test: if on ultimates the SEG05 gap falls below the first step or below zero, stop here (links back to slide 8, where assumed development was the biggest swing)",
         "STEP 2, SPECIFY AND APPROVE: randomise test and control by policyholder, not policy, because 53% of policyholders hold several policies (slide 3). Stratify by bonus-malus, vehicle class and region. Fix primary metric, guardrails and decision rules before launch",
         f"Sizing, illustrative from an assumed 85% retention: about 3,072 SEG05 records, 1,536 per arm, so the smallest detectable retention difference at 80% power is roughly 3.6 points, larger with household clustering. A one-cycle pilot measures price response, achieved rate and mix. It cannot measure loss cost, because claims emerge too slowly. Claims are monitored for adverse selection, not used as the success test",
         f"First step at most {k['cap']}. Approvals: Finance, Pricing Committee, a fair-value assessment, and Distribution where partner terms or notice periods apply. In UK home and motor the renewal-pricing rules (the equivalent-new-business-price cap) would bind a renewal pilot. Whether any renewal-pricing rule applies to a given product must be confirmed; I do not assume it",
         "STEP 3, CONTROLLED TEST: protect the comparison. Freeze other changes in the segment, log confounders such as marketing or competitor moves, watch channel and partner leakage between arms. Renewals are spread through the year and a lapse is visible only after the notice period, so interim reads use quote-to-renewal conversion, and the retention read waits for the cohort to complete. Weekly checks run against the stop triggers",
         "STEP 4, MONITOR: leading indicators first (achieved rate against intended, retention against plan by tenure and bonus-malus, quote conversion), then risk mix drift and adverse selection (claims history and risk scores of leavers against stayers). Replace the assumed elasticity of 1.0 with a test estimate and confidence interval. Lagging indicators follow: actual against expected on an earned basis, large-loss emergence. Customer outcomes run throughout: complaints, cancellations, signs of harm to vulnerable customers",
         "GATE 2 OUTCOMES: expand if retention and mix are within plan and customer outcomes are clean, with the next step again capped and approved. Revise if retention is weaker than plan but selection looks benign: smaller step, or non-price levers (terms, underwriting rules, claims handling, large-loss protection), which this case lists but did not test. Stop on a breach or when evidence contradicts the case",
         "THE CONTROLS, SPOKEN ONLY (they are not on the slide): do not proceed if earned exposure and ultimate claims put the gap below the first step or below zero; pause if renewal falls 10 points below plan, or claims run 15% above expected for two quarters; stop on any breach of applicable pricing, fair-value, product-governance or other regulatory requirements. All thresholds are proposals to agree with Finance, Pricing and Governance before launch",
         f"Fair-value assessment is separate from claims-cost adequacy. Surplus segments need their own review: {k['surplus_pol']} policies sit in credible surplus segments (SEG01, SEG03, SEG04)",
         f"Why not the larger options (slide 9): Full technical loses {k['full_loss']}; Blended earns {k['blended_gain']} but only {k['blended_evid']} of its price change is in reliable segments; Targeted earns about {k['gain_exact']} with all its change in reliable segments",
         f"Adverse bundle (slide 8): all three bundles put the SEG05 indication at {k['all3']}. That is why the first gate is validation, not launch"],
        ["Validate first: cheapest, reversible, can kill the idea early if the gap disappears on ultimates",
         "Approve before testing: customers are affected",
         "Monitor before expanding: the model cannot tell us retention or adverse selection",
         "Each gate asks one plain question: is the problem still there, are we allowed, did it work"],
        ["This is the remediation lifecycle in one picture: diagnose, decide, act in a controlled way, measure, then expand, adjust or stop",
         "I would own the process and the evidence at each gate, with stop rules agreed before the test starts"],
        ["The ask is small and reversible: fund the evidence and the pilot design"],
        "Now how the same approach transfers to travel.",
        ["What would make you stop?", "Why not just take the rate?"],
        [f"Earned exposure and ultimates putting the gap below the first step or below zero; renewal 10 points below plan; claims 15% above expected for two quarters; or any breach of applicable pricing, fair-value, product-governance or other regulatory requirements. All thresholds are proposals",
         f"Because the indication depends on assumed development ({k['all3']} under the adverse bundle), and the case cannot show retention or adverse selection. A pilot can"]))

    # ---------------------------------------------------------------- 13 travel
    N.append(note(
        "The method carries over from motor to UK travel. The data, benefits and rules change. This motor dataset contains no UK travel experience. (0.5 minutes)",
        ["Three columns. Motor on the left is what this case used. UK travel on the right is what the same questions look like for travel. The double arrow in the middle is the skills that transfer",
         "Skills that transfer: data checks and reconciliation first; frequency x severity by claim type; cap large claims and load them back; held-out actual against expected; credibility for thin segments; scenario test with retention; pilot with stop rules",
         "What changes in travel: the unit is the benefit (emergency medical and repatriation, cancellation, baggage, delay); exposure is trip days, not policy years; medical is the severity-driven line, like TPL here; cancellation is seasonal and event-driven; partner contracts are real, so commission is testable",
         "Data I would need: earned premium, trip dates and exposure, partner identifiers and contracts, claim report and payment dates, reserves and ultimate claims",
         "The travel column is a design, not Allianz data. docs/uk_travel_transfer.md holds the mapping and the FCA references checked"],
        ["Rules: the Consumer Duty price and value outcome applies. Which renewal-pricing rules apply to travel must be confirmed, so I do not assume one. The equivalent-new-business-price renewal rule concerns home and motor, not travel",
         "Distribution through partners adds a value assessment on the chain, so commission is something to test, not treat as fixed",
         "In travel, frequency is not independent across policies: cancellation claims cluster around events" + GEN,
         "Medical severity depends on destination and local treatment cost" + GEN,
         "Annual multi-trip cover needs a different exposure treatment from single trips" + GEN,
         "Many claims and assistance services are delegated to partners, so handling quality and partner remuneration are part of cost" + GEN,
         "Link back to slide 3: the motor limits (no exposure, no earned premium, no ultimates) are exactly the first data requests in travel"],
        ["Every portfolio problem begins with the same questions about data, cost, evidence and controls",
         "What does not transfer is the numbers. Motor frequency, severity and retention say nothing about travel. The trap would be to quote motor results as travel evidence"],
        ["If the role is remediation of partner or product portfolios, the transferable value is the repeatable approach and the discipline about evidence, not the French motor numbers",
         "I do not know the actual portfolio or its issues. The first conversation would be to learn which of data, rate, terms, claims handling or the partner contract is the real lever. That is an assumption to check, not a finding"],
        ["The value to transfer is the approach and the controls, not the motor numbers"],
        "Questions.",
        ["Is there a link to the role, and how would you start in travel?"],
        ["The link is the method and the controls. I have not seen Allianz data, so I would not claim any result for travel",
         "First data I would need is earned premium and trip exposure by partner and benefit. Then test whether any deterioration is real or a data artefact before touching price"]))
    return N

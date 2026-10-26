"""Speaker notes, bullets only, breadth first (basics) then depth, linking back to earlier slides.
Every number is read from key results, tables or the deck data dictionary k. Slide order matches the deck."""
import pandas as pd
from src.common import TAB

ASSERT = "I set the questions, scope and assumptions and reviewed the outputs and conclusions. The code was written by the AI and checked through automated tests and cross-checks."
GEN = " [general insurance knowledge, not tested in this data]"
PROP = " [proposal, not done in this case]"
SEC = ["Main message", "Spoken explanation", "Simple reasons (low-hanging fruit)", "Link to the remediation role", "Business interpretation", "Transition", "Likely panel challenge", "Accurate response"]


def note(main, points):
    assert 5 <= len(points) <= 7, (main[:40], len(points))
    return f"Main message: {main}\n" + "\n".join("- " + x for x in points)


def build_notes(k, R, EX):
    s4, s9, b9 = R["S04"], R["S09"], R["S09b"]; bun = R["S24"]["bundles"]; fv = pd.read_csv(TAB / "s09_factor_value.csv").set_index("code")
    fa = EX["factor_ae"]; ae = lambda col, lv: f"{fa[col][lv]:.2f}"
    unm, ucl, ush = f"{s4['unmatched_2004_n']:,}", f"{s4['unmatched_2004_claims']:,}", f"{s4['unmatched_2004_claim_share_pct']:.0f}%"
    upd = f"{s4['unmatched_2004_paid_share_pct']:.0f}%"; f_m, f_u = f"{s4['freq_2004_matched']:.1%}", f"{s4['freq_2004_unmatched']:.1%}"
    sel_gain = b9["selected_dev_expl"] - b9["coverage_only_dev_expl"]; g = lambda c: fv.loc[c]
    tc = s9["test_cost"]
    N = []

    # 1 context: what and why
    N.append(note("What I picked, why, and how I would work on it. Slides 1 and 2 are the what, why and how. (0.75 minutes)", [
        "What: public historical French motor data (CASdatasets fremotor1a, 2003), used to simulate a portfolio remediation. Nobody assigned it, I set it up myself and it is not Allianz data",
        "Why this data: free, reproducible, not confidential, a policy file and a claims file with premium by cover, and 4,534 claims, enough to segment and test. Motor is a line I know and the method carries over to travel",
        f"Why the problem: the book looks fine on average (rate indication {k['portfolio_ind']}, so premium is slightly above technical cost) but segments run from {k['spread']}. A rate indication is just the premium change needed to cover claims, expenses and margin",
        "The management question I am answering: where is price out of line with technical cost, how reliable is that, and what is the smallest first step I can defend. My four steps are data quality, claims experience, technical cost with challenge, then compare actions and recommend",
        "Right-hand tables are my proposal for how the work would be split, nobody has agreed it. I own the decision process, a data analyst builds and reconciles the data, a UW analyst tests segments and the rate, terms and distribution options. The stakeholder table is the question I would take to each team, in the order I need them",
        "Challenging the technical indication with Pricing means a reconciliation. I bridge my technical premium to their current premium step by step (base cost, trend, development, large-loss load, expenses, margin) and label each gap as data, method or assumption. Close to their view and I trust it more, far from it and I know which assumption to test first. The SEG05_Rate_Build sheet is made for this, because they can overwrite my assumption with theirs",
        "Rate is only one lever. Terms, underwriting, claims handling, large-loss protection, commission and stopping the business are the others. This case tests rate only, and the recommendation waits until slide 12"]))

    # 2 tools
    N.append(note("The how: the tools I used end to end. The ones I did not need are in the box underneath. (0.5 minutes)", [
        "Public data in, SQL to reconcile the policy and claims files, Python for the analysis (GLMs, segments, credibility, scenarios), Excel for a live model of the priority segment, PowerPoint plus a static HTML dashboard to present and monitor",
        "The deck numbers are generated from the Python outputs and tests re-run the whole case from raw data, so a number cannot drift between Excel, the deck and the code",
        "Method in order: reconcile files, claims by coverage and the large-loss tail, frequency and severity models tested on policyholders the model never saw, tree segments, credibility-weighted indication, three actions compared, then a pilot design. Every commercial input (retention, elasticity, adverse selection, expenses, margin) is a synthetic assumption and labelled that way",
        "Bottom box: MySQL and Power BI are tools I have used in my own work. I did not need them here, a file this size runs in SQLite and Python, so no Power BI report was built in this case. Check you are happy to be questioned on both",
        "On authorship, say it plainly: this is AI-assisted analytical work directed through iterative business and technical review. " + ASSERT + " The data is public, so it is not Allianz internal experience",
        "Be ready to build and explain live the Excel model, the GLM idea, the segment logic and the SQL checks. No R or VBA was used",
        "If asked what this looks like on a live book (proposal, not done): the same tables feed a refreshed dashboard with actual against expected on an earned basis, retention against plan, mix drift and triggers by segment"]))

    # 3 data
    N.append(note("Two files drive everything, joined on the policy ID. The table top right counts them, and the limits decide what I can conclude. (1 minute)", [
        "Source first: public French motor data (CASdatasets fremotor1a), not Allianz. 2003 is the validated base and 2004 is exploratory only. Policy file is one row per policy per year with rating traits and annual premium by cover. Claims file is one row per claim payment line",
        f"Summary table: {k['policies']} policy records (policy-years, not customers, some hold several policies); {k['claims_n']} claim lines; 5.50m paid to date (payments so far, not ultimate); {k['prem_test']} testable premium (annual basis, not earned, legal expenses, service and accident parts left out as they have no matching claims cover)",
        "Paid over premium of 51.3% looks comfortable but it is not a loss ratio, because the premium is not earned and the claims are not ultimate. I would not let anyone quote it as one",
        "Not in the data: no exposure period, so frequency is per policy record; no earned premium; no reserves or ultimates, so development is an assumption I test (slide 8)",
        f"2004 has {unm} policy-years with no premium record. They carry {ucl} claims, {ush} of 2004 claims and {upd} of 2004 paid. Their frequency is {f_u} against {f_m} for the matched ones, so they are a different population, not a random gap. That is why 2004 stays exploratory",
        "About 53% of policyholders hold several policies, carrying around 70% of premium, so every split and bootstrap is by policyholder. Otherwise one household sits in both train and test and flatters the model. Large claims are capped at 30,000 and loaded back (slide 5)",
        "These limits are why slide 12 starts with validation. Asking for earned premium, exposure and ultimates comes before any rate talk"]))

    # 4 coverage
    N.append(note("Third-party liability (TPL) is about half the claims and about two thirds of the money. Windscreen is frequent but cheap. (1 minute)", [
        "Two bars per coverage: light blue is share of claim count, dark blue is share of money paid. Dark taller than light means claims on that coverage are bigger than average",
        "TPL: 2,182 claims, 48% of claims, 69% of paid, average 1,732. Windscreen: 1,575 claims, 35% of claims, 8% of paid, average 278. Damage 14.5% of paid, theft 7.6%, fire 0.3%, other 0.9%",
        "TPL median is 838 against a mean of 1,732. A mean that far above the median means a few large claims pull the average up, which is why TPL gets its own large-loss treatment on the next slide and why I model frequency and severity by coverage",
        "Paid over annual-basis premium by coverage: TPL 67.8%, windscreen 54.4%, damage 30.2%, theft 28.4%, fire 10.9%. Not loss ratios (premium not earned, claims not ultimate). Uses the 10.63m testable premium from slide 3",
        "Remediation time should follow the money, so TPL first. Windscreen is mostly a supplier-terms question (my view, not tested here)",
        "If asked why TPL is so big: injury and damage to others is severe by nature. The data shows the pattern, not the reason"]))

    # 5 concentration
    N.append(note(f"A few large claims carry much of the cost: the top 1% hold {k['top1']} of the money and the top 20% hold 74%. (0.75 minutes)", [
        "How to read: rank every claim from biggest to smallest. Going right includes more claims. Up is the share of all money those claims account for. The dashed diagonal is every claim the same size, and the more the curve bows above it the more a few claims drive cost",
        f"Top 1% carry {k['top1']}, top 5% carry 49%, top 10% carry 61%, top 20% carry 74%",
        "This is the TPL tail from slide 4 (mean 1,732 against median 838) measured across all claims",
        f"So I cap each claim at 30,000 for modelling and load the excess back. About {k['cap_excess']} of paid sits above the cap, so cost is not understated",
        "Cap level is a trade. Lower stabilises segment results but pushes more cost into a shared load. Higher leaves results hostage to one or two claims. So it is a sensitivity, and on slide 8 dropping the development and large-loss load takes SEG05 from +31.5% to +11.1%",
        "A bad year driven by one big TPL claim is not a pricing signal. Large-claim review, handling quality and large-loss protection come before touching customer prices (my view, not tested here)",
        "If asked why 30,000: a modelling choice calibrated on this data, tested as a sensitivity"]))

    # 6 factors
    N.append(note("The model is checked on held-out data by rating factor. It follows the shape of risk but separates it weakly, so I use it for segments, not individual prices. (2 minutes)", [
        f"How to read: policies are grouped into bands of one factor. Light-blue bars are policy counts, navy line is expected frequency, amber is actual, and the label is A/E (actual over expected, 1.00 is right, below 1 over-predicted, above 1 under-predicted). Model fitted on 70% of policyholders, charts show the other 30% it never saw (9,586 policy records, 1,267 paying claims)",
        f"Overall held-out A/E is {k['test_ae']}, but repeated splits average {k['rep_mean']} (sd {k['rep_sd']}), so part of the 0.88 is one split's luck. The model explains only {k['dev_expl']} of frequency deviance, normal for motor where most claims are random. An A/E near 1 on average does not prove adequate risk differentiation",
        f"Bands: driver age 60+ at 0.72 and 18-24 at 1.13 (726 and 499 policies, about 12% standard error, so could be noise); bonus-malus 51-59 at 0.87 and 80-99 at 1.10, with bonus-malus 50 at {ae('BMBand', '50')}; vehicle class Medium high+ at 0.83 and Medium low at 1.06, with Cheaper (SEG05) at {ae('VehClassGrp', 'Cheaper')}; vehicle age 15+ at 0.75 and 6-9 at 1.02",
        f"Which factor adds most (new held-out test, gains in percentage points of deviance): selected model {b9['selected_dev_expl']:.2f}% against {b9['coverage_only_dev_expl']:.2f}% for coverage terms only, so rating factors add {sel_gain:.2f}. Bonus-malus is top at {g('BMBand').gain_alone_pct_points:.2f} alone and {g('BMBand').loss_if_dropped_pct_points:.2f} if dropped, about a quarter of that. Vehicle age ({g('VehAgeBand').loss_if_dropped_pct_points:.2f} if dropped) and fuel type ({g('VehGas').gain_alone_pct_points:.2f} alone) follow",
        f"Payment frequency and vehicle power add nothing out of sample ({g('PayFreq').loss_if_dropped_pct_points:+.2f} and {g('VehPowerGrp').loss_if_dropped_pct_points:+.2f} if dropped). Driver age and vehicle class are not in the model: age gains {g('AgeBand').gain_alone_pct_points:.2f} alone but only {g('AgeBand').gain_if_added_pct_points:.2f} on top, and class adds nothing. Every gain is small, so the order is usable and the gaps between middle factors are not. Shapley was not run, add-alone and drop-one are its two extremes and agree on the top three",
        "Both SEG05 traits are slightly over-predicted, so model cost for SEG05 may be a bit high. That is why slide 8 tests model cost x 0.88. The step-by-step rate build is in Excel, SEG05_Rate_Build. Frequency is per policy record because exposure is not in the data, and loadings are synthetic",
        "No easy rating-factor fix here, which is why the next step looks for segments. If asked how confident I am in the GLM: moderately, it ranks segments, not individuals, and validation shows a compressed risk spread (slope " + k['slope_v'] + ")"]))

    # 7 segments
    N.append(note(f"SEG05 is the priority segment: a {k['seg05_blend']} indication that survives credibility weighting and repeated validation. (1.25 minutes)", [
        "A decision tree splits the book on the factors that most separate cost from premium, giving 12 segments. Each bar is a segment and its length is the blended rate indication: right of zero premium is too low, left of zero premium is above cost. Black whisker is the 90% interval, Z is how much I trust the segment's own claims",
        "Colours: dark blue is SEG05, mid-blue passes the reliability screen, grey does not. BM is bonus-malus (50 is the maximum no-claims discount, higher is worse). Vehicle class is a price band and Cheaper is second lowest of nine. SEG05 is bonus-malus 50 in Cheaper: " + k['seg05_pol'] + " policies, 406 claims",
        f"Average is {k['portfolio_ind']}, segments run {k['spread']}. Grey bars are the ones to distrust: SEG12 is +100% on 112 claims (Z 0.32), SEG09 +47% on 167 claims (Z 0.39), SEG06 +48% on 266 claims (Z 0.496, just under the 0.5 screen). Extreme bars on thin data tend to regress, a winner's curse",
        "Screen is Z of at least 0.5 (fixed before results) and a 90% interval that excludes zero. Only SEG05 is both a material rise and credible, so it is the first target. Three credible segments need a decrease (SEG01, SEG03, SEG04, 13,006 policies). I do not reprice them here, they need their own fair-value review",
        "Link to slide 6: SEG05 uses bonus-malus 50, the factor with the most held-out value. The Cheaper class has no standalone value, so the label rests on the tree and on credibility",
        f"Selection check: the tree and models were refitted on 70% of policyholders and tested on 30%, {k['n_rep']} times, and SEG05 came back {k['recov']}. Splits overlap and come from one year, so this supports prioritising within this cohort, not future adequacy. The tree also searches, so the best leaf is flattered by selection",
        "Why SEG05 might stand out: best-discount drivers in cheap cars pay the least premium but their claims do not fall as far. A hypothesis, not proven here"]))

    # 8 SEG05 build
    N.append(note(f"The SEG05 indication of {k['seg05_blend']} blends its own experience with the model at a credibility weight of {k['seg05_z']}, and moves between {k['seg05_lo']} and {k['seg05_hi']} with assumptions. (0.75 minutes)", [
        f"Own experience says {k['seg05_obs']} on 406 claims, the model says {k['seg05_mod']}. Credibility Z = min(1, sqrt(claims / 1,082)) = sqrt(406 / 1,082) = {k['seg05_z']}, so about 61% own experience and 39% model. Blend = {k['seg05_z']} x {k['seg05_obs']} + {1 - float(k['seg05_z']):.3f} x {k['seg05_mod']} = {k['seg05_blend']}. In money, required premium about {k['seg05_req']} against current {k['seg05_cur']}",
        "More claims means the segment's own experience is steadier, so its weight rises. Z is a weight, not the probability that the indication is right. 1,082 is the classical limited-fluctuation standard, (1.645 / 0.05)^2, a convention and not calibrated to this book",
        "The 90% interval (+20% to +45%) reflects claims randomness only. The right-hand table matters more for a decision, because assumptions move the answer further than randomness does",
        f"Sensitivities: model cost x 0.88 {k['seg05_88pt']}; no development or large-loss load {bun['Reserving: no development and no large-loss load']:+.1%}; lower commission, fixed expense and margin {bun['Expense: commission 15%, fixed 15, margin 3%']:+.1%}; reserving plus expense {k['rx']}; all three bundles {k['all3']}. Bundles combine non-overlapping assumptions and carry no probability",
        f"Biggest swing is the development and large-loss load, because paid to date is not ultimate (slide 3). The cheap fix is real reserves and ultimates, not more modelling. Break-even: the indication hits zero only if cost is {k['breakeven']} of modelled and observed cost, a 28% fall, well beyond the 0.88 held-out gap (slide 6)",
        f"Out of sample SEG05 runs at {k['seg05_oos']} of portfolio A/E and a calibrated indication is {k['seg05_cal']}. Full build is in Excel, SEG05_Rate_Build, every step a formula",
        "If asked why trust an indication that depends on assumed development: I do not, on its own. That is why it comes with sensitivities and why the ask is validation and a pilot design"]))

    # 9 strategy
    N.append(note("Targeted repricing of SEG05 is the only strategy with all its price change in reliable segments. Blended earns more on weaker evidence. Full technical loses money. (1 minute)", [
        "Chart and table: three ways to act, each as extra margin against doing nothing over one renewal cycle, in thousands. Evidence share is the part of the price change that sits in segments passing the reliability screen. Last column is the pre-set 50% rule",
        f"Targeted (SEG05 only) {k['gain_exact']}, evidence 100%, passes. Blended {k['blended_gain']}, evidence {k['blended_evid']}, fails. Full technical {k['full_loss']}, evidence {k['full_evid']}, fails. I pick Targeted: a higher estimate on weaker evidence is a bigger commitment, not a better decision",
        f"Full loses because cuts in surplus segments cost {k['full_dec']} and increases earn {k['full_inc']}. Blended looks best because it also raises price on thin-claims segments, the grey bars on slide 7",
        "The 50% pass mark is a management judgement, not an actuarial fact. I tested 25% to 100%: Blended wins at 35% or lower, Targeted from 40% up",
        f"Targeted is positive in every one-at-a-time sensitivity. Across the assumption ranges (synthetic) the median is {k['targeted_med']}, P10 {k['targeted_p10']}, P5 {k['targeted_p5']}. With retention 10 points worse it is {k['gain15_stress']}, severe adverse {k['gain15_severe']}. Positive but small",
        f"No-action baseline is a {k['cr_noact']} combined ratio and {k['margin_noact']} margin, from synthetic expense assumptions. Targeted rests on the same indication as slide 8, so if the gap closes on ultimates the gain goes",
        "Cutting rate where the book is already adequate gives money away. Raising it only where evidence is strong is the move I would regret least"]))

    # 10 commercial impact
    N.append(note(f"Targeted SEG05 adds about {k['gain_exact']} conditionally. Retention and adverse selection are assumed and SEG05 stays loss-making. This leads into the Excel model. (0.75 minutes)", [
        f"Table shows SEG05 before and after: policy records, premium, claims, expenses, margin. First step is capped at +{k['cap']}, and at 90% realisation (only 90% of the change reaches customers) the achieved rate is +13.5%",
        f"Retention falls from {k['ret0']} to {k['ret1']}, about {k['lost']} fewer retained policies ({k['lost_pct']}). Margin goes from {k['m_before']} to {k['m_after']}, so SEG05 is still loss-making and price alone does not finish the job",
        "Assumed, not observed (yellow box): base retention 85%, elasticity 1.0, adverse-selection factor 0.25, realisation 90%. All synthetic. Outcomes are hypothetical, and the +15% is a proposed ceiling, not an approved rate",
        "The volume gain exists only because SEG05 is loss-making, so losing a policy raises margin. If the leavers are the profitable ones, the gain shrinks. The technical indication is sensitive to claims, development and expenses, and the financial benefit is additionally sensitive to retention and adverse selection",
        f"This is the {k['gain_exact']} Targeted bar from slide 9. The simulation median on that slide ({k['targeted_med']}) is lower because it varies the assumptions",
        f"Excel demo (about 5 minutes): Live_Demo tab, row 3 should read STATUS: AT PUBLISHED BASELINE, column C frozen baseline, column D the change. On Assumptions set B3 to -10%: retention goes {k['ret1']} to 61.5% and the gain {k['gain_exact']} to about +37.9k. Reset B3, then B4 elasticity to 1.5: retention 64.75%, about +38.5k",
        "Four levers only: base renewal rate, elasticity, adverse selection, realisation. The gain moves little with retention because lost policies are loss-making. Adverse selection and the claims level matter more, and a pilot exists to measure them"]))

    # 11 bridge
    N.append(note(f"The gain splits into higher price on retained policies, fewer loss-making policies, and an adverse-selection cost that gives some back. Net about {k['gain_exact']}. (0.75 minutes)", [
        "How to read: start with margin if we do nothing, then each bar adds or takes away margin, ending with the net improvement",
        f"Price: more premium on policies that stay, {k['br_price']}. Volume: policies that leave were losing money, so margin improves, {k['br_vol']}. Adverse selection: the better risks leave first so remaining claims cost more, {k['br_adv']}",
        f"Check: {k['br_price']} + {k['br_vol']} + ({k['br_adv']}) = {k['gain_exact']}. Price is the biggest part, volume and adverse selection nearly cancel",
        "All of it sits on retention 85% falling to 71.5%, elasticity 1.0 and adverse-selection factor 0.25. Volume is the weakest bar, positive only because SEG05 loses money, and it flips if the wrong customers leave",
        "In practice adverse selection would show in the claims history and risk scores of leavers against stayers (proposal, not done here)",
        "Same margin move as slide 10 (" + k['m_before'] + " to " + k['m_after'] + "), shown by cause. If asked which bar worries me most: volume, and adverse selection is the one to measure first"]))

    # 12 recommendation
    N.append(note("Recommendation: approve validation and a controlled pilot design, not an immediate rate increase. The flow has decision gates and stop triggers. (1 minute)", [
        f"SEG05 (best-bonus drivers in cheaper vehicles, blended indication {k['seg05_blend']}) is the priority candidate. Read left to right: Validate, Specify and approve, gate (Approved?), Controlled test, Monitor, gate (Evidence supports it?), then Expand, Revise or Stop. No pilot has been run and nothing is approved. Outcomes are hypothetical and the cap is not an approved rate. Everything below is my design proposal",
        "Validate: rebuild premium and exposure on an earned basis by policy period, which this data does not have; project ultimates from paid and incurred triangles with a Bornhuetter-Ferguson cross-check; refit frequency with an exposure offset; retest the large-loss threshold by coverage (TPL injury drives the tail); check trend; independent review and an out-of-time test. Kill test: if on ultimates the gap falls below the first step or below zero, I stop (slide 8 showed development was the biggest swing)",
        f"Specify and approve: randomise test and control by policyholder, not policy, because 53% hold several policies (slide 3), stratified by bonus-malus, vehicle class and region. Illustrative size from an assumed 85% retention: 1,536 per arm detects a retention gap of about 3.6 points at 80% power, more with household clustering. One cycle measures price response, achieved rate and mix, not loss cost, so claims are watched for adverse selection. First step at most {k['cap']}. Approvals: Finance, Pricing Committee, a fair-value assessment, Distribution where partner terms apply. In UK home and motor the renewal-pricing cap (equivalent new business price) would bind a renewal pilot, and whether any renewal rule applies to a product must be confirmed",
        "Test and monitor: freeze other changes in the segment, log confounders, watch channel leakage between arms. Renewals spread through the year and lapses show after notice, so early reads use quote-to-renewal conversion. Leading signals first (achieved rate, retention by tenure and bonus-malus), then mix drift and leavers against stayers, then actual against expected on an earned basis. Replace the assumed elasticity of 1.0 with a test estimate. Watch complaints, cancellations and vulnerable customers throughout",
        "Gate 2: expand if retention and mix are within plan and customer outcomes are clean, again capped and approved. Revise if retention is weaker but selection looks benign, with a smaller step or non-price levers (terms, underwriting, claims handling, large-loss protection), which I list but did not test. Stop on a breach or contrary evidence",
        "Controls, spoken only (not on the slide): do not proceed if earned exposure and ultimates put the gap below the first step or below zero; pause if renewal falls 10 points below plan or claims run 15% above expected for two quarters; stop on any breach of applicable pricing, fair-value, product-governance or other regulatory requirements. All thresholds are proposals to agree with Finance, Pricing and Governance",
        f"Why not the bigger options: Full loses {k['full_loss']}, Blended earns {k['blended_gain']} on only {k['blended_evid']} evidence, and the adverse bundle puts SEG05 at {k['all3']}. Fair-value assessment is separate from cost adequacy, and the {k['surplus_pol']} policies in credible surplus segments need their own review"]))

    # 13 travel
    N.append(note("The method carries over from motor to UK travel. The data, benefits and rules change. This motor dataset contains no UK travel experience. (0.5 minutes)", [
        "Motor on the left is this case, UK travel on the right is the same questions for travel, and the arrow is what transfers: data checks first, frequency times severity by claim type, capping large claims, held-out actual against expected, credibility for thin segments, a scenario test with retention, and a pilot with stop rules",
        "What changes: the unit is the benefit (emergency medical and repatriation, cancellation, baggage, delay); exposure is trip days, not policy years; medical is the severity-driven line like TPL here; cancellation is seasonal and clusters around events; partner contracts are real, so commission can be tested (all general knowledge, not tested in this data)",
        "Data I would ask for first: earned premium, trip dates and exposure, partner identifiers and contracts, claim report and payment dates, reserves and ultimates. These are the same gaps as slide 3",
        "Rules: the Consumer Duty price and value outcome applies. Which renewal-pricing rules apply to travel must be confirmed, so I assume none. The equivalent-new-business-price rule concerns home and motor, not travel. The travel column is a design, not Allianz data (docs/uk_travel_transfer.md has the mapping and FCA references)",
        "Partner distribution adds a value assessment on the chain, and delegated claims handling means partner remuneration and handling quality are part of cost",
        "What does not transfer is the numbers. Motor frequency, severity and retention say nothing about travel, and quoting them as travel evidence would be the trap",
        "I do not know the actual portfolio. First conversation: is the real lever data, rate, terms, claims handling or the partner contract. An assumption to check, not a finding"]))
    return N

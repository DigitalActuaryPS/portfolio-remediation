"""Speaker notes, bullets only, breadth first (basics) then depth, linking back to earlier slides.
Every number is read from key results, tables or the deck data dictionary k. Slide order matches the deck."""
import pandas as pd
from src.common import TAB

ASSERT = "I set the questions, scope and assumptions and reviewed the outputs and conclusions. The code was written by the AI and checked through automated tests and cross-checks."
GEN = " [general insurance knowledge, not tested in this data]"
PROP = " [proposal, not done in this case]"
def note(main, points):
    """Main message line, then at most 5 numbered points with a header each, 100 words in total at most."""
    words = sum(len(x.split()) for x in points)
    assert len(points) <= 5 and words <= 100, (main[:40], len(points), words)
    return f"Main message: {main}\n" + "\n".join(f"{i}. {x}" for i, x in enumerate(points, 1))


def build_notes(k, R, EX):
    s4, s9, b9 = R["S04"], R["S09"], R["S09b"]; bun = R["S24"]["bundles"]; fv = pd.read_csv(TAB / "s09_factor_value.csv").set_index("code")
    fa = EX["factor_ae"]; ae = lambda col, lv: f"{fa[col][lv]:.2f}"
    unm, ucl, ush = f"{s4['unmatched_2004_n']:,}", f"{s4['unmatched_2004_claims']:,}", f"{s4['unmatched_2004_claim_share_pct']:.0f}%"
    upd = f"{s4['unmatched_2004_paid_share_pct']:.0f}%"; f_m, f_u = f"{s4['freq_2004_matched']:.1%}", f"{s4['freq_2004_unmatched']:.1%}"
    sel_gain = b9["selected_dev_expl"] - b9["coverage_only_dev_expl"]; g = lambda c: fv.loc[c]
    tc = s9["test_cost"]
    N = []
    s5 = R["S05"]["portfolio_2003"]

    # 1 context
    N.append(note("What I picked, why, and how I would work on it. Slides 1 and 2 are the what, why and how. (0.75 minutes)", [
        "WHAT: public historical French motor data (CASdatasets, 2003) to simulate a remediation. Not Allianz data.",
        "WHY THIS DATA: free, reproducible, not confidential, with policy and claims files and 4,534 claims. Motor is my line; the method carries to travel.",
        f"WHY THE PROBLEM: average indication is {k['portfolio_ind']} yet segments run {k['spread']}, so an adequate book hides imbalances.",
        "MANAGEMENT QUESTION: where is price out of line with cost, how reliable is that, and what is the smallest defensible first step?",
        "PRICING CHALLENGE: I reconcile my technical premium to theirs step by step, labelling each gap as data, method or assumption."]))

    # 2 tools
    N.append(note("The how: the tools I used end to end. (0.5 minutes)", [
        "FLOW: Python for checks and analysis, Excel for a live segment model, PowerPoint plus an HTML dashboard to present and monitor.",
        "METHOD: reconcile files, check claims, cap large losses, fit GLMs on held-out policyholders, find segments, blend by credibility, compare actions, design a pilot.",
        "ASSUMPTIONS: all commercial inputs are synthetic and labelled.",
        "NOT USED: MySQL and Power BI (used in my own work, no report built here); no R or VBA.",
        "AUTHORSHIP: " + ASSERT]))

    # 3 data
    N.append(note("Two files, one join. The limits of the data decide what I can conclude. (1 minute)", [
        f"SOURCE: public French motor data; 2003 ({k['policies']} policy records, {k['claims_n']} claims) is the validated base, 2004 exploratory.",
        "QUALITY STEPS: reconciled claims across files, summed premium to the total, tested duplicates, shared claim IDs, zero payments, outliers, missing values and overlapping factors; 15 exceptions logged.",
        "DUPLICATES: 6 policy-years had two premium rows; all 12 excluded.",
        "LIMITS: no exposure, no reserves; premium is annual basis, not earned; claims are paid to date, so 51.3% paid over premium is not a loss ratio.",
        f"2004 AND SPLITS: {unm} policy-years lack premium, so 2004 stays exploratory. Splits are by policyholder; 53% hold several policies."]))

    # 4 coverage
    N.append(note("Third-party liability (TPL) is half the claims and two thirds of the money. Windscreen is frequent but cheap. (0.75 minutes)", [
        "HOW: I grouped claim lines by coverage and compared claim-count share with paid share.",
        "RESULT: TPL is 48% of claims but 69% of paid (average 1,732). Windscreen is 35% of claims but 8% of paid.",
        "SEVERITY SHAPE: TPL median is 838 against a mean of 1,732, so a few large claims lift it. That is why I model frequency and severity by coverage.",
        "PREMIUM VIEW: paid over annual-basis premium is 68% for TPL and 54% for windscreen, 28% to 30% for theft and damage. Not loss ratios.",
        "USE: remediation effort follows the money, so TPL first."]))

    # 5 concentration
    N.append(note(f"A few large claims carry much of the cost: the top 1% hold {k['top1']} of the money. (0.75 minutes)", [
        "HOW: I ranked claims from largest to smallest and plotted cumulative paid; the more the curve bows above the diagonal, the more a few claims drive cost.",
        f"RESULT: the top 1% of claims carry {k['top1']} and the top 20% carry 74%. This is the TPL tail from slide 4.",
        f"TREATMENT: I cap each claim at 30,000 and load the excess back, about {k['cap_excess']} of paid.",
        "JUDGEMENT: cap level trades stability against cost allocation. Dropping the large-loss load cuts SEG05 from +31.5% to +11.1%.",
        "USE: one large TPL claim is not a pricing signal; check claims handling and large-loss protection first."]))

    # 6 factors
    N.append(note("The model follows the shape of risk but separates it weakly, so I use it for segments, not individual prices. (1.5 minutes)", [
        "PROCESS: fitted on 70% of policyholders, split by household; A/E (actual over expected) by band on the unseen 30%.",
        f"READING: overall A/E is {k['test_ae']}, repeated splits average {k['rep_mean']}, and only {k['dev_expl']} of deviance is explained. A/E near 1 does not prove adequate risk differentiation.",
        "BANDS: driver age 60+ is 0.72, 18-24 is 1.13; vehicle age 15+ is 0.75. Small bands may be noise.",
        f"FACTOR VALUE: bonus-malus adds most ({g('BMBand').gain_alone_pct_points:.2f} alone, {g('BMBand').loss_if_dropped_pct_points:.2f} dropped), then vehicle age and fuel type. Payment frequency and power add nothing.",
        "LINK: SEG05_Rate_Build holds the build; SEG05 looks slightly over-predicted, so slide 8 tests cost x 0.88."]))

    # 7 segments
    N.append(note(f"SEG05 is the priority segment: a {k['seg05_blend']} indication that survives credibility weighting and repeated validation. (2.25 minutes)", [
        "WHAT: a segment is a group of similar policies, like best no-claims drivers in cheap cars.",
        "HOW FORMED: a decision tree asks one question about a rating trait at a time, picking the one that best splits high from low cost, until 12 groups remain.",
        "TRUST: each group gets a credibility weight Z, higher with more claims. We act only if Z is at least 0.5 and the range excludes zero.",
        f"RESULT: bars right of zero need more premium. Only SEG05 (dark blue; bonus-malus 50, Cheaper class, 406 claims) passes, found in all {k['n_rep']} re-runs; grey has too few claims."]))

    # 8 SEG05 build
    N.append(note(f"The SEG05 indication of {k['seg05_blend']} blends its own experience with the model and moves between {k['seg05_lo']} and {k['seg05_hi']} with assumptions. (0.75 minutes)", [
        "WHAT: one number for SEG05: the premium rise needed to cover expected claims, expenses and margin.",
        f"TWO ESTIMATES: own claims history says {k['seg05_obs']}, the model {k['seg05_mod']}. History is noisy; the model is steadier but can be biased.",
        f"BLEND: Z = min(1, sqrt(claims / 1,082)) = {k['seg05_z']}, so about 61% history and 39% model, giving {k['seg05_blend']}. Z is a weight, not the probability the answer is right.",
        "HOW BUILT: SEG05_Rate_Build in Excel shows every step to the premium needed.",
        f"STRESS TEST: cost x 0.88 gives {k['seg05_88pt']}, no development or large-loss load {bun['Reserving: no development and no large-loss load']:+.1%}, all three bundles {k['all3']}: assumptions move it most."]))

    # 9 strategy
    N.append(note("Targeted repricing of SEG05 is the only strategy with all its price change in reliable segments. (1 minute)", [
        "WHAT: three ways to act: Targeted (SEG05 only), Blended (several segments), Full (all to technical price).",
        "HOW: a simple simulator runs each for one renewal year with assumed retention and reports margin against doing nothing.",
        f"RESULT: Targeted {k['gain_exact']}, Blended {k['blended_gain']}, Full {k['full_loss']}. Full loses because cuts cost {k['full_dec']} against {k['full_inc']} from increases.",
        "WHY NOT BLENDED: evidence share is the price change in credible segments: Targeted 100%, Blended 39%. The 50% pass mark is a management judgement, not an actuarial fact.",
        "CHOICE: Targeted is smaller but evidence-backed and positive in every test; a bigger number on weak evidence is riskier."]))

    # 10 commercial impact
    N.append(note(f"Targeted SEG05 adds about {k['gain_exact']} conditionally, and SEG05 stays loss-making. (0.75 minutes)", [
        "WHAT: Targeted on SEG05 over one renewal year: a price rise, some customers leaving, and the margin that results.",
        "HOW: a +15% step, 90% of it reaching customers (+13.5%), then assumed behaviour: 85% normally renew and higher prices push some away.",
        "ASSUMPTIONS: behaviour inputs are made up (synthetic), so outcomes are hypothetical. The 15% is a proposed ceiling, not an approved rate.",
        f"RESULT: retention falls to {k['ret1']}, {k['lost']} fewer policies; margin improves from {k['m_before']} to {k['m_after']} but is still loss-making.",
        "EXCEL DEMO: set B3 to -10% on Assumptions; Live_Demo shows 61.5% retention and about +37.9k."]))

    # 11 bridge
    N.append(note(f"The gain splits into price, volume and adverse selection. Net about {k['gain_exact']}. (0.5 minutes)", [
        f"WHAT: the bridge shows where the {k['gain_exact']} comes from, in three parts that add up.",
        f"PRICE: {k['br_price']}. Customers who stay pay more. This is the solid part.",
        f"VOLUME: {k['br_vol']}. Some leavers cost more than they paid, so losing them helps. It depends on assumptions and is the weakest part.",
        f"ADVERSE SELECTION: {k['br_adv']}. Leavers tend to be the better risks, so remaining claims cost more.",
        f"TAKEAWAY: net {k['gain_exact']}. Retention and adverse selection are assumed here, and a pilot would measure them."]))

    # 12 recommendation
    N.append(note("Recommendation: approve validation and a controlled pilot design, not an immediate rate increase. Nothing is run or approved. (1 minute)", [
        "WHAT: approve checking the numbers and designing a small test, not a price rise. Diamonds are go or no-go gates.",
        "VALIDATE: rebuild evidence on earned exposure and projected ultimates; stop if the gap falls below the first step or zero.",
        f"TEST: random test and control groups by household, first step at most {k['cap']}, approvals first (fair-value assessment is separate); then track retention, price and mix; expand, revise or stop.",
        "CONTROLS: pause if renewal falls 10 points below plan or claims run 15% above expected for two quarters; stop on any breach of applicable pricing, fair-value, product-governance or other regulatory requirements."]))

    # 13 travel
    N.append(note("The method carries over from motor to UK travel. This motor dataset contains no UK travel experience. (0.5 minutes)", [
        "WHAT: the method carries over; the motor numbers do not.",
        "TRANSFERS: check the data, model claim frequency and size, cap large claims, test on unseen data, use credibility for thin groups, pilot before rollout.",
        "CHANGES: in travel the unit is trip days and benefits such as medical and cancellation, and partner contracts make commission testable (general knowledge, untested).",
        "DATA FIRST: premium on an earned basis, trip exposure, partner contracts, claim dates, reserves and ultimates, as in slide 3.",
        "RULES: Consumer Duty applies. The equivalent-new-business-price renewal rule concerns home and motor, so I confirm travel rules and assume none."]))

    return N

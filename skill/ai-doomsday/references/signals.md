# Signals, thresholds, scale and triggers

Max points in [brackets]; they must match `scripts/config.py`. Update cadence in
parentheses. Record status in report.json as `green`/`yellow`/`red`/`black`/`black2`, and
for qualitative signals as `q0`/`q25`/`q50`/`q75`/`q100`/`q150`/`q200` (beyond red: see
"Beyond red"). "bp" = basis points (Polish report: "pb").

## Contents
- Counting rules
- Outlook
- Beyond red
- Lasting effects
- A. Debt [300]
- B. Capex and cash flows [150]
- C. Demand and adoption [150]
- D. Hardware [150]
- E. Macro [100]
- F. Power and infrastructure [50]
- G. Token prices and open-weight models [100]
- Scale, triggers

## Counting rules
One event, one signal. A discrete event – a deal, default, downgrade, regulatory change,
project delay, price-list change, model release – raises the status of one signal only: its
primary signal below. Other signals whose definitions mention it record it in `note`
without a status change. Measured series (yields, spreads, CDS levels, rental rates,
prices, reported capex and FCF, index readings) are not events: each reading counts in its
own signal, even when the same news moved several of them. Triggers and
`heavy_credit_event` follow the primary signal.
    credit events listed in A8 (downgrades, defaults, failed refinancing, margin calls,
      redemption limits, ABS/CMBS tranche marks, down rounds, tenant force majeure or
      payment deferral claims)                                          → A8
    securitizations, SPVs, sale-leasebacks, private-credit deals, ABS rules and
      exemptions                                                        → A6
    capex guidance changes (US hyperscalers and Chinese platforms)      → B1
    Chinese state funds ("national team") buying shares                 → B4 (note only)
    ballot measures, bills, executive orders, pledges by elected officials, utility
      rules shifting grid costs to data centers, tax-break repeals, federal permitting
      changes                                                           → C5
    moratoria in force that stop data-center projects                   → F1
    share of planned capacity under such measures (a measured series)   → B5
    memory order cuts or increases by buyers (any region)               → D2
    AI-chip trade: US export licences, Chinese import approvals, chips held up at a
      border, vendor inventory write-downs                              → D5 (note;
      status only when a vendor reports a write-down or cuts guidance because of it, and
      then as weakening demand)
    server depreciation period changes                                  → D4
    data-center project delays and cancellations without a payment claim → F1
    Fed decisions and statements                                        → E3
    Bank of Japan decisions and statements                              → E4
    frontier model price-list changes                                   → G2
    open-weight model releases                                          → G4
An event that fits none of these counts in the signal whose definition names it most
directly; say which in `note`.

Correlated series. A2, A3, A5 and A7 are different readings of one price of credit risk
(group `credit_spreads`). When two or more of them reach a higher status within 14 days of
each other for one cause, declare a joint move in report.json `correlated_moves` with that
cause. The script then counts the member with the largest rise in full; for the others
their level before the move counts in full and their rise in it at 50% (🟡→🔴 on 40 points:
20 + 10 = 30). This holds for as long as each keeps the status it had in the move; a member whose status changes
leaves it, and the move ends below two members. Signals of the group that move for
different reasons (e.g. A7 on one neocloud's refinancing, A3 on the broad market) are not
a joint move and count in full. Joint or not, report the A2/A3 reading as sector or
systemic stress (interpretation under A).

## Outlook
Since 2026-11-06 the barometer also moves on uncertain, dated information about the coming
days: a decision whose outcome would change a signal's status. Record it in the signal's
`outlook`: {status, probability, decision_date, basis, basis_en, source,
probability_source}.
- `status`: the status the signal would reach if it happens – higher or lower than the
  current one (the barometer moves both ways). Never ⚫/⚫⚫/q150/q200: those need a
  confirmed reading.
- `probability` (0–1) and `probability_source`:
  `market` – a prediction market with stated resolution criteria and volume ≥ USD 50k,
  CME FedWatch/OIS, options; use the quoted probability. A market without published
  resolution criteria is not a reading.
  `scheduled` – a dated decision point (a vote, a meeting, a regulator's deadline, a law
  taking effect) with the decision makers' public positions; your own estimate, at most
  0.6 (the script caps it), with the reasoning in `basis`.
  Rumours and single-source reports without a decision date are not an outlook – they go
  through the corroboration rule and `unconfirmed`.
- `decision_date`: when it will be decided, at most 30 days after the report date; later
  decision points go into the calendar only.
- Points: share + 0.5 × probability × (outlook share − current share), up or down. E.g. C5
  🟡 10/20 with an outlook of 🔴 at 0.6 → 13/20; E3 🔴 40/40 with an outlook of 🟢 (a cut)
  at 0.8 → 24/40. With an `unconfirmed` reading on the same signal the larger effect
  counts, not the sum.
- After `decision_date` the script drops it: record the actual outcome as a confirmed
  reading. It is carried in a short report until then.
- An outlook never sets a trigger, `heavy_credit_event`, a lasting event or
  `stacked_events`, and never forces a full report.
- Forecasting is fair game in the text too, but the score moves only through `outlook`
  readings that meet these rules.

## Beyond red
Since 2026-11-06 a signal, a category and the score may exceed their maximum. Max points
and category budgets stay the reference (100%); nothing is clipped.
- Measured signals with numeric thresholds: ⚫ (`black`, 150%) when the reading exceeds
  the 🔴 threshold by at least the width of the 🟡 band; ⚫⚫ (`black2`, 200%) at twice that
  width. Example A3: 🟡 3.5–5% (width 1.5 pp) → ⚫ > 6.5%, ⚫⚫ > 8%. The exact levels are
  written under each signal.
- Signals whose 🔴 is a count or a run (A5, C1, C2, D1, D3, D6): ⚫ = the 🔴 condition met
  twice over, ⚫⚫ = three times over (the same steps as red + 1 and + 2 band widths), e.g.
  A5 6+ issuers, D6 negative 4 months in a row. Written under each signal.
- Qualitative signals (C3, F1): `q150` / `q200` for situations clearly beyond the q100
  description; written under each signal.
- Event signals (A6, A8, B1, C5, D4, F1, G2): each additional confirmed
  🔴-level event active at the same time as an earlier one adds 50% of the signal's points,
  up to 200%. Record their number in the signal's `stacked_events` (every additional
  active 🔴-level event, lasting ones included; the script never lets it fall below the
  number of the signal's active 🔴-level lasting events minus one). It counts only while
  the status is 🔴/⚫/q100 or higher.
- No ⚫ level: B1, C4, C5, D2, D5, E1, E2, E3, G1, G2 – a worse reading stays 🔴 (B1, C5
  and G2 can still stack events).
- ⚫, ⚫⚫, q150 and q200 always force a full report and a notification. They need a
  confirmed reading: never from `unconfirmed` (the script rejects it).

## Lasting effects
An event whose effect lasts does not expire with a fixed window (A8 30 days, A6 90 days,
the 90-day rule for readings): it counts as long as the effect lasts, also forever.
- Every event in report.json `events`, and every event a status rests on, gets
  `duration`: `transient` or `lasting`.
- Lasting by default: default, bankruptcy, downgrade to speculative grade, redemption
  gates, ABS/CMBS tranche default or downgrade, lab round or IPO at a lower valuation,
  moratorium in force, cancelled signed contract, hyperscaler depreciation-period cut, Fed
  hike while 10Y > 5.25%.
  Transient by default: postponed issue, declined option, oversight, delivery delay,
  price-list change, model release – unless the effect turns out to last; then make it
  lasting and say why in `note`.
- A lasting event goes into report.json `lasting_events` once, with `effect`/`effect_en`
  (what lasts), `ends_when`/`ends_when_en` (an observable end condition, e.g. "rating
  raised back to investment grade", "fund lifts redemption limits", "moratorium
  repealed", "loan repaid or restructured without loss"; null = irreversible: bankruptcy,
  default with debt written down, a cancelled contract with no replacement) and
  `status_floor` (the status it keeps in its signal, e.g. A8 `red`). The script carries it
  from day to day and keeps the signal at least at that status; STALE_DAYS and the A8/A6
  windows don't apply to it. It ends only through `lasting_events_ended` with a dated
  source showing that `ends_when` is met.
- An active lasting A8 event at 🔴 keeps `heavy_credit_event` (A ≥ 210) for as long as it
  lasts. An unconfirmed reading never creates a lasting event.

## A. Debt [300]
A1. US 10Y yield (market close; confirm with FRED DGS10; daily) [50]
    🟢 < 4.5% | 🟡 4.5–5.25% | 🔴 > 5.25%
    ⚫ > 6.0% | ⚫⚫ > 6.75%
A2. AI premium: spread of AI companies' debt minus the spread of the whole investment-grade
    bond market (news: Goldman, ICE; reference: FRED BAMLC0A0CM) [40]
    🟢 < 20 bp | 🟡 20–50 bp | 🔴 > 50 bp
    ⚫ > 80 bp | ⚫⚫ > 110 bp
A3. High-yield spread (FRED: BAMLH0A0HYM2, daily) [40]
    🟢 < 3.5% | 🟡 3.5–5% | 🔴 > 5%
    ⚫ > 6.5% | ⚫⚫ > 8%
A4. Debt share of hyperscaler capex funding (quarterly) [30]
    🟢 < 20% | 🟡 20–40%, or > 40% but at most 5 pp above its average of the previous 4
    quarters | 🔴 > 40% and more than 5 pp above that average
    ⚫ > 60% | ⚫⚫ > 80% (each also more than 5 pp above that average)
    The relative part keeps a share that has settled at a new, higher level from staying
    🔴 for good. With fewer than 4 previous quarters in "HISTORIA DO PROGÓW", use > 40% = 🔴
    and set `preliminary: true`.
    Off-balance-sheet structures (SPVs or sale-leasebacks of GPUs or data centers, e.g.
    Amazon's ~USD 8bn GPU SPV reported by the FT on 2 Oct 2026) are debt-like funding that
    the reported debt share does not capture. Note them in `note` with amount, date and
    status (explored / closed); they don't change the debt share or the A4 status – under
    the counting rules such a deal counts in A6.
A5. AI sector CDS: number of large AI issuers (hyperscalers, Oracle, neoclouds, SoftBank
    Group) with a record 5-year CDS in the last month (news) [35]
    SoftBank Group is the most leveraged financier of AI labs and data centers (OpenAI,
    Stargate); a record in its CDS counts like any other issuer's. Its yen and dollar bond
    spreads are a confirming reading.
    🟢 0 | 🟡 1–2 | 🔴 3+ or CDS doubling within 3 months
    ⚫ 6+, or CDS ×4 within 3 months | ⚫⚫ 9+, or CDS ×8 within 3 months
A6. Data-center securitization and private credit: data-center ABS/CMBS issuance volume,
    their spreads vs other ABS, changes in standards (regulation, ratings), share of risk
    retained by sponsors in new deals (reference: ~30% in 2026), scope of regulatory
    exemptions (e.g. the SEC position of 29 Jul 2026 exempting some data-center
    securitizations from ABS rules), SPV structures financing GPUs alone (e.g. Amazon's
    USD 8bn SPV of 2 Oct 2026; see also A4, D4) [30]
    🟢 stable spreads, no loosening of standards, sponsor risk retention ≥ 25% |
    🟡 fast volume growth (> 30% y/y), loosening standards, or risk retention down to
       10–25% |
    🔴 widening data-center ABS/CMBS spreads, risk retention < 10%, or regulatory exemptions
       extended to securitizations of GPUs alone or other fast-depreciating assets
    A regulatory exemption covering data-center securitizations in general counts as
    loosening standards (🟡). 🔴 requires one of these, confirmed by a reading: data-center
    ABS/CMBS spreads widening vs other ABS over at least two readings; actual risk retention
    below 10% in closed deals; or an exemption applied to a closed securitization of GPUs
    alone or other fast-depreciating assets. Deals that are only being explored or
    negotiated stay 🟡 and go into `note`.
    A status based on an event (a regulatory change or exemption, loosening of standards,
    risk retention in a closed deal, an exemption applied to a closed deal) holds for 90
    days from the event; give its date in `note`. After that the signal falls back to what
    its measured readings (spreads, issuance volume, risk retention in recent deals)
    support, unless a new event confirms the status. A lasting event (see "Lasting
    effects") keeps its status until it ends, not for 90 days.
A7. Neocloud premium: cost of neocloud debt and GPU-backed loans (company filings, CDS,
    news on financing terms) minus the investment-grade yield (10Y + IG spread) [35]
    🟢 < 200 bp | 🟡 200–500 bp | 🔴 > 500 bp
    ⚫ > 800 bp | ⚫⚫ > 1100 bp
    Use only readings no older than 90 days.
A8. Credit events (news from the last 30 days; lasting events until they end – see
    "Lasting effects") [40]
    🟢 none
    🟡 LIGHT: postponed or withdrawn IPO or issue, provided valuation and access to funding
       did not fall at the same time (e.g. a new round at a higher valuation); a single
       postponed bond issue; a tenant invoking force majeure or asking to defer payments
       on a debt-financed data-center project
    🔴 HEAVY: downgrade of an AI company to speculative grade; failed refinancing or
       emergency issue by a neocloud; default on a GPU-backed loan, an Nvidia guarantee
       being called, or a margin call on a loan secured by GPUs, lab equity or shares of
       AI holdings (e.g. SoftBank's margin loan secured by Arm shares); redemption
       limits at a private credit fund or BDC exposed to AI or data centers; downgrade,
       default, or a mark clearly below par on a data-center ABS/CMBS tranche; an AI lab
       round or IPO at a clearly lower valuation; such a force majeure or deferral claim
       once the landlord accepts it, payments are actually withheld, or the project's debt
       is marked down or downgraded
    Heavy event: set `heavy_credit_event: true` (the script lifts category A to at least
    210) and run a full report.
Interpretation: high AI premium (A2) with a low junk spread (A3) = sector stress; both
rising = systemic stress.

## B. Capex and cash flows [150]
B1. Capex guidance of Alphabet, Microsoft, Amazon, Meta, Oracle (quarterly; between
    earnings only material news); Chinese platforms Alibaba, Tencent, ByteDance, Baidu as
    a secondary measure [40]
    🟢 rising or unchanged | 🟡 growth paused at 2+ companies | 🔴 guidance cut by a major
    hyperscaler (not when the cut is purely an accounting change)
    A capex cut by a Chinese platform raises B1 to 🟡 at most and is never a trigger:
    Chinese AI spending is funded mostly by own cash, state banks and equity, and a cut
    there reflects local competition and regulation more than the US investment cycle.
    It matters for memory and HBM demand – say in `note` how it relates to D2 and D6.
B2. AI stocks vs their home market: hyperscalers vs S&P 500 (e.g. MAGS ETF vs S&P 500);
    Korean AI memory makers (SK Hynix, Samsung Electronics) vs KOSPI; Japanese AI chip
    suppliers (Advantest, Tokyo Electron) vs TOPIX [25]
    🟢 outperforming YTD | 🟡 underperforming by 0–10 pp | 🔴 underperforming by > 10 pp
    ⚫ underperforming by > 20 pp | ⚫⚫ by > 30 pp
    Score each of the three measures in local currency and take the higher-risk status
    (several measures rule); give all three in `note`. The KOSPI and TOPIX measures
    weigh their companies equally.
B3. Combined free cash flow (FCF) of Alphabet, Microsoft, Amazon and Meta as % of their
    combined capex (quarterly, from filings; state which capex definition each company
    uses) [55]
    🟢 > 25% | 🟡 0–25% | 🔴 < 0 (combined negative)
    ⚫ < −25% | ⚫⚫ < −50%
B4. Chinese AI stocks: drawdown of the STAR 50 index (Shanghai, AI chips and hardware) and
    the Hang Seng Tech index (Hong Kong, AI platforms) from their 52-week closing high
    (daily; Shanghai Stock Exchange, Hang Seng Indexes) [15]
    🟢 < 15% | 🟡 15–30% | 🔴 > 30%
    ⚫ > 45% | ⚫⚫ > 60%
    Score both indices and take the higher-risk status; give both in `note` with the date
    of the high. Confirming readings for `note`: A-share margin financing balance
    (Shanghai and Shenzhen exchanges; a fall over 10+ sessions = forced deleveraging),
    Southbound net flows into Hong Kong (HKEX Stock Connect), large lock-up expiries of AI
    chip IPOs.
    State funds ("national team", e.g. Central Huijin) buying shares or ETFs: record it in
    `note`; it never lowers the status. An index held up by state buying is not a market
    price.
    Why and how much: Chinese AI valuations deflate in public, retail-driven markets, but
    Chinese AI is funded mostly by own cash, state banks and equity rather than by the
    private credit, ABS and GPU-backed loans that categories A and D track. A fall here is
    a valuation and sentiment reading, not a credit event: it is not part of the
    correlated `credit_spreads` group and never sets `heavy_credit_event` on its own (a
    credit event of a Chinese AI company still counts in A8). Separate China-specific
    causes (regulation of platforms, property, US–China tensions, tax payments) from AI
    causes in `note`. The 52-week window lets a long bear market fade out of the status:
    once the old high drops out, the drawdown is measured from a lower one.
B5. US data-center capacity at political risk: share of the planned US data-center
    pipeline (GW, projects not yet under construction) located in jurisdictions where a
    moratorium or pause is in force, pledged by an elected official, or pending a vote or
    rule within 90 days (Cleanview, SemiAnalysis, Data Center Watch; state and county
    records) (weekly; on new decisions) [15]
    🟢 < 15% | 🟡 15–30% | 🔴 > 30%
    ⚫ > 45% | ⚫⚫ > 60%
    Give in force / pledged / pending separately in `note`. A pledge counts until a
    legislature rejects it or the official drops it. Use one tracker's figures for the
    whole share (don't mix GW of one with the pipeline of another) and name it.
    Why: projects already under construction mostly proceed; the risk sits in the part of
    the pipeline that capex plans (B1) and lab compute commitments assume but that has no
    permit yet. A measured series: it counts alongside F1 and C5 (counting rules).

## C. Demand and adoption [150]
C1. Ramp AI Index: % of businesses paying, spend per employee (median, top 10%, top 1%)
    (monthly/weekly) [45]
    Median: 🟢 rising | 🟡 flat 2+ months | 🔴 falling 2+ months
    ⚫ falling 4+ months | ⚫⚫ falling 6+ months
C2. Census BTOS: % of firms using AI (biweekly) [20]
    🟢 rising | 🟡 flat 2+ readings | 🔴 falling 2+ readings
    ⚫ falling 4+ readings | ⚫⚫ falling 6+ readings
C3. Lab revenue (run-rate) and cloud growth (news, quarterly) [30] – qualitative
    q150: a leading lab's reported run-rate revenue falls, or a major cloud reports AI
    revenue down y/y | q200: a leading lab cannot fund its operations (rescue financing,
    distressed sale, insolvency)
C4. Deployment ROI vs adoption (quarterly or on new surveys): share of firms reporting a
    measurable AI impact on EBIT and share abandoning most AI initiatives [35]
    🟢 ROI rising, abandonment falling | 🟡 stable or mixed | 🔴 ROI falling and
    abandonment rising
C5. Political and regulatory backlash against AI build-out: ballot measures, bills,
    executive orders, pledges by elected officials, utility-commission rules shifting grid
    costs to data centers, repeal of tax breaks, federal permitting changes (news; event
    signal) [20]
    🟢 no material action in the last 90 days | 🟡 local bans or moratoria, pledges by
    state officials, a bill passing one chamber, a cost-shifting rule proposed | 🔴 a
    state law or rule in force that restricts data centers or shifts their grid costs,
    repeal of a state tax break, or a federal measure restricting build-out
    Transient events count for 90 days; a law or rule in force is a lasting event. Each
    further 🔴-level state or federal measure active at the same time stacks. Moratoria in
    force that stop projects count in F1, not here. Upcoming votes and rule deadlines
    within 30 days are typical `outlook` readings.
    Why it sits in C: it measures society's licence for the build-out – the demand side of
    politics – not the supply of power (F1) or capacity (B5).

## D. Hardware [150]
D1. H100/B200 GPU rental rates: spot/on-demand and 1-year+ contracts (weekly; e.g. Ornn
    OCPI, Silicon Data) [40]
    🟢 rising | 🟡 flat 2+ months, or spot down ≥ 15% in a month with stable contracts (early
    warning: smaller providers dumping capacity) | 🔴 contracts down 3 months in a row, or
    spot and contracts falling together
    ⚫ contracts down 6 months in a row | ⚫⚫ 9 months in a row
D2. DRAM prices and demand: contract and spot prices, and buyers' order revisions by
    region (TrendForce weekly prices and press releases, memory makers' earnings calls,
    analysts' channel checks) [25]
    Price (contract): 🟢 rising | 🟡 flat | 🔴 falling
    Demand (server DRAM and HBM orders for the current and next year):
    🟢 orders revised up or unchanged in every buyer region
    🟡 one buyer region cuts orders outside long-term agreements (LTAs), or cuts below 3%
       of global DRAM bit demand, and other regions absorb the volume (e.g. Chinese cloud
       providers cutting non-LTA 2027 server DRAM orders from early Q4 2026, absorbed by
       North American ones – TrendForce, 25 Nov 2026)
    🔴 North American hyperscalers cut orders, LTA volumes are cut or renegotiated, two or
       more regions cut at once, cuts reach 3% of global bit demand or more, or an industry
       forecaster or memory maker lowers next year's bit-demand forecast
    Score both measures and take the higher-risk status (demand usually moves first;
    prices follow months later). Give in `note`: which region, LTA or non-LTA, the share
    of global demand if estimated, whether others absorbed it, and the reason given
    (weaker AI demand vs no GPUs to pair with the memory vs high inventory). A cut caused
    by missing GPUs still counts – the memory is not bought either way – but say so. A
    demand reading stays valid until the next update from the same source (90-day rule).
    Forecasts of future price moves beyond 30 days go into the calendar, not the status.
D3. Memory makers' inventories (DIO) and capex (quarterly) [15]
    🟢 inventories stable or falling | 🟡 rising 2 quarters in a row | 🔴 rising 3+
    quarters in a row
    ⚫ rising 6+ quarters in a row | ⚫⚫ 9+ quarters in a row
    Count consecutive quarterly increases in DIO for the same company. If makers disagree,
    use the one with the most quarters of history and say so in `note`; don't mix different
    makers in one series.
D4. GPU residual value: used H100 and A100 prices (Compute Exchange, Hashrate Index,
    ServerBuyback) and changes to server depreciation periods in hyperscaler filings [25]
    🟢 prices stable or rising | 🟡 down 15–30% in a quarter | 🔴 down > 30% in a quarter,
    or a hyperscaler shortens its depreciation period
    ⚫ prices down > 45% in a quarter | ⚫⚫ down > 60%; each further hyperscaler that
    shortens its depreciation period while an earlier cut is active stacks (event signal)
    Valuations of installed GPUs in SPV or sale-leaseback deals (e.g. Amazon's GPU SPV) are
    market readings of residual value: once such a deal closes, record the implied value
    per GPU (or as % of purchase cost) with GPU model, date and source, and use it as a
    reading for D4: compare it with the market price of the same GPU model in the previous
    quarter and apply the thresholds to that change. The deal itself counts in A6 (counting
    rules). Deals only being explored go into `note`.
D5. Production bottlenecks (on TSMC and memory makers' earnings): CoWoS packaging
    capacity, DRAM wafer allocation to HBM [20]
    🟢 bottleneck persists (shortage continues) | 🟡 bottleneck easing with stable demand |
    🔴 bottleneck easing with weakening demand (oversupply risk)
D6. South Korea's semiconductor exports: preliminary data for the first 10 and 20 days of
    the month (Korea Customs Service, released around the 11th and 21st) and the full month
    (Ministry of Trade, Industry and Energy, 1st of the following month) [25]
    Measure: year-on-year change in exports per working day (daily average). Holidays such
    as Chuseok and Lunar New Year move between months and distort unadjusted figures by
    tens of percent – never score an unadjusted change.
    🟢 > +10% y/y | 🟡 0 to +10% y/y | 🔴 negative y/y in two consecutive full months
    ⚫ negative 4 months in a row | ⚫⚫ 6 months in a row
    Status comes from full-month data and the 1–20-day reading; the 1–10-day reading goes
    into `note` only. The value includes memory prices: when it moves with DRAM prices (D2),
    say in `note` whether volume or price drove it. Store each full month in "HISTORIA DO
    PROGÓW".

## E. Macro [100]
E1. ISM Manufacturing PMI incl. prices index (1st business day of the month) [20]
    🟢 rising and > 50 | 🟡 falling but > 50 | 🔴 < 50
E2. 10Y–2Y curve (market close; confirm with FRED T10Y2Y) [20]. ALWAYS classify the move
    from the 2Y and 10Y changes over the last week and month:
    - steepening via falling 2Y (market expects cuts) = easing,
    - steepening via rising 10Y (term premium, inflation) = tightening financial
      conditions,
    - flattening or inversion via rising 2Y = tightening monetary policy,
    - flattening via falling 10Y = slowdown expectations.
    🟢 easing | 🟡 mixed | 🔴 tightening
    Don't treat every widening of the spread as positive.
E3. Fed policy: decisions, statements, market expectations for upcoming meetings (CME
    FedWatch, Kalshi), futures reaction after decisions [40]
    🟢 cuts or expected cuts | 🟡 rates on hold with no expected hikes | 🔴 a hike in the
    last 3 months, or the market pricing a hike at > 50%
E4. Bank of Japan and the yen carry trade: BoJ decisions and statements, market pricing of
    the next meeting (OIS), USD/JPY (BoJ or Fed H.10 reference rate; market close), 10Y
    JGB yield [20]
    🟢 BoJ on hold and USD/JPY within ±3% over the last month | 🟡 a BoJ hike in the last 3
    months, the market pricing a hike at the next meeting at > 50%, or the yen stronger by
    3–6% over the last month | 🔴 the yen stronger by > 6% over the last month, or by > 3%
    within 5 trading days alongside a BoJ hike or a hawkish surprise
    ⚫ the yen stronger by > 9% over the last month | ⚫⚫ by > 12%
    Why: positions funded in cheap yen are closed when the yen strengthens fast, forcing
    sales of high-risk assets worldwide; in July–August 2024 this pulled AI stocks down
    within days. "Stronger yen" = fewer yen per dollar. A rising 10Y JGB yield goes into
    `note` as confirmation; it does not change the status on its own.

## F. Power and infrastructure [50]
F1. Delayed/abandoned data-center projects, interconnection wait times for large loads
    (PJM, ERCOT), PJM auctions, cost and scale of behind-the-meter power, local opposition
    [50] – qualitative
    q150: moratoria in force in 2+ states covering ≥ 10% of planned capacity | q200: a
    federal moratorium in force. A moratorium in force is a lasting event.

## G. Token prices and open-weight models [100]
G1. Effective usage-weighted token price: Ramp AI Index, Silicon Data LLM Token
    Expenditure Index or similar (weekly/monthly) [25] – status per G INTERPRETATION:
    healthy adoption 🟢 | revenue pressure 🟡 | warning sign 🔴
G2. Frontier model price lists (OpenAI, Anthropic, Google, xAI): increases, cuts, end of
    promotional pricing, limit changes [25]
    🟢 stable or rising | 🟡 a cut at one major provider, or cuts only on cheaper models |
    🔴 cuts of ≥ 30% on frontier models at two or more major providers within a quarter
    (price war)
G3. Open-weight (incl. Chinese) model share of traffic: OpenRouter (weekly); share of
    businesses using open-source models in the Ramp AI Index (monthly) [20]
    Ramp: 🟢 < 10% | 🟡 10–20%, or > 20% but at most 3 pp above its average of the previous
    6 months | 🔴 > 20% and more than 3 pp above that average
    ⚫ > 30% | ⚫⚫ > 40% (each also more than 3 pp above that average)
    With fewer than 6 previous months in "HISTORIA DO PROGÓW", use > 20% = 🔴 and set
    `preliminary: true`.
G4. Quality gap between the best open-weight and best closed model: Artificial Analysis
    Intelligence Index (points and %), Epoch AI estimates (lag in months) (on new
    releases; at least weekly) [30]
    🟢 > 10% of index and > 9 months | 🟡 5–10% or 3–9 months | 🔴 < 5% or < 3 months
    ⚫ best open-weight ahead of the best closed model (gap < 0%) | ⚫⚫ ahead by > 5% of
    the index (index measure only)
    Use the latest Artificial Analysis index version and state its number. Never compare
    across versions; on a version change say so and compare within one version only.
    Use each model's score at its highest available setting (e.g. max reasoning effort)
    and state the setting. Also report the gap vs the best closed model not made by
    Anthropic.
G INTERPRETATION – always together with C1:
- "Total spend" means the Ramp median spend per employee (C1). Moves of the top 10% /
  top 1% go into `note` only and do not change the G1 status.
- falling prices + rising total spend = healthy adoption,
- falling prices + flat spend = revenue pressure on providers,
- falling prices + falling spend = warning sign.
A rising open-weight share in developer traffic is a moderate signal; the same trend in
enterprise data (Ramp, surveys) is a strong signal.

## AI Doomsday scale (0–1000)
Since 2026-10-16 the scale has 30 signals (D6 and E4 added, points within D and E
rebalanced) and since 2026-10-28 31 signals (B4 added, points within B rebalanced);
category budgets unchanged. Scores before those dates used 28 and 30 signals: compare
across them with caution and say so when the change matters. Since 2026-11-06 the scale
has 33 signals (B5 and C5 added, points within B and C rebalanced) and `outlook` readings
move it on dated decisions ahead ("Outlook").
Since 2026-11-06 signals, categories and the score may exceed their maximum ("Beyond
red") and lasting events keep their status until they end ("Lasting effects"). A score
above 1000 is labelled „Krach – poza skalą” (Crash – off the scale); the report and JSON
show it as e.g. 1080/1000 and categories as e.g. 187/150.
The score measures how much stress the signals show, not an event or its timing: a band
name describes the typical picture at that level of stress, not a forecast that it is
happening or when. Bubbles can stay under high stress for years. Band names in the Polish
report (the script also writes `band_en`):
    0–200  Zdrowy boom (Healthy boom): easy financing, rising capex, hardware shortage
  201–400  Przegrzanie (Overheating): rising debt and cost of money, cracks in weaker links
  401–600  Pęknięcia (Cracks): refinancing problems, downgrades, weakening bond demand,
           price pressure on labs
  601–800  Korekta (Correction): first capex cuts, falling GPU rates and DRAM prices,
           failed rounds/IPOs, price war
  801–1000 Krach (Crash): mass capex cuts, failures of leveraged players, hardware glut
A score within 15 points of a band boundary or of 1000 is "na granicy" (the script flags
it).

## Triggers
Each lifts its category to at least 70% of its budget and forces a full report. In
report.json add each as `{"name": "<Polish>", "name_en": "<English>", "category": "X"}`.
- capex guidance cut by a major hyperscaler – 🔴 in B1 (B),
- Big Four combined FCF negative – 🔴 in B3 (B),
- GPU spot and contract rates falling together, or contracts down 3 months in a row –
  🔴 in D1 (D),
- a hyperscaler shortening its server depreciation period (D),
- Fed hike while 10Y > 5.25% (E),
- price war on frontier models – 🔴 in G2 (G),
- an open-weight model matching or beating the best closed model in the Artificial
  Analysis Intelligence Index (G).
Heavy credit events: see A8.

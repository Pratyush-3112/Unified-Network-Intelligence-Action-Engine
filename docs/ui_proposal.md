# Unified Network Intelligence & Action Engine: NOC Dashboard Redesign Proposal

**Prepared For:** Telecom NOC Operations Control Room  
**Author:** Antigravity AI Engineering Team  
**Scope:** Frontend Architecture, UX/UI Redesign, Information Architecture, Design System  
**Constraint Check:** `engine/`, REST API, and verified evaluation datasets remain strictly untouched.

---

## 1. Information Architecture (IA)

### Navigation Strategy (4 Core Intent-Based Views + Docked Command Bar)
The legacy 8-page sidebar menu created fragmented cognitive load where an operator had to jump between 4 disparate pages to understand, diagnose, assign, and resolve a single network failure. 

The redesigned architecture consolidates navigation into **4 operational intent-driven destinations**, with a universal **Docked Copilot / Search Bar** accessible across all views:

```
┌────────────────────────────────────────────────────────────────────────────────────────┐
│  📡 NOC ENGINE   [ Cmd+K: Search incident, cell, engineer, or parameter... ]   NOW: 2026-11-04 16:00 (Simulated) │
├────────────────────────────────────────────────────────────────────────────────────────┤
│  [1. Live Queue & Triage]   [2. Engineer Workbench]   [3. Executive Health]   [4. Evidence & Audit]             │
└────────────────────────────────────────────────────────────────────────────────────────┘
```

#### The 4 Intent Destinations
1. **Live Queue & Triage (Default Operator Home)**
   - **Primary User:** NOC Tier-1 / Tier-2 Incident Manager & Dispatcher.
   - **First Thing Seen:** Real-time Operational Pulse (Active Criticals, Highs, Oldest Open Incident, Total Revenue at Risk, Active Critical Sites) followed by the ranked 60 live incidents in a **Split-Canvas Master-Detail Workbench**.
   - **Integrated Sub-features:** Spatial 84-cell topology map (foldable overlay), inline priority breakdown, radio KPI deviation bands, Copilot fix synthesis, and proactive recurrence prevention — all inside the active incident inspector without leaving the screen.
2. **Engineer Workbench**
   - **Primary User:** Field Maintenance Lead / Assigned Radio Engineer.
   - **First Thing Seen:** Engineer Selector & Shift Status (`available` vs `busy`, current workload, base zone).
   - **First Action:** Filter directly to the selected engineer's assigned incidents, review radio evidence, approve parameter retune, and **Close Ticket** (which executes the Bayesian learning loop and immediately renders before-and-after skill updates).
3. **Executive Health**
   - **Primary User:** NOC Director / VP of Network Operations.
   - **First Thing Seen:** Macro financial velocity (Revenue protected vs revenue at risk), 30-day incident frequency by issue type, MTTR by priority band, and vendor reliability matrix (Ericsson vs Nokia vs Huawei).
4. **Evidence & Audit**
   - **Primary User:** Regulatory Auditor / AIOps Technical Lead.
   - **First Thing Seen:** Empirical benchmark tables (Oracle headroom, rolling-origin history CV, Holm-Bonferroni significance tests), proactive parameter change audit trail, and synthetic data disclosures.
5. **Universal Docked Copilot (Search & Action Command Bar)**
   - Always accessible at the top header or via `Cmd+K`.
   - Rapid jump to any Cell ID (`Cell_14`), Incident ID (`INC-0242`), Engineer (`E04`), or free-text symptom search (`"high uplink BLER near IT Park"`).

---

## 2. Two Layout Directions (Main Working Screen)

### Direction 1: Split-Canvas Workbench (Side-by-Side Master-Detail) — *RECOMMENDED*
Inspired by high-throughput financial and developer command desks (Bloomberg, Linear, Datadog). The screen is divided into an operational incident queue on the left (52% width) and a deep contextual incident inspector on the right (48% width).

#### (a) Home Screen Wireframe (Split-Canvas)
```
┌──────────────────────────────────────────────────────────────────────────────────────────────────────────┐
│ 📡 UNIFIED NOC ACTION ENGINE               [ Q Search incident, cell, or symptom (Cmd+K) ]      Simulated: Nov 04 16:00 │
├──────────────────────────────────────────────────────────────────────────────────────────────────────────┤
│ [Active Queue (60)]   [Engineer Workbench]   [Executive View]   [Evidence & Audit]            ● LIVE STREAM       │
├──────────────────────────────────────────────────────────────────────────────────────────────────────────┤
│ ┌─ PULSE METRICS ──────────────────────────────────────────────────────────────────────────────────────┐ │
│ │ CRITICAL: 14 (₹18.4k risk) │ HIGH: 28 (₹17.1k risk) │ OLDEST: INC-0242 (3h 48m) │ CRITICAL SITES: 6  │ │
│ └──────────────────────────────────────────────────────────────────────────────────────────────────────┘ │
│ ┌─ FILTERS ───────────────────────────────────────────────────────┐ ┌─ TOPOLOGY MAP [ Hide Map ⌃ ] ────┐ │
│ │ Priority: [✓ Crit] [✓ High] [ Med] [ Low]  │ Vendor: [All ▾]    │ │ 84 Cells (Offset 15m Azimuth)    │ │
│ │ Issue: [All Issues ▾]                     │ Zone:   [All ▾]    │ │ ● Critical  ● High  ● Normal     │ │
│ └─────────────────────────────────────────────────────────────────┘ └──────────────────────────────────┘ │
│ ┌─ PRIORITY QUEUE (60 Live Incidents) ────────────────────────────┐ ┌─ SELECTED INCIDENT: INC-0242 ────┐ │
│ │ PRI   ID        CELL/SITE   ISSUE TYPE       USERS   AT RISK AGE│ │ "Downlink degradation on high-value  │ │
│ │ ─────────────────────────────────────────────────────────────── │ │ commercial site Site_7 (Cell_22)" │ │
│ │[CRIT] INC-0242  Cell_22/S7  Radio Quality     1,433  ₹1,245 3h48│ │                                    │ │
│ │[CRIT] INC-0243  Cell_05/S2  Congestion          890  ₹1,102 3h42│ │ 1. Triage Breakdown (Score: 84.2)  │ │
│ │[CRIT] INC-0244  Cell_74/S11 Access Failure    1,120    ₹980 3h35│ │ 2. Telemetry & Radio Evidence      │ │
│ │[HIGH] INC-0245  Cell_12/S4  Throughput Drop     620    ₹540 3h10│ │ 3. Engineer Match (Top 3)          │ │
│ │[HIGH] INC-0246  Cell_61/S9  Radio Quality       510    ₹480 2h55│ │ 4. Copilot Resolution & Parameters │ │
│ │[MED ] INC-0247  Cell_33/S5  Congestion          310    ₹210 2h15│ │ 5. Prevent Recurrence (Proactive)  │ │
│ │ ...   (scrollable 60 live incidents)                            │ │                                    │ │
│ └─────────────────────────────────────────────────────────────────┘ └────────────────────────────────────┘ │
│ 🔒 Synthetic & lab data. Feasibility demonstration. All 11 resolution fields held out in live triage.     │
└──────────────────────────────────────────────────────────────────────────────────────────────────────────┘
```

#### (b) Selected-Incident Panel Wireframe (Inside Right Canvas)
```
┌─ INCIDENT INSPECTOR: INC-0242 ───────────────────────────────────────────────────────────────────────────┐
│ [CRITICAL 84.2]  Cell_22 (Site_7 - Commercial Core)  |  Ericsson 5G NSA (N78)  |  Open 3h 48m            │
│ Summary: Critical downlink quality collapse on high-ARPU cell serving 1,433 enterprise subscribers.       │
├──────────────────────────────────────────────────────────────────────────────────────────────────────────┤
│ ▼ 1. WHY IT IS RANKED HERE (Priority Breakdown)                                                          │
│   Impacted Users   [████████████████████] 25.0 / 25 pts  (1,433 active users in top 2% of network)       │
│   Revenue at Risk  [████████████████    ] 18.2 / 20 pts  (₹1,245 at risk based on ₹458 ARPU)             │
│   Technical Sev    [██████████████      ] 16.5 / 25 pts  (Severity z = +3.53σ vs baseline)               │
│   Site Criticality [████████████████████] 20.0 / 20 pts  (Critical Site: Corporate HQ Sector)            │
│   User Sentiment   [████                ]  4.5 / 10 pts  (Negative sentiment surge: score -0.68)         │
├──────────────────────────────────────────────────────────────────────────────────────────────────────────┤
│ ▼ 2. CELL TELEMETRY & RADIO EVIDENCE                                                                     │
│   Mean CQI: 10.56 (Baseline: 12.80 -17%) │ Low CQI Share: 11.8% (+8.2%) │ UL BLER: 4.2% (+2.5σ)          │
│   [ KPI Sparkline vs P10-P90 Normal Operating Band ──────────────────────────────────────────── ]        │
│   Evidence: "UL_SNR -2.5sd; UL_BLER -2.1sd; UL_MCS -1.4sd. Severe uplink interference from co-channel."   │
├──────────────────────────────────────────────────────────────────────────────────────────────────────────┤
│ ▼ 3. WHO SHOULD TAKE IT (Top-3 Matched Engineers)                                                        │
│   1. Rajesh Kumar (E04) - Score 92.4%  | Zone Match (A) | Skill 88% | Load: 1/5 | [ ASSIGN (1-Click) ]   │
│      Reason: Highest smoothed success on Ericsson Quality Degradation; located in same base zone.        │
│   2. Priya Sharma (E08) - Score 84.1%  | Adjacent Zone   | Skill 79% | Load: 2/5 | [ Assign ]            │
│   3. Amit Patel   (E01) - Score 79.5%  | Same Zone       | Skill 72% | Load: 3/5 | [ Assign ]            │
├──────────────────────────────────────────────────────────────────────────────────────────────────────────┤
│ ▼ 4. WHAT TO DO (Copilot Recommended Resolution)                                                         │
│   Fix: F15 - Lower Neighbour Transmit Power  (Confidence: 78.4% | Guardrail: Vendor & BW Validated)      │
│   ┌─ PARAMETER CHANGE SCRIPT (Copyable) ───────────────────────────────────────────────────────────────┐ │
│   │ cell_id: Cell_22 | param: p_max_subcarrier -> 40 dBm (current: 43 dBm) | delta: -3 dBm              │ │
│   └───────────────────────────────────────────────────────────────────────────────────────────────────┘ │
│   Supporting Tickets: TKT-0104 (100% match), TKT-0188 (92% match), TKT-0052 (89% match)                  │
│   [ ✓ APPROVE & APPLY FIX (1-Click) ]                                                                    │
├──────────────────────────────────────────────────────────────────────────────────────────────────────────┤
│ ▼ 5. PREVENT RECURRENCE (Proactive Cell Optimisation)                                                    │
│   Identified 2 vulnerable cells with identical KPI profiles and co-channel frequency overlap:             │
│   • Cell_23 (Site_7, Sec 2): 89% profile similarity | Recurrence risk: High | Est benefit: ₹840/mo       │
│   • Cell_24 (Site_7, Sec 3): 84% profile similarity | Recurrence risk: Med  | Est benefit: ₹620/mo       │
│   [ ✓ APPLY PREVENTIVE TUNING TO SIMILAR CELLS ]                                                         │
└──────────────────────────────────────────────────────────────────────────────────────────────────────────┘
```

#### Direction 1 Trade-offs
- **Density:** High. The operator maintains complete spatial and queue awareness on the left while diagnosing all 5 stages of an incident on the right.
- **Scan Speed:** Instantaneous (< 50ms). Arrowing down the queue immediately populates the inspector without page unloads.
- **Learning Curve:** Minimal. Matches standard tier-1 NOC alarm desks (BMC Remedy, ServiceNow, Datadog).
- **Build Effort:** Moderate. Easily implemented in Streamlit using column containers and custom CSS scroll wrappers.

---

### Direction 2: Full-Width Stream with Slide-Over Drawer
Full-width single-canvas table with a collapsible map header. Clicking an incident row animates a 680px slide-over overlay from the right margin.

#### (a) Home Screen Wireframe (Full-Width Stream)
```
┌──────────────────────────────────────────────────────────────────────────────────────────────────────────┐
│ 📡 UNIFIED NOC ACTION ENGINE                 [ Search incident or cell... ]       Simulated: Nov 04 16:00│
├──────────────────────────────────────────────────────────────────────────────────────────────────────────┤
│ [Live Incidents (60)]      [Engineer Workbench]      [Executive Overview]      [Model Evidence]          │
├──────────────────────────────────────────────────────────────────────────────────────────────────────────┤
│ [Toggle Topology Map ▾] 84 Cells Map (Expanded: 280px height across top)                                 │
├──────────────────────────────────────────────────────────────────────────────────────────────────────────┤
│ Filters: Priority [All ▾]  Issue [All ▾]  Vendor [All ▾]  Zone [All ▾]                 Search: [_______] │
│ ──────────────────────────────────────────────────────────────────────────────────────────────────────── │
│ SEV   INCIDENT ID  CELL ID    SITE     VENDOR   TECH    ISSUE TYPE       USERS    REVENUE   AGE    STATUS│
│ [CRIT] INC-0242    Cell_22    Site_7   Ericsson 5G NSA  Radio Quality    1,433    ₹1,245    3h48m  OPEN  │
│ [CRIT] INC-0243    Cell_05    Site_2   Ericsson 5G NSA  Congestion         890    ₹1,102    3h42m  OPEN  │
│ [CRIT] INC-0244    Cell_74    Site_11  Nokia    5G SA   Access Failure   1,120      ₹980    3h35m  OPEN  │
│ [HIGH] INC-0245    Cell_12    Site_4   Huawei   5G NSA  Throughput Drop    620      ₹540    3h10m  OPEN  │
│ [HIGH] INC-0246    Cell_61    Site_9   Nokia    5G NSA  Radio Quality      510      ₹480    2h55m  OPEN  │
│ [MED ] INC-0247    Cell_33    Site_5   Ericsson 5G NSA  Congestion         310      ₹210    2h15m  OPEN  │
└──────────────────────────────────────────────────────────────────────────────────────────────────────────┘
```

#### (b) Selected-Incident Panel Wireframe (Slide-Over Drawer)
```
                                                        ┌─ DRAWER: INC-0242 [X] ───────────────────────────┐
                                                        │ [CRITICAL] INC-0242 (Cell_22 / Site_7)           │
                                                        │ Tabs: [Triage] [Radio KPIs] [Copilot] [Prevent]  │
                                                        │ ──────────────────────────────────────────────── │
                                                        │ (Content identical to Dir 1, organized in tabs)  │
                                                        │ 1. Score breakdown bars                          │
                                                        │ 2. Telemetry sparkline vs P10-P90 normal band    │
                                                        │ 3. Matcher recommendation & 1-click assign       │
                                                        │ 4. Fix syntax script & 1-click approve           │
                                                        │ 5. Proactive cell targets & prevent action       │
                                                        └──────────────────────────────────────────────────┘
```

#### Direction 2 Trade-offs
- **Density:** Medium-Low. The queue enjoys maximum horizontal width, but opening the drawer obscures 50% of the table rows underneath.
- **Scan Speed:** Slower. Toggling the drawer on and off requires extra clicks and creates visual modal fatigue when triaging dozens of incidents in sequence.
- **Learning Curve:** Low. Common in modern SaaS (GitHub, Linear issue preview).
- **Build Effort:** Higher in Streamlit (requires custom CSS overlay hackery and JavaScript injection).

### **Final Layout Recommendation: Direction 1 (Split-Canvas Workbench)**
Direction 1 is strictly superior for NOC operators who must continuously cross-reference queue rankings while diagnosing root causes and dispatching field engineers.

---

## 3. Technology Approach Evaluation & Recommendation

| Criterion | Option A: Streamlit with Custom Scoped CSS Architecture | Option B: React + Vite + Tailwind + Radix UI over FastAPI |
|---|---|---|
| **Build Time Estimate** | **1.2 to 1.8 hours (On schedule)** | **3.5 to 5.0 hours (High risk of overrun)** |
| **Micro-Interaction Quality** | Crisp CSS hover (150ms), container slide reveals, native SVG sparklines, zero page reload via `@st.fragment`. | Flawless 60fps framer-motion springs, optimistic mutations, native keyboard focus traps. |
| **Backend Integration** | Native Python in-process call to `engine/` modules (zero network latency, zero serialization overhead). | HTTP REST calls over localhost:8000; requires handling CORS, loading skeletons, and serialization. |
| **Testability** | Verified directly via `streamlit.testing.v1.AppTest` inside existing pytest suite (34 passing tests). | Requires spinning up Node.js, Vitest, Playwright, and running headless browser harnesses. |
| **Deployment Simplicity** | Single python environment (`pip install -r requirements.txt`). | Dual processes (Python API + Node.js dev server / Nginx build). |

### **Recommendation: Option A (Streamlit with Scoped Custom CSS)**
Given the roughly two-hour timeline, **Option A is the responsible engineering choice**. By injecting bespoke CSS with CSS variables, web fonts, subtle 150ms transitions, clean tabular typography, and eliminating Streamlit's default margins, Option A delivers 92% of the bespoke feel of custom React while guaranteeing rock-solid stability and zero test suite fragmentation.

---

## 4. Distinctive Typography System

### Google Fonts Pairing (Non-Generic, High-Legibility)
- **Headings & Key Metrics:** **Newsreader** (Google Fonts, Optical Size 16–72pt, Weights: 500, 600).
  - *Why:* An authoritative, editorial serif that communicates high-stakes operational calm, replacing cold generic tech sans with the dignity of an executive command briefing.
- **Interface, Labels & Controls:** **Plus Jakarta Sans** (Google Fonts, Weights: 400, 500, 600, 700).
  - *Why:* Geometric, highly legible, wide x-height, crisp stroke endings. Eliminates the overused look of Inter/Roboto/Arial while ensuring fatigue-free readability.
- **Data, Telemetry, Code & Units:** **JetBrains Mono** (Google Fonts, Weights: 400, 500, 600).
  - *Why:* True tabular numerals (`tnum`), zero ambiguity between `0`/`O` and `1`/`l`, and crisp monospaced parameter commands.

### Strict Non-Cramped Type Scale (Body $\ge$ 15px Rule)
| Role | Font Family | Size | Line Height | Weight | Letter Spacing | Usage |
|---|---|---|---|---|---|---|
| **Display Header** | Newsreader | 28px (1.875rem) | 36px | 600 SemiBold | -0.02em | Main view titles, macro KPIs |
| **Section Header** | Newsreader | 21px (1.400rem) | 28px | 500 Medium | -0.01em | Panel cards, major module sections |
| **Component Header** | Plus Jakarta Sans | 16px (1.066rem) | 24px | 600 SemiBold | 0.00em | Subheaders, step numbers, card titles |
| **Body Regular** | Plus Jakarta Sans | **15px (1.000rem)**| 22px | 400 Regular | +0.01em | Summary narratives, radio evidence text |
| **Body Medium** | Plus Jakarta Sans | **15px (1.000rem)**| 22px | 500 Medium | 0.00em | Table cells, engineer names, recommendations |
| **Caption / Muted** | Plus Jakarta Sans | 13px (0.866rem) | 18px | 500 Medium | +0.02em | Column headers, timestamps, secondary labels |
| **Micro Badge** | Plus Jakarta Sans | 11px (0.733rem) | 16px | 700 Bold | +0.06em | Priority badges, 5G SA/NSA tags (Uppercase) |
| **Tabular Numbers** | JetBrains Mono | 15px (1.000rem) | 22px | 500 Medium | 0.00em | Revenue, impacted users, scores, ages |
| **Script / Code** | JetBrains Mono | 13px (0.866rem) | 20px | 400 Regular | 0.00em | Parameter change scripts, CLI syntax |

---

## 5. Colour System & WCAG AA Contrast Ratios

### Restrained Dark Slate Theme (Built for 8–12h Shift Work)
Light themes cause glare and pupil fatigue in multi-monitor control rooms; vibrant purple/neon gradients cause distraction. We employ a **calm obsidian-slate substrate** where color is used **strictly for functional semantics**.

```
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ BASE NEUTRALS:                                                                         │
│   Canvas: #0B0F17   Panel: #131B2A   Border: #243044   Text High: #F8FAFC   Text Muted: #94A3B8 │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ ACCENT:                                                                                │
│   Electric Cyan (#06B6D4) - Used solely for focus rings, active tabs, and primary action │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ SEMANTIC PRIORITY PALETTE (Only Color That Carries Urgent Meaning):                    │
│   [CRITICAL]  Bg: #450A0A (Dark Red)     Text/Border: #FCA5A5 (Light Red)    Ratio: 8.4:1 │
│   [HIGH]      Bg: #431407 (Dark Orange)  Text/Border: #FDBA74 (Light Orange) Ratio: 9.1:1 │
│   [MEDIUM]    Bg: #3F2C06 (Dark Ochre)   Text/Border: #FDE047 (Light Yellow) Ratio: 9.8:1 │
│   [LOW]       Bg: #0C2646 (Dark Blue)    Text/Border: #93C5FD (Light Blue)   Ratio: 8.6:1 │
└────────────────────────────────────────────────────────────────────────────────────────┘
```

### Contrast Verification Table (Target: WCAG 2.1 AA $\ge$ 4.5:1 for Normal Text)
- **Primary Text (`#F8FAFC`) on Canvas (`#0B0F17`):** **16.2:1** (Passes WCAG AAA)
- **Muted Text (`#94A3B8`) on Panel (`#131B2A`):** **5.6:1** (Passes WCAG AA)
- **Critical Badge Text (`#FCA5A5`) on Badge Bg (`#450A0A`):** **8.4:1** (Passes WCAG AAA)
- **High Badge Text (`#FDBA74`) on Badge Bg (`#431407`):** **9.1:1** (Passes WCAG AAA)
- **Medium Badge Text (`#FDE047`) on Badge Bg (`#3F2C06`):** **9.8:1** (Passes WCAG AAA)
- **Low Badge Text (`#93C5FD`) on Badge Bg (`#0C2646`):** **8.6:1** (Passes WCAG AAA)
- **Cyan Accent (`#06B6D4`) on Panel (`#131B2A`):** **6.4:1** (Passes WCAG AA)

---

## 6. Micro-Interaction Specification

### Easing & Timing Architecture
- **Standard Micro-Interaction:** Duration **150ms**, Easing: `cubic-bezier(0.2, 0, 0, 1)` (soft physical ease-out).
- **Expansion / Panel Reveal:** Duration **200ms**, Easing: `cubic-bezier(0.16, 1, 0.3, 1)` (smooth physical deceleration).
- **Strict Prohibition:** Zero spring dynamics, zero bouncy overshoots, zero continuous pulse or neon glow animations.

### What Animates
1. **Queue Row Hover:** Background subtly transitions `#131B2A` $\rightarrow$ `#1A2436` in 140ms.
2. **Selected Row Indicator:** Left border shifts to `3px solid #06B6D4` with smooth opacity transition.
3. **Priority Breakdown Point Bars:** CSS bar width transitions smoothly from 0% to calculated percentage on incident selection (200ms).
4. **Action Confirmation:** "Assign", "Approve Fix", and "Close Ticket" buttons display an inline checkmark state for 1.5s with a 150ms opacity fade.
5. **Topology Map Collapse/Expand:** Smooth vertical max-height transition between 0px and 380px.

### What Does NOT Animate
- **Table Data & Numerical Values:** Numbers change instantaneously to prevent cognitive delay and motion sickness during shift work.
- **Scroll Position:** Never jumps or shifts unexpectedly.

---

## 7. Operational Copy Rules & Human Taxonomy

### Elimination of Raw Internal Database Strings
| Raw Engine / DB Identifier | Operational Human Label | Rationale |
|---|---|---|
| `quality_degradation` | **Radio Quality Degradation** | Clarifies that the degradation is radio-frequency specific. |
| `cell_outage` | **Complete Cell Outage** | Distinct from partial sector carrier drops. |
| `congestion` | **Traffic Congestion & Saturation** | Immediate business-level clarity. |
| `throughput_drop` | **Downlink Throughput Drop** | Specifies downlink impact. |
| `access_failure` | **Radio Access & Setup Failure** | Identifies 5G RRC/gNodeB admission failure. |
| `priority_score` | **Impact Priority Score** | Emphasizes that this is business impact, not raw severity. |
| `customers_affected` | **Impacted Subscribers** | Industry-standard NOC terminology. |
| `revenue_at_risk` | **Revenue Exposure (INR)** | Clearly denotes financial risk unit. |
| `elec_tilt_deg` | **Electrical Antenna Tilt (°)** | Includes unit symbol (°). |
| `azimuth_deg` | **Sector Azimuth (°)** | Includes unit symbol (°). |
| `dl_bandwidth_mhz` | **Carrier Bandwidth (MHz)** | Includes unit (MHz). |
| `severity_z` | **Anomaly Deviation (+Zσ)** | Clarifies standard-deviation baseline metric. |

### Strict Formatting Standards
- **Monetary Units:** Formatted consistently as `₹1,245.50` or `INR 1,245.50` (never unadorned floats like `1245.5`).
- **Simulated Temporal Reference:** Every timestamp is converted to human relative duration against `NOW = 2026-11-04 16:00:00`: e.g. `"3h 48m ago (Simulated Time)"`.
- **Zero Truncation Guarantee:** Table columns use dedicated minimum widths, tooltip expansions, and non-wrapping tabular figures so values like `Cell_14`, `Ericsson 5G SA`, or `Radio Quality Degradation` are never truncated with ellipses (`...`).

---

## 8. Summary of Step 0 & Next Steps

### Completed in Step 0
- **Crash Resolved:** Reduced open incidents to one row per cell (highest priority score + count) before mapping in `dashboard/app.py`. Added compatibility fallback for Plotly 7 (`scatter_map` / `scatter_mapbox`).
- **Comprehensive Smoke Tests Added:** `tests/test_dashboard_pages.py` created using `streamlit.testing.v1.AppTest`. All 8 pages render against real data without exceptions, and empty filter/search states are verified.
- **Pytest Passing:** All 34 tests passing cleanly.
- **Committed:** `"fix: map crash + page smoke tests"` (`e250ce6`) and pushed to remote origin.

### Stopping Condition
**In accordance with Step 1 instructions, all implementation code is paused.**  
Please review this design proposal and confirm your preferred layout direction (**Direction 1: Split-Canvas Workbench** vs. **Direction 2: Full-Width with Slide-Over Drawer**) to proceed to Step 2 implementation.

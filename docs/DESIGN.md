# iPhone Inspector — Design System Specification (`v1.4`)

> **Design Philosophy:** Calm, high-contrast **Operate Mode** engineering interface built for rapid pre-purchase triage on a 14-inch Windows laptop under bright retail lighting. Every visual token serves instant scanability, honest missing-data representation, and zero decision ambiguity across 5+ candidate phones.

---

## 1. Visual Principles

1. **Triage Hierarchy First:** Hard stops (`HARD_STOP`) and red flags (`AVOID`, `CAUTION`) surface automatically above neutral specs. When warnings exist, `Overview` defaults to `Warnings Only`; when missing telemetry occurs, fields read **Unknown** rather than silent `0`.
2. **Evidence Pairing Over Raw Dumps:** Battery claims (`iOS Settings` / `Analytics`) sit beside raw `BMS health estimate` and signed percentage-point delta (`+21.1 pp`), with raw `AppleSmartBattery` register rows tucked inside collapsed disclosure panels.
3. **Zero Marketing Ornament:** No dark-mode neon glow, no gradient hero text, no nested card boxes inside cards, no left-edge accent bars on rounded containers, and crisp tabular numbers (`Cascadia Code` / `tabular-nums`) for all mAh, mV, mA, Wh, cycles, and scores.
4. **Carryover & Source Separation:** Fresh USB scans never inherit manual battery entries from prior phones, and `USB shortlist` ranks strictly apart from `Demo shortlist`.

---

## 2. Color & Semantic Severity Tokens

All primary text-on-surface pairs meet or exceed **WCAG AA / AAA (>= 6.32:1)** verified contrast (`frontend/src/styles.css`):

| Role | Token | Hex Value | Usage |
| :--- | :--- | :--- | :--- |
| **App Shell** | `--shell-bg` | `#F3F5F8` | Main workspace backdrop |
| **Sidebar Surface** | `--sidebar-bg` | `#E9EDF3` | Persistent `216px` module rail |
| **Panel Surface** | `--surface` | `#FFFFFF` | Primary cards, tables, topbar |
| **Subtle Surface** | `--surface-alt` | `#F8FAFC` | Alternating table rows & collapsed details |
| **Hairline / Control** | `--border` / `--control-border` | `#D0D7E2` / `#7B879A` | Crisp 1px structure & input contrast |
| **Primary Ink** | `--ink` / `--ink-secondary` | `#0F172A` / `#334155` | Headings, readouts, body text |
| **Muted Label** | `--ink-muted` | `#475569` | Secondary labels & technical codes |
| **Brand Accent** | `--accent` / `--accent-soft` | `#0F4C81` / `#E0ECF8` | Active nav, primary buttons, `#1` leader highlight |

### Semantic Diagnostic Badges

| Severity / Verdict | Text (`*-ink`) | Fill (`*-bg`) | Border (`*-border`) | Meaning |
| :--- | :--- | :--- | :--- | :--- |
| **`PASS` / `BUY`** | `#14532D` | `#DCFCE7` | `#86EFAC` | Clean global hardware, Tier 1 region, verified health |
| **`INFO`** | `#1E40AF` | `#DBEAFE` | `#93C5FD` | Tier 2 acceptable note (e.g., `KH/A`/`J/A` shutter check) |
| **`CAUTION` / `NEGOTIATE`** | `#78350F` | `#FEF3C7` | `#FCD34D` | Verify physically before buying (`A_NUMBER_MISSING`, gap `5–9 pp`) |
| **`AVOID`** | `#7C2D12` | `#FFEDD5` | `#FDBA74` | Disqualifying regional/hardware risk (`LL/A` 14+, `AE/A`, `A3294`, boost) |
| **`HARD_STOP` / `WALK_AWAY`** | `#7F1D1D` | `#FEE2E2` | `#FCA5A5` | Do not buy (`IsSupervised=True`, MDM, thermal/PMU/NAND panic) |

---

## 3. Typography & Telemetry Readouts

- **UI Sans (`--font-sans`):** `"Segoe UI", -apple-system, BlinkMacSystemFont, Roboto, sans-serif` — base `14px`, line-height `1.45`.
- **Technical Mono (`--font-mono`):** `"Cascadia Code", Consolas, "SFMono-Regular", Menlo, monospace` — `13px`, `font-variant-numeric: tabular-nums`, `font-variant-ligatures: none`.
- **Module Readout Scale:** `.readout` (`24px`, weight `700`) for primary buyer score & battery health estimates; `.supporting` (`13px`, `--ink-muted`) for provenance (`Lockdown` / `Inferred` / `Analytics`), cycle counts, and deltas (`vs #1`).

---

## 4. Layout Grid, Spacing & Responsive Snap Rules

- **4px Base Scale:** `--space-1` (`4px`) through `--space-5` (`20px`); unified panel radius `--panel-radius: 8px`.
- **Desktop (`>= 1181px`):** Sticky `216px` left sidebar + sticky `topbar` (`Target: 16 Pro 256GB`, `Demo`/`USB` switch, Scenario selector, `Scan` CTA) + `max-width: 1240px` fluid content area.
- **Compact Laptop (`<= 1180px` / `<= 920px`):** Sidebar compacts to `192px` -> `170px`; 4-column summary grids gracefully reflow into 2×2 grids.
- **Windows Half-Screen Snap (`<= 740px`, minimum `600×560`):** Sidebar switches to a compact top navigation grid (`grid-template-columns: repeat(auto-fit, minmax(138px, 1fr))`), `.topbar` unpins (`position: static`) so scrolled Compare tables remain unobstructed, and `.compare-table-wrap` enables keyboard-focusable (`tabIndex={0}`) horizontal scrolling with **`Rank & phone` pinned (`position: sticky; left: 0`)**.

---

## 5. Brand Identity & App Icon

- **Icon Assets:** [`assets/icon.png`](../assets/icon.png) (`512×512`), [`packaging/icon.ico`](../packaging/icon.ico) (multi-resolution Windows EXE icon `16–256px`), and UI favicon/brand mark ([`frontend/src/assets/app-icon.png`](../frontend/src/assets/app-icon.png)).
- **Visual Motif:** Deep slate-navy (`#0F4C81`) rounded badge framing a geometric titanium smartphone outline paired with a verification shield and emerald (`#10B981`) telemetry pulse trace.

---

## 6. Accessibility & Reduced Motion

- Visible `2px solid #0F4C81` focus rings on buttons, inputs, `<summary>`, and scrollable `[tabindex]` table wrappers.
- Semantic `aria-current="page"`, `aria-pressed` states on segmented toggles & finding filter pills, `<dl>` definition lists for metric groups, and `scope="col"` / `scope="row"` Compare headers.
- `@media (prefers-reduced-motion: reduce)` collapses transitions to `0.01ms`.

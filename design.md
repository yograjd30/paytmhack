# Design: Flex Line

Visual and interaction rules for every screen. The frontend must use the tokens below and nothing else (no ad-hoc hex values, no ad-hoc font sizes).

**Brand note:** the palette is *inspired by* the blue fintech look common in Indian payments. It is our own set of tokens. Do not use Paytm logos or official brand assets.

**Design intent:** calm, trustworthy, plain-spoken. A shopkeeper on a basic Android phone should understand what an offer costs in rupees per day within five seconds. The ops console can be denser but follows the same tokens.

---

## 1. Principles

1. **Plain over clever.** Short sentences, no jargon, rupees before percentages.
2. **Money is always clear.** Always show amount, cost per day, and total cost together.
3. **Trust is visible.** Consent, privacy and "why this offer" are one tap away on every credit screen.
4. **Voice-first, text-always.** Every key message has a spoken version and a text version.
5. **Mobile first.** Design at 360 px wide, then scale up.
6. **Calm under stress.** A slow week should never look like an alarm. Use steady colours and helpful wording.

## 2. Color

All contrast ratios below were computed against WCAG 2.x. Body text needs at least 4.5:1, large text and UI components at least 3:1.

### 2.1 Light theme (default)

| Token | Hex | Use | Contrast note |
|---|---|---|---|
| `--bg` | `#F6F8FC` | App background | |
| `--surface` | `#FFFFFF` | Cards, sheets | |
| `--surface-2` | `#EEF2F8` | Subtle panels, table stripes | |
| `--border` | `#D9E1EC` | Dividers, outlines | |
| `--text` | `#0B1B33` | Body text | 16.2:1 on bg |
| `--text-muted` | `#52627A` | Secondary text | 5.8:1 on bg, 6.2:1 on surface |
| `--primary` | `#012B72` | Primary buttons, headers | White on it 13.2:1 |
| `--primary-hover` | `#02388F` | Hover/pressed | |
| `--on-primary` | `#FFFFFF` | Text on primary | |
| `--accent` | `#00BAF2` | Highlights, chart lines, focus ring, icons on dark | **Not for text on white** (2.3:1) |
| `--accent-text` | `#00789F` | Accent-colored text/links on light | 5.0:1 on white |
| `--success` | `#0A7A42` | Positive states, "paid", Flex Line series | 5.4:1 on white |
| `--success-bg` | `#E3F5EA` | Success badges | |
| `--warning-text` | `#8A4B08` | Warning text | 6.1:1 on warning-bg |
| `--warning-bg` | `#FEF3C7` | Warning badges, "slow day" chips | |
| `--danger` | `#C62828` | Errors, destructive actions, Legacy series | 5.6:1 on white |
| `--danger-bg` | `#FDE8E8` | Error banners | |
| `--info` | `#0B63B5` | Informational text/links | 6.1:1 on white |
| `--focus-ring` | `#00BAF2` | 3 px outline, 2 px offset | Visible on all surfaces |

### 2.2 Dark theme

| Token | Hex | Use | Contrast note |
|---|---|---|---|
| `--bg` | `#0A1224` | Background | |
| `--surface` | `#111B33` | Cards | |
| `--surface-2` | `#17243F` | Panels | |
| `--border` | `#263556` | Dividers | |
| `--text` | `#E8EEF9` | Body text | 16.0:1 on bg |
| `--text-muted` | `#9FB0CC` | Secondary text | 7.8:1 on surface |
| `--primary` | `#00BAF2` | Primary buttons | |
| `--on-primary` | `#031634` | Text on primary | 8.0:1 |
| `--accent` | `#00BAF2` | Highlights, links | 7.6:1 on surface |
| `--success` | `#4ADE80` | Positive, Flex Line series | 9.8:1 on surface |
| `--danger` | `#FF8A80` | Errors, Legacy series | 7.5:1 on surface |
| `--warning-text` | `#FBBF24` | Warnings | Verify with a contrast checker |

Theme switching: follow `prefers-color-scheme`, with a manual toggle stored in a cookie or in-memory state (no `localStorage` for anything sensitive; theme preference is fine in a cookie).

### 2.3 Semantic usage

- **Flex Line = `--success` / `--accent`. Legacy installments = `--danger`.** Use the same mapping in every chart and badge. Never rely on color alone: add labels, icons or patterns.
- **Slow day** chip uses `--warning-bg` with `--warning-text`, never red.
- **Consent granted / revoked** use success / neutral grey, not green / red (revoking is a valid user choice, not an error).
- **Kill switch active** uses a persistent `--danger-bg` banner on the ops console with plain text.

### 2.4 Chart palette (colour-blind safe, with line styles)

| Series | Color | Style |
|---|---|---|
| Actual settlement | `--text` | Solid |
| Forecast median | `--accent` | Solid |
| Forecast band (p10 to p90) | `--accent` at 15% opacity | Filled area |
| Flex Line cash | `--success` | Solid with circle markers |
| Legacy installment cash | `--danger` | Dashed with square markers |
| Draw / repayment events | `--primary` | Vertical ticks with labels |

## 3. Typography

### 3.1 Font families

| Role | Font | Fallback |
|---|---|---|
| Latin (UI and numbers) | **Inter** (variable) | `system-ui, -apple-system, "Segoe UI", Roboto, sans-serif` |
| Hindi (Devanagari) | **Noto Sans Devanagari** | `"Mangal", sans-serif` |
| Kannada | **Noto Sans Kannada** | `"Tunga", sans-serif` |
| Code / IDs (ops console only) | **JetBrains Mono** | `ui-monospace, monospace` |

Load from Google Fonts with `font-display: swap`; subset to the scripts we need. Set the font stack per language with `:lang(hi)` and `:lang(kn)` rules so Indic text never falls back to a random system font.

```css
:root { --font-sans: "Inter", system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; --font-mono: "JetBrains Mono", ui-monospace, monospace; }
:lang(hi) { font-family: "Noto Sans Devanagari", "Inter", sans-serif; }
:lang(kn) { font-family: "Noto Sans Kannada", "Inter", sans-serif; }
```

### 3.2 Scale (rem, base 16 px)

| Token | Size / line height | Weight | Use |
|---|---|---|---|
| `display` | 2.25rem / 1.15 | 700 | Big money number on offer screen |
| `h1` | 1.75rem / 1.2 | 700 | Page title |
| `h2` | 1.375rem / 1.3 | 600 | Section title |
| `h3` | 1.125rem / 1.4 | 600 | Card title |
| `body` | 1rem / 1.5 | 400 | Default text |
| `body-strong` | 1rem / 1.5 | 600 | Emphasis |
| `small` | 0.875rem / 1.45 | 400 | Helper text, table cells |
| `caption` | 0.75rem / 1.4 | 500 | Labels, badges (never below 12 px) |

Rules:
- Indic scripts need more room: use **line-height 1.65 for body text** in `hi` and `kn`, and do not use letter-spacing.
- Use **tabular figures** for all money and tables: `font-variant-numeric: tabular-nums;`.
- Money format: `₹` prefix, Indian grouping (`₹1,00,000`), via `Intl.NumberFormat("en-IN")`. Show whole rupees in the UI; amounts are stored in paise.
- Cost per day is a first-class number: show it at `h2` size next to the amount, for example "₹42 per day".
- Max line length 65 to 75 characters on wide screens.
- Never use all caps for long text. Never use italics for Indic scripts.

## 4. Layout and spacing

- **Base unit 4 px.** Spacing tokens: 4, 8, 12, 16, 24, 32, 48.
- **Breakpoints:** 360 (design base), 640, 1024, 1280. Merchant app is a single column up to 640; ops console uses a sidebar from 1024.
- **Touch targets:** minimum 48 x 48 px; 8 px minimum gap.
- **Radius:** 8 px (inputs, chips), 12 px (cards), 16 px (sheets), 999 px (pills).
- **Elevation:** use borders first; shadows only for overlays (`0 8px 24px rgba(1,43,114,0.12)` light, none in dark with a lighter border instead).
- **Performance budget:** first load under 200 KB gzipped JS for the merchant app on a mid-range Android over 4G; lazy-load the ops console and charts.

## 5. Components

| Component | Rules |
|---|---|
| Button | Primary (filled), secondary (outlined), tertiary (text), destructive. One primary per screen. Loading state disables and shows a spinner with an accessible label. |
| Offer card | Big amount (`display`), cost per day (`h2`), total cost and APR (`small`), tenor bounds, "Why this offer" link, "Listen" button, Accept and Decline. Accept stays disabled until the key fact statement is opened. |
| Key fact statement | Table with plain labels: amount, total you repay, cost per day, APR, fees, schedule rule, cooling-off end, how to complain. |
| Consent sheet | One purpose per toggle, plain explanation, what is read, how long, how to withdraw. Default off. No dark patterns: Accept and Decline have equal weight. |
| Privacy dashboard | List of purposes with last used time, revoke, export, delete. |
| Forecast chart | Uses chart palette; shaded band; marked gap window; accessible data table alternative. |
| Slow Week comparison | Two panels side by side (stacked on mobile): Legacy vs Flex Line. Same x-axis, same y-scale. Highlight closing cash and restocking threshold. |
| Soundbox simulator | Speaker icon, waveform, transcript caption always visible, language switcher. |
| Badges | Loan states: Offered, Cooling-off, Repaying, Paused (slow day), Closed. Icon plus text. |
| Banners | Info, success, warning, error. Icon plus text, dismissible only for non-critical. |
| Tables (ops) | Sticky header, sortable, tabular figures, reason codes as chips. |
| Kill switch | Two-step flow with approver identity shown; clear current state banner. |
| Empty / loading / error states | Skeleton loaders, friendly empty text, error text from the API envelope message and a request ID for support. |

Icons: Lucide, 24 px, 1.75 stroke, always paired with text for primary actions.

## 6. Motion

- Durations: 150 ms (micro), 250 ms (panels). Easing `cubic-bezier(0.2, 0, 0, 1)`.
- Animate only to explain: a new offer sliding in, a ledger entry appearing, the Slow Week lines drawing.
- Respect `prefers-reduced-motion`: disable the slide and draw animations, keep instant state changes.

## 7. Content and voice

- Write at roughly a Class 6 reading level. Short sentences. Active voice.
- Lead with what the merchant gets and pays: "Get ₹15,000 on Thursday. About ₹42 per day. You pay back from your sales."
- Avoid: "disbursal", "tenor", "APR" alone, "EDI". Use: "money in your account", "days to repay", "yearly cost (APR)", "daily payment".
- Slow days: "Sales were low today, so we paused your payment. Your due date moves by one day."
- AI disclosure: "This explanation was written by AI. A person can review it. Talk to our team."
- Every translation is reviewed by a fluent speaker before the demo.

## 8. Accessibility

- WCAG 2.1 AA minimum.
- Full keyboard use; visible focus ring (`--focus-ring`, 3 px).
- Labels on every control; `aria-live` for offer changes and errors.
- Charts have a text summary and a data table alternative.
- Language attribute set on `<html>` and on mixed-language spans.
- Support text zoom to 200% without horizontal scroll.
- Do not convey meaning by color alone.

## 9. Design tokens (copy into `src/styles/tokens.css`)

```css
:root {
  --bg:#F6F8FC; --surface:#FFFFFF; --surface-2:#EEF2F8; --border:#D9E1EC;
  --text:#0B1B33; --text-muted:#52627A;
  --primary:#012B72; --primary-hover:#02388F; --on-primary:#FFFFFF;
  --accent:#00BAF2; --accent-text:#00789F;
  --success:#0A7A42; --success-bg:#E3F5EA;
  --warning-text:#8A4B08; --warning-bg:#FEF3C7;
  --danger:#C62828; --danger-bg:#FDE8E8;
  --info:#0B63B5; --focus-ring:#00BAF2;
  --radius-sm:8px; --radius-md:12px; --radius-lg:16px;
  --space-1:4px; --space-2:8px; --space-3:12px; --space-4:16px; --space-5:24px; --space-6:32px; --space-7:48px;
}
@media (prefers-color-scheme: dark) {
  :root {
    --bg:#0A1224; --surface:#111B33; --surface-2:#17243F; --border:#263556;
    --text:#E8EEF9; --text-muted:#9FB0CC;
    --primary:#00BAF2; --primary-hover:#33C8F5; --on-primary:#031634;
    --accent:#00BAF2; --accent-text:#00BAF2;
    --success:#4ADE80; --success-bg:#0F2E22;
    --warning-text:#FBBF24; --warning-bg:#2E2410;
    --danger:#FF8A80; --danger-bg:#3A1616;
    --info:#7CC4FF; --focus-ring:#00BAF2;
  }
}
```

Tailwind: map these variables in `tailwind.config.ts` (for example `colors: { bg: "var(--bg)", surface: "var(--surface)", primary: "var(--primary)" }`) so components use `bg-surface text-text` and never raw hex.

## 10. Screens checklist (from `prd.md`)

Merchant: Home (forecast and gap alert), Offer, Consent, Draw detail and repayments, Holiday offer, Privacy dashboard, Language and voice settings.
Soundbox simulator. Slow Week comparison.
Ops: Portfolio and kill metric, Decision drill-down, Kill switch, Model inventory.
Lender: read-only portfolio.

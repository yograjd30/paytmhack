# Flex Line — 5-Minute Live Demo Script

**Disclaimer:** All merchant profiles, settlement series, lender bookings, and UPI disbursals in this demo are **100% synthetic**.

## 1. Persona & Gap Alert (0:00 – 1:00)
- Open the Merchant view (**Ramesh Synthetic Kirana**).
- Point out the **14-day sales forecast** (`p10–p90` band) and the **Gap Alert** 3 days before Thursday's distributor payment.
- Switch language to **Kannada (`ಕನ್ನಡ`)** or **Hindi (`हिन्दी`)** and open **Soundbox** to play the voice offer (`₹15,000`, `₹42 per day`).

## 2. Offer, Key Fact Statement & Cooling-Off (1:00 – 2:00)
- Return to **Home & Offer**. Notice **Accept Offer** is disabled until the merchant opens **Read Key Fact Statement (KFS)**.
- Open KFS: highlight total repayable, `₹42 per day`, fixed `24%` APR, `10%` of daily sales capped at `₹600/day`, auto-pause below `₹1,200/day`, and `24h` penalty-free cooling-off.
- Accept the offer and show the new draw in `COOLING_OFF` (with **Cancel Draw (Free)** visible).

## 3. Slow Week Split-Screen (2:00 – 3:00)
- Open the **Slow Week** tab.
- Show the exact same 7-day slow week side by side:
  - **Standard Daily Installment (red dashed):** sweeps `₹600/day` even on `₹750–₹900` slow days, pushing closing cash negative.
  - **Flex Line (green solid):** auto-pauses (`₹0` due) on all 3 slow days, keeping extra cash for restocking.

## 4. Early-Warning Holiday (3:00 – 3:30)
- Back on **Home & Offer**, click **Take 3-Day Holiday** on the amber early-warning banner to pause the active loan before delinquency.

## 5. Ops Console, Four-Eyes Kill Switch & Pilot Simulator (3:30 – 4:30)
- Switch role to **Ops / Risk Console**.
- Inspect portfolio metrics, the **Pilot Kill Metric**, and click a decision row to show **reason codes**, **model version**, and **inputs hash**.
- Trigger **Request AI Kill Switch** -> **Second Approver: Confirm Kill Switch** (four-eyes approval) to show the persistent red banner and fallback mode ("Remove the AI" test).
- Run **Pilot RCT Simulator** comparing Control vs Flex Line.

## 6. Privacy & Consent Dashboard (4:30 – 5:00)
- Switch back to **Merchant**, open **Privacy**.
- Revoke `settlement_forecast` consent (blocks future data reads immediately), export JSON data, or trigger DPDP erasure.

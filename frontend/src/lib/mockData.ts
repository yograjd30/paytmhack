import type {
  ConsentItem,
  DecisionDetail,
  ExplainerResponse,
  ForecastDayPoint,
  LanguageCode,
  LoanItem,
  OfferItem,
  PilotSimResult,
  PortfolioMetrics,
  SlowWeekComparison,
} from "./types";

export const SYNTHETIC_FORECAST: ForecastDayPoint[] = [
  { forecast_date: "2026-07-01", p10_paise: 320000, p50_paise: 410000, p90_paise: 510000 },
  { forecast_date: "2026-07-02", p10_paise: 300000, p50_paise: 390000, p90_paise: 480000 },
  { forecast_date: "2026-07-03", p10_paise: 260000, p50_paise: 350000, p90_paise: 450000 },
  { forecast_date: "2026-07-04", p10_paise: 290000, p50_paise: 380000, p90_paise: 470000 },
  { forecast_date: "2026-07-05", p10_paise: 340000, p50_paise: 430000, p90_paise: 540000 },
  { forecast_date: "2026-07-06", p10_paise: 420000, p50_paise: 520000, p90_paise: 640000 },
  { forecast_date: "2026-07-07", p10_paise: 400000, p50_paise: 495000, p90_paise: 610000 },
  { forecast_date: "2026-07-08", p10_paise: 310000, p50_paise: 405000, p90_paise: 510000 },
  { forecast_date: "2026-07-09", p10_paise: 295000, p50_paise: 395000, p90_paise: 500000 },
  { forecast_date: "2026-07-10", p10_paise: 305000, p50_paise: 405000, p90_paise: 515000 },
  { forecast_date: "2026-07-11", p10_paise: 335000, p50_paise: 435000, p90_paise: 550000 },
  { forecast_date: "2026-07-12", p10_paise: 365000, p50_paise: 465000, p90_paise: 585000 },
  { forecast_date: "2026-07-13", p10_paise: 410000, p50_paise: 515000, p90_paise: 645000 },
  { forecast_date: "2026-07-14", p10_paise: 390000, p50_paise: 490000, p90_paise: 620000 },
];

export const SYNTHETIC_OFFER: OfferItem = {
  id: "offer-syn-ramesh-01",
  merchant_id: "syn-m-00001",
  decision_id: "dec-syn-ramesh-01",
  principal_paise: 1500000, // ₹15,000
  apr_bps: 2400,
  total_cost_paise: 29589,
  cost_per_day_paise: 4200, // ₹42/day
  base_tenor_days: 30,
  max_tenor_days: 45,
  repay_pct_bps: 1000,
  daily_cap_paise: 60000, // ₹600
  pause_threshold_paise: 120000, // ₹1,200
  status: "OFFERED",
  expires_at: "2026-07-05T18:00:00Z",
  kfs_json: {
    principal_paise: 1500000,
    total_repayable_paise: 1529589,
    total_interest_paise: 29589,
    cost_per_day_paise: 4200,
    apr_bps: 2400,
    processing_fee_paise: 0,
    base_tenor_days: 30,
    max_tenor_days: 45,
    repay_pct_bps: 1000,
    daily_cap_paise: 60000,
    pause_threshold_paise: 120000,
    cooling_off_hours: 24,
    grievance_contact: "grievance-synthetic@flexline.example.com",
    schedule_rule_summary:
      "10% of daily sales, capped at ₹600/day; pauses automatically if daily sales < ₹1,200.",
  },
};

export const SYNTHETIC_LOANS: LoanItem[] = [
  {
    id: "loan-syn-ramesh-01",
    lender_loan_ref: "MOCK-LN-9842A1B3",
    principal_paise: 1500000,
    outstanding_principal_paise: 1180000,
    accrued_interest_paise: 9800,
    apr_bps: 2400,
    state: "REPAYING",
    repay_pct_bps: 1000,
    daily_cap_paise: 60000,
    pause_threshold_paise: 120000,
    base_tenor_days: 30,
    max_tenor_days: 45,
    extension_days_used: 2,
    callback_required: false,
    cooling_off_ends_at: "2026-07-02T18:00:00Z",
  },
];

export const SYNTHETIC_CONSENTS: ConsentItem[] = [
  {
    id: "con-syn-01",
    merchant_id: "syn-m-00001",
    purpose: "settlement_forecast",
    scope: "daily_settlements",
    granted_at: "2026-06-01T09:00:00Z",
    expires_at: "2026-08-30T09:00:00Z",
    revoked_at: null,
  },
  {
    id: "con-syn-02",
    merchant_id: "syn-m-00001",
    purpose: "early_warning_holiday",
    scope: "rolling_sales_ratio",
    granted_at: "2026-06-01T09:00:00Z",
    expires_at: "2026-08-30T09:00:00Z",
    revoked_at: null,
  },
];

export const SYNTHETIC_SLOW_WEEK: SlowWeekComparison = {
  is_synthetic: true,
  opening_cash_paise: 300000,
  restocking_threshold_paise: 150000,
  legacy_final_cash_paise: 240000,
  flex_final_cash_paise: 484500,
  cash_saved_paise: 244500,
  legacy_days_below_restock: 3,
  flex_days_below_restock: 0,
  flex_paused_days: 3,
  days: [
    {
      day_index: 1,
      sim_date: "2026-07-01",
      settlement_paise: 400000,
      is_slow_day: false,
      legacy_repayment_paise: 60000,
      legacy_closing_cash_paise: 390000,
      flex_repayment_paise: 40000,
      flex_closing_cash_paise: 410000,
      flex_paused: false,
    },
    {
      day_index: 2,
      sim_date: "2026-07-02",
      settlement_paise: 380000,
      is_slow_day: false,
      legacy_repayment_paise: 60000,
      legacy_closing_cash_paise: 460000,
      flex_repayment_paise: 38000,
      flex_closing_cash_paise: 502000,
      flex_paused: false,
    },
    {
      day_index: 3,
      sim_date: "2026-07-03",
      settlement_paise: 90000,
      is_slow_day: true,
      legacy_repayment_paise: 60000,
      legacy_closing_cash_paise: 240000,
      flex_repayment_paise: 0,
      flex_closing_cash_paise: 342000,
      flex_paused: true,
    },
    {
      day_index: 4,
      sim_date: "2026-07-04",
      settlement_paise: 75000,
      is_slow_day: true,
      legacy_repayment_paise: 60000,
      legacy_closing_cash_paise: 5000,
      flex_repayment_paise: 0,
      flex_closing_cash_paise: 167000,
      flex_paused: true,
    },
    {
      day_index: 5,
      sim_date: "2026-07-05",
      settlement_paise: 85000,
      is_slow_day: true,
      legacy_repayment_paise: 60000,
      legacy_closing_cash_paise: -220000,
      flex_repayment_paise: 0,
      flex_closing_cash_paise: 2000,
      flex_paused: true,
    },
    {
      day_index: 6,
      sim_date: "2026-07-06",
      settlement_paise: 420000,
      is_slow_day: false,
      legacy_repayment_paise: 60000,
      legacy_closing_cash_paise: -110000,
      flex_repayment_paise: 42000,
      flex_closing_cash_paise: 130000,
      flex_paused: false,
    },
    {
      day_index: 7,
      sim_date: "2026-07-07",
      settlement_paise: 480000,
      is_slow_day: false,
      legacy_repayment_paise: 60000,
      legacy_closing_cash_paise: 60000,
      flex_repayment_paise: 48000,
      flex_closing_cash_paise: 312000,
      flex_paused: false,
    },
  ],
};

export const SYNTHETIC_PORTFOLIO: PortfolioMetrics = {
  total_merchants: 2000,
  total_loans: 412,
  active_loans: 328,
  paused_loans: 27,
  delinquent_loans: 8,
  total_disbursed_paise: 618000000,
  total_outstanding_paise: 394000000,
  ai_kill_switch_active: false,
  pilot_kill_metric_status: "HEALTHY",
  delinquency_rate_bps: 194,
};

export const SYNTHETIC_DECISIONS: DecisionDetail[] = [
  {
    id: "dec-syn-ramesh-01",
    merchant_id: "syn-m-00001",
    outcome: "APPROVED",
    amount_paise: 1500000,
    reason_codes: [
      "HEALTHY_MEDIAN_TURNOVER",
      "HIGH_WEEKDAY_STABILITY",
      "ESTABLISHED_SETTLEMENT_HISTORY",
      "SIZED_TO_FORECAST_GAP",
    ],
    model_version: "flex-risk-logit-v1",
    inputs_hash: "e8c41b92a14f7c33",
    ai_mode: "AI_ACTIVE",
    risk_score_bps: 1120,
    created_at: "2026-07-01T08:15:00Z",
  },
  {
    id: "dec-syn-00002",
    merchant_id: "syn-m-00002",
    outcome: "DECLINED",
    amount_paise: 0,
    reason_codes: ["FRAUD_VELOCITY_SPIKE"],
    model_version: "flex-risk-logit-v1",
    inputs_hash: "9b11a0e4d23c8910",
    ai_mode: "AI_ACTIVE",
    risk_score_bps: 9000,
    created_at: "2026-07-01T08:16:00Z",
  },
];

export const SYNTHETIC_PILOT: PilotSimResult = {
  is_synthetic: true,
  weeks: 8,
  control: {
    merchants: 1000,
    gap_window_acceptance_pct: 19.2,
    repeat_draw_rate_pct: 31.4,
    delinquency_30d_pct: 6.4,
    slow_week_survival_pct: 71.0,
  },
  flex_line: {
    merchants: 1000,
    gap_window_acceptance_pct: 42.6,
    repeat_draw_rate_pct: 58.1,
    delinquency_30d_pct: 4.3,
    slow_week_survival_pct: 91.5,
  },
  kill_metric_triggered: false,
  summary:
    "Simulated RCT (synthetic): Flex Line improves gap-window acceptance and repeat draws while keeping 30-day delinquency within guardrail.",
};

export function getLocalExplainer(lang: LanguageCode): ExplainerResponse {
  if (lang === "hi") {
    return {
      offer_id: SYNTHETIC_OFFER.id,
      language: "hi",
      headline: "₹15,000 प्राप्त करें — लगभग ₹42 प्रति दिन",
      summary:
        "आपको ₹15,000 मिलेंगे। कुल वापसी ₹15,296 (30 दिन, 24% वार्षिक)। रोज़ आपकी बिक्री का 10% (अधिकतम ₹600) कटेगा। यदि बिक्री ₹1,200 से कम रही, तो उस दिन किस्त रुक जाएगी।",
      voice_script:
        "नमस्ते रमेश जी। गुरुवार के डिस्ट्रीब्यूटर पेमेंट से पहले आपके लिए 15,000 रुपये का फ्लेक्स लाइन ऑफर तैयार है। इसका खर्च लगभग 42 रुपये प्रति दिन है। कम बिक्री वाले दिन भुगतान अपने आप रुक जाएगा।",
      ai_disclosure:
        "यह जानकारी आपके ऑफर की शर्तों से बनाई गई है। आप कभी भी किसी व्यक्ति से इसकी समीक्षा करा सकते हैं।",
      used_fallback_template: true,
      template_id: "offer_explainer_v1",
    };
  }
  if (lang === "kn") {
    return {
      offer_id: SYNTHETIC_OFFER.id,
      language: "kn",
      headline: "₹15,000 ಪಡೆಯಿರಿ — ದಿನಕ್ಕೆ ಸುಮಾರು ₹42",
      summary:
        "ನಿಮಗೆ ₹15,000 ಸಿಗುತ್ತದೆ. ಒಟ್ಟು ಮರುಪಾವತಿ ₹15,296 (30 ದಿನಗಳು, 24% ವಾರ್ಷಿಕ). ದಿನದ ಮಾರಾಟದ 10% (ಗರಿಷ್ಠ ₹600) ಮಾತ್ರ ಕಡಿತವಾಗುತ್ತದೆ. ಮಾರಾಟ ₹1,200 ಕ್ಕಿಂತ ಕಡಿಮೆ ಇದ್ದರೆ ಆ ದಿನ ಪಾವತಿ ನಿಲ್ಲುತ್ತದೆ.",
      voice_script:
        "ನಮಸ್ಕಾರ ರಮೇಶ್ ಅವರೆ. ಗುರುವಾರದ ಡಿಸ್ಟ್ರಿಬ್ಯೂಟರ್ ಪಾವತಿಗೆ ಮುಂಚೆ ನಿಮಗಾಗಿ 15,000 ರೂಪಾಯಿ ಫ್ಲೆಕ್ಸ್ ಲೈನ್ ಆಫರ್ ಸಿದ್ಧವಾಗಿದೆ. ದಿನದ ವೆಚ್ಚ ಸುಮಾರು 42 ರೂಪಾಯಿ. ಕಡಿಮೆ ವ್ಯಾಪಾರದ ದಿನ ಪಾವತಿ ತಾನಾಗಿಯೇ ನಿಲ್ಲುತ್ತದೆ.",
      ai_disclosure:
        "ಈ ವಿವರಣೆಯನ್ನು ನಿಮ್ಮ ಆಫರ್ ನಿಯಮಗಳಿಂದ ರಚಿಸಲಾಗಿದೆ. ನೀವು ಯಾವಾಗ ಬೇಕಾದರೂ ಸಿಬ್ಬಂದಿಯಿಂದ ಪರಿಶೀಲಿಸಬಹುದು.",
      used_fallback_template: true,
      template_id: "offer_explainer_v1",
    };
  }
  return {
    offer_id: SYNTHETIC_OFFER.id,
    language: "en",
    headline: "Get ₹15,000 — about ₹42 per day",
    summary:
      "You receive ₹15,000. Total to repay is ₹15,296 over 30 days (24% yearly cost). You pay 10% of daily sales, capped at ₹600 per day. If sales drop below ₹1,200, your payment pauses automatically for that day.",
    voice_script:
      "Hello Ramesh. Before Thursday's distributor payment, you have a Flex Line offer for 15,000 rupees. It costs about 42 rupees per day. You repay 10 percent of daily sales, capped at 600 rupees, and slow days pause automatically.",
    ai_disclosure:
      "This explanation was generated from your offer terms. A person can review it anytime.",
    used_fallback_template: true,
    template_id: "offer_explainer_v1",
  };
}

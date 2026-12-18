export type LanguageCode = "en" | "hi" | "kn";

export type UserRole = "merchant" | "ops" | "lender";

export interface ForecastDayPoint {
  forecast_date: string;
  p10_paise: number;
  p50_paise: number;
  p90_paise: number;
}

export interface KeyFactStatement {
  principal_paise: number;
  total_repayable_paise: number;
  total_interest_paise: number;
  cost_per_day_paise: number;
  apr_bps: number;
  processing_fee_paise: number;
  base_tenor_days: number;
  max_tenor_days: number;
  repay_pct_bps: number;
  daily_cap_paise: number;
  pause_threshold_paise: number;
  cooling_off_hours: number;
  grievance_contact: string;
  schedule_rule_summary: string;
}

export interface OfferItem {
  id: string;
  merchant_id: string;
  decision_id: string;
  principal_paise: number;
  apr_bps: number;
  total_cost_paise: number;
  cost_per_day_paise: number;
  base_tenor_days: number;
  max_tenor_days: number;
  repay_pct_bps: number;
  daily_cap_paise: number;
  pause_threshold_paise: number;
  kfs_json: KeyFactStatement;
  status: string;
  expires_at: string;
}

export interface LoanItem {
  id: string;
  lender_loan_ref: string;
  principal_paise: number;
  outstanding_principal_paise: number;
  accrued_interest_paise: number;
  apr_bps: number;
  state: string;
  repay_pct_bps: number;
  daily_cap_paise: number;
  pause_threshold_paise: number;
  base_tenor_days: number;
  max_tenor_days: number;
  extension_days_used: number;
  callback_required: boolean;
  cooling_off_ends_at: string;
}

export interface ConsentItem {
  id: string;
  merchant_id: string;
  purpose: string;
  scope: string;
  granted_at: string;
  expires_at: string;
  revoked_at: string | null;
}

export interface ExplainerResponse {
  offer_id: string;
  language: LanguageCode;
  headline: string;
  summary: string;
  voice_script: string;
  ai_disclosure: string;
  used_fallback_template: boolean;
  template_id: string;
}

export interface SlowWeekDayPoint {
  day_index: number;
  sim_date: string;
  settlement_paise: number;
  is_slow_day: boolean;
  legacy_repayment_paise: number;
  legacy_closing_cash_paise: number;
  flex_repayment_paise: number;
  flex_closing_cash_paise: number;
  flex_paused: boolean;
}

export interface SlowWeekComparison {
  is_synthetic: boolean;
  opening_cash_paise: number;
  restocking_threshold_paise: number;
  legacy_final_cash_paise: number;
  flex_final_cash_paise: number;
  cash_saved_paise: number;
  legacy_days_below_restock: number;
  flex_days_below_restock: number;
  flex_paused_days: number;
  days: SlowWeekDayPoint[];
}

export interface DecisionDetail {
  id: string;
  merchant_id: string;
  outcome: string;
  amount_paise: number;
  reason_codes: string[];
  model_version: string;
  inputs_hash: string;
  ai_mode: string;
  risk_score_bps: number;
  created_at: string;
}

export interface PortfolioMetrics {
  total_merchants: number;
  total_loans: number;
  active_loans: number;
  paused_loans: number;
  delinquent_loans: number;
  total_disbursed_paise: number;
  total_outstanding_paise: number;
  ai_kill_switch_active: boolean;
  pilot_kill_metric_status: string;
  delinquency_rate_bps: number;
}

export interface PilotArmMetrics {
  merchants: number;
  gap_window_acceptance_pct: number;
  repeat_draw_rate_pct: number;
  delinquency_30d_pct: number;
  slow_week_survival_pct: number;
}

export interface PilotSimResult {
  is_synthetic: boolean;
  weeks: number;
  control: PilotArmMetrics;
  flex_line: PilotArmMetrics;
  kill_metric_triggered: boolean;
  summary: string;
}

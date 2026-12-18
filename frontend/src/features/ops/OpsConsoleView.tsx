import { useState } from "react";
import { AlertOctagon, Play, ShieldAlert } from "lucide-react";
import { useTranslation } from "react-i18next";
import { formatPaiseToRupees } from "../../lib/money";
import type { DecisionDetail, PilotSimResult, PortfolioMetrics } from "../../lib/types";

interface OpsConsoleViewProps {
  portfolio: PortfolioMetrics;
  decisions: DecisionDetail[];
  pilot: PilotSimResult;
  killSwitchPending: boolean;
  onRequestKillSwitch: (enable: boolean) => void;
  onApproveKillSwitch: () => void;
  onRunPilot: () => void;
}

export function OpsConsoleView({
  portfolio,
  decisions,
  pilot,
  killSwitchPending,
  onRequestKillSwitch,
  onApproveKillSwitch,
  onRunPilot,
}: OpsConsoleViewProps) {
  const { t } = useTranslation();
  const [selectedDecision, setSelectedDecision] = useState<DecisionDetail | null>(
    decisions[0] ?? null
  );

  return (
    <div className="space-y-6">
      {portfolio.ai_kill_switch_active && (
        <div
          role="alert"
          className="flex items-center gap-3 rounded-md border border-danger bg-danger-bg p-4 text-danger"
        >
          <AlertOctagon className="h-6 w-6 shrink-0" strokeWidth={1.75} aria-hidden="true" />
          <span className="font-semibold">{t("ops.killSwitchBanner")}</span>
        </div>
      )}

      {/* Portfolio & Kill Metric */}
      <section className="rounded-md border border-border bg-surface p-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 className="text-xl font-bold text-text">{t("ops.title")}</h2>
          <div className="flex flex-wrap gap-2">
            {!killSwitchPending ? (
              <button
                type="button"
                onClick={() => onRequestKillSwitch(!portfolio.ai_kill_switch_active)}
                className="inline-flex min-h-[48px] items-center gap-2 rounded-sm border border-danger bg-danger-bg px-4 py-2 text-sm font-semibold text-danger"
              >
                <ShieldAlert className="h-5 w-5" strokeWidth={1.75} aria-hidden="true" />
                {portfolio.ai_kill_switch_active
                  ? t("ops.restoreAi")
                  : t("ops.requestKillSwitch")}
              </button>
            ) : (
              <button
                type="button"
                onClick={onApproveKillSwitch}
                className="inline-flex min-h-[48px] items-center gap-2 rounded-sm bg-danger px-4 py-2 text-sm font-semibold text-on-primary"
              >
                <ShieldAlert className="h-5 w-5" strokeWidth={1.75} aria-hidden="true" />
                {t("ops.approveKillSwitch")}
              </button>
            )}
          </div>
        </div>

        <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <div className="rounded-sm border border-border bg-surface-2 p-4">
            <div className="text-xs text-text-muted">Active / Paused Loans</div>
            <div className="mt-1 tabular-nums text-2xl font-bold text-text">
              {portfolio.active_loans} / {portfolio.paused_loans}
            </div>
          </div>
          <div className="rounded-sm border border-border bg-surface-2 p-4">
            <div className="text-xs text-text-muted">Total Disbursed</div>
            <div className="mt-1 tabular-nums text-2xl font-bold text-text">
              {formatPaiseToRupees(portfolio.total_disbursed_paise)}
            </div>
          </div>
          <div className="rounded-sm border border-border bg-surface-2 p-4">
            <div className="text-xs text-text-muted">30d Delinquency</div>
            <div className="mt-1 tabular-nums text-2xl font-bold text-text">
              {(portfolio.delinquency_rate_bps / 100).toFixed(2)}%
            </div>
          </div>
          <div className="rounded-sm border border-border bg-success-bg p-4">
            <div className="text-xs text-success">Pilot Kill Metric</div>
            <div className="mt-1 text-xl font-bold text-success">
              {portfolio.pilot_kill_metric_status}
            </div>
          </div>
        </div>
      </section>

      {/* Decision Drill-Down */}
      <section className="rounded-md border border-border bg-surface p-6">
        <h3 className="text-lg font-semibold text-text">{t("ops.decisionsTitle")}</h3>
        <div className="mt-3 overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="border-b border-border bg-surface-2 text-text-muted">
                <th className="p-2">Decision ID</th>
                <th className="p-2">Outcome</th>
                <th className="p-2">Amount</th>
                <th className="p-2">Model</th>
                <th className="p-2">Reason Codes</th>
              </tr>
            </thead>
            <tbody>
              {decisions.map((d) => (
                <tr
                  key={d.id}
                  onClick={() => setSelectedDecision(d)}
                  className="cursor-pointer border-b border-border hover:bg-surface-2"
                >
                  <td className="p-2 font-mono text-xs">{d.id}</td>
                  <td className="p-2 font-semibold">{d.outcome}</td>
                  <td className="p-2 tabular-nums">{formatPaiseToRupees(d.amount_paise)}</td>
                  <td className="p-2 font-mono text-xs">{d.model_version}</td>
                  <td className="p-2">
                    <div className="flex flex-wrap gap-1">
                      {d.reason_codes.map((rc) => (
                        <span
                          key={rc}
                          className="rounded-sm border border-border bg-surface-2 px-2 py-0.5 font-mono text-xs"
                        >
                          {rc}
                        </span>
                      ))}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        {selectedDecision && (
          <div className="mt-4 rounded-sm border border-border bg-surface-2 p-3 text-xs">
            <span className="font-semibold">Selected:</span>{" "}
            <span className="font-mono">{selectedDecision.id}</span> · AI Mode:{" "}
            <strong>{selectedDecision.ai_mode}</strong> · Inputs Hash:{" "}
            <span className="font-mono">{selectedDecision.inputs_hash}</span> · Risk Score:{" "}
            {(selectedDecision.risk_score_bps / 100).toFixed(1)}%
          </div>
        )}
      </section>

      {/* Pilot RCT Simulator */}
      <section className="rounded-md border border-border bg-surface p-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h3 className="text-lg font-semibold text-text">{t("ops.pilotTitle")}</h3>
            <p className="mt-1 text-sm text-text-muted">{pilot.summary}</p>
          </div>
          <button
            type="button"
            onClick={onRunPilot}
            className="inline-flex min-h-[48px] items-center gap-2 rounded-sm bg-primary px-4 py-2 text-sm font-semibold text-on-primary hover:bg-primary-hover"
          >
            <Play className="h-4 w-4" strokeWidth={1.75} aria-hidden="true" />
            {t("ops.runPilot")}
          </button>
        </div>

        <div className="mt-4 grid gap-4 md:grid-cols-2">
          <div className="rounded-sm border border-border bg-surface-2 p-4">
            <div className="text-sm font-bold text-text">Control (Standard Fixed EDI)</div>
            <dl className="mt-2 space-y-1 text-sm tabular-nums">
              <div className="flex justify-between">
                <dt className="text-text-muted">Gap-window acceptance</dt>
                <dd>{pilot.control.gap_window_acceptance_pct}%</dd>
              </div>
              <div className="flex justify-between">
                <dt className="text-text-muted">90-day repeat draw</dt>
                <dd>{pilot.control.repeat_draw_rate_pct}%</dd>
              </div>
              <div className="flex justify-between">
                <dt className="text-text-muted">30-day delinquency</dt>
                <dd>{pilot.control.delinquency_30d_pct}%</dd>
              </div>
              <div className="flex justify-between">
                <dt className="text-text-muted">Slow-week survival</dt>
                <dd>{pilot.control.slow_week_survival_pct}%</dd>
              </div>
            </dl>
          </div>

          <div className="rounded-sm border border-success bg-success-bg/30 p-4">
            <div className="text-sm font-bold text-success">Treatment (Flex Line)</div>
            <dl className="mt-2 space-y-1 text-sm tabular-nums">
              <div className="flex justify-between">
                <dt className="text-text-muted">Gap-window acceptance</dt>
                <dd className="font-bold text-success">
                  {pilot.flex_line.gap_window_acceptance_pct}%
                </dd>
              </div>
              <div className="flex justify-between">
                <dt className="text-text-muted">90-day repeat draw</dt>
                <dd className="font-bold text-success">{pilot.flex_line.repeat_draw_rate_pct}%</dd>
              </div>
              <div className="flex justify-between">
                <dt className="text-text-muted">30-day delinquency</dt>
                <dd className="font-bold text-success">{pilot.flex_line.delinquency_30d_pct}%</dd>
              </div>
              <div className="flex justify-between">
                <dt className="text-text-muted">Slow-week survival</dt>
                <dd className="font-bold text-success">{pilot.flex_line.slow_week_survival_pct}%</dd>
              </div>
            </dl>
          </div>
        </div>
      </section>
    </div>
  );
}

import { useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  FileText,
  PauseCircle,
  Volume2,
  XCircle,
} from "lucide-react";
import { useTranslation } from "react-i18next";
import {
  Area,
  CartesianGrid,
  ComposedChart,
  Line,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { formatPaiseToRupees } from "../../lib/money";
import type {
  ExplainerResponse,
  ForecastDayPoint,
  LoanItem,
  OfferItem,
} from "../../lib/types";

interface MerchantHomeViewProps {
  forecast: ForecastDayPoint[];
  offer: OfferItem | null;
  loans: LoanItem[];
  explainer: ExplainerResponse;
  holidayOffered: boolean;
  onAcceptOffer: () => void;
  onDeclineOffer: () => void;
  onCancelLoan: (loanId: string) => void;
  onAcceptHoliday: () => void;
  onOpenSoundbox: () => void;
}

export function MerchantHomeView({
  forecast,
  offer,
  loans,
  explainer,
  holidayOffered,
  onAcceptOffer,
  onDeclineOffer,
  onCancelLoan,
  onAcceptHoliday,
  onOpenSoundbox,
}: MerchantHomeViewProps) {
  const { t } = useTranslation();
  const [showTable, setShowTable] = useState(false);
  const [kfsOpened, setKfsOpened] = useState(false);
  const [showKfsModal, setShowKfsModal] = useState(false);
  const [showWhy, setShowWhy] = useState(false);

  const chartData = forecast.map((pt) => ({
    date: pt.forecast_date.slice(5),
    p10: Math.round(pt.p10_paise / 100),
    p50: Math.round(pt.p50_paise / 100),
    p90: Math.round(pt.p90_paise / 100),
    band: [Math.round(pt.p10_paise / 100), Math.round(pt.p90_paise / 100)],
  }));

  return (
    <div className="space-y-6">
      {/* Early warning holiday banner */}
      {holidayOffered && (
        <section
          aria-live="polite"
          className="rounded-md border border-border bg-warning-bg p-4 text-warning-text"
        >
          <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <div className="flex items-start gap-3">
              <PauseCircle className="mt-0.5 h-6 w-6 shrink-0" strokeWidth={1.75} aria-hidden="true" />
              <div>
                <h2 className="text-base font-semibold">{t("merchant.earlyWarningTitle")}</h2>
                <p className="text-sm">{t("merchant.earlyWarningBody")}</p>
              </div>
            </div>
            <button
              type="button"
              onClick={onAcceptHoliday}
              className="min-h-[48px] shrink-0 rounded-sm bg-primary px-4 py-2 text-sm font-semibold text-on-primary hover:bg-primary-hover"
            >
              {t("merchant.acceptHoliday")}
            </button>
          </div>
        </section>
      )}

      {/* Gap alert banner */}
      {offer && offer.status === "OFFERED" && (
        <section
          aria-live="polite"
          className="rounded-md border border-border bg-surface p-5"
        >
          <div className="flex items-start gap-3">
            <AlertTriangle
              className="mt-0.5 h-6 w-6 shrink-0 text-warning-text"
              strokeWidth={1.75}
              aria-hidden="true"
            />
            <div>
              <h2 className="text-lg font-semibold text-text">{t("merchant.gapAlertTitle")}</h2>
              <p className="mt-1 text-sm text-text-muted">{t("merchant.gapAlertBody")}</p>
            </div>
          </div>

          {/* Offer card */}
          <div className="mt-4 rounded-md border border-border bg-surface-2 p-4">
            <div className="flex flex-wrap items-baseline justify-between gap-4">
              <div>
                <div className="tabular-nums text-4xl font-bold text-primary">
                  {formatPaiseToRupees(offer.principal_paise)}
                </div>
                <div className="mt-1 text-sm text-text-muted">
                  {t("merchant.totalRepay")}:{" "}
                  <span className="tabular-nums font-semibold text-text">
                    {formatPaiseToRupees(offer.kfs_json.total_repayable_paise)}
                  </span>{" "}
                  · {(offer.apr_bps / 100).toFixed(0)}% {t("merchant.yearlyCost")}
                </div>
              </div>
              <div className="text-left sm:text-right">
                <div className="tabular-nums text-2xl font-semibold text-success">
                  {formatPaiseToRupees(offer.cost_per_day_paise)} {t("merchant.perDay")}
                </div>
                <div className="text-sm text-text-muted">
                  {t("merchant.daysToRepay")}: {offer.base_tenor_days}–{offer.max_tenor_days}
                </div>
              </div>
            </div>

            <p className="mt-3 text-sm text-text">{explainer.summary}</p>
            <p className="mt-1 text-xs text-text-muted">{explainer.ai_disclosure}</p>

            <div className="mt-4 flex flex-wrap gap-2">
              <button
                type="button"
                onClick={onOpenSoundbox}
                className="inline-flex min-h-[48px] items-center gap-2 rounded-sm border border-border bg-surface px-4 py-2 text-sm font-semibold text-text hover:bg-surface-2"
              >
                <Volume2 className="h-5 w-5 text-accent-text" strokeWidth={1.75} aria-hidden="true" />
                {t("merchant.listen")}
              </button>
              <button
                type="button"
                onClick={() => {
                  setKfsOpened(true);
                  setShowKfsModal(true);
                }}
                className="inline-flex min-h-[48px] items-center gap-2 rounded-sm border border-border bg-surface px-4 py-2 text-sm font-semibold text-accent-text hover:bg-surface-2"
              >
                <FileText className="h-5 w-5" strokeWidth={1.75} aria-hidden="true" />
                {t("merchant.viewKfs")}
              </button>
              <button
                type="button"
                onClick={() => setShowWhy((prev) => !prev)}
                className="inline-flex min-h-[48px] items-center rounded-sm px-3 py-2 text-sm font-medium text-info underline"
              >
                {t("merchant.whyOffer")}
              </button>
            </div>

            {showWhy && (
              <div className="mt-3 rounded-sm border border-border bg-surface p-3 text-sm text-text">
                {offer.kfs_json.schedule_rule_summary}
              </div>
            )}

            {!kfsOpened && (
              <p className="mt-3 text-xs font-medium text-warning-text">
                {t("merchant.kfsReadHint")}
              </p>
            )}

            <div className="mt-4 flex flex-wrap gap-3">
              <button
                type="button"
                disabled={!kfsOpened}
                onClick={onAcceptOffer}
                className="inline-flex min-h-[48px] items-center gap-2 rounded-sm bg-primary px-5 py-2 text-sm font-semibold text-on-primary hover:bg-primary-hover disabled:cursor-not-allowed disabled:opacity-50"
              >
                <CheckCircle2 className="h-5 w-5" strokeWidth={1.75} aria-hidden="true" />
                {t("merchant.acceptOffer")}
              </button>
              <button
                type="button"
                onClick={onDeclineOffer}
                className="inline-flex min-h-[48px] items-center gap-2 rounded-sm border border-border bg-surface px-5 py-2 text-sm font-semibold text-text hover:bg-surface-2"
              >
                <XCircle className="h-5 w-5" strokeWidth={1.75} aria-hidden="true" />
                {t("merchant.declineOffer")}
              </button>
            </div>
          </div>
        </section>
      )}

      {/* KFS Modal */}
      {showKfsModal && offer && (
        <div
          role="dialog"
          aria-modal="true"
          aria-labelledby="kfs-dialog-title"
          className="fixed inset-0 z-50 flex items-center justify-center bg-text/40 p-4"
        >
          <div className="w-full max-w-lg rounded-lg border border-border bg-surface p-6 shadow-lg">
            <h3 id="kfs-dialog-title" className="text-lg font-bold text-text">
              {t("merchant.viewKfs")}
            </h3>
            <dl className="mt-4 space-y-2 text-sm">
              <div className="flex justify-between border-b border-border py-1.5">
                <dt className="text-text-muted">Amount you get</dt>
                <dd className="tabular-nums font-semibold">
                  {formatPaiseToRupees(offer.kfs_json.principal_paise)}
                </dd>
              </div>
              <div className="flex justify-between border-b border-border py-1.5">
                <dt className="text-text-muted">{t("merchant.totalRepay")}</dt>
                <dd className="tabular-nums font-semibold">
                  {formatPaiseToRupees(offer.kfs_json.total_repayable_paise)}
                </dd>
              </div>
              <div className="flex justify-between border-b border-border py-1.5">
                <dt className="text-text-muted">Cost {t("merchant.perDay")}</dt>
                <dd className="tabular-nums font-semibold">
                  {formatPaiseToRupees(offer.kfs_json.cost_per_day_paise)}
                </dd>
              </div>
              <div className="flex justify-between border-b border-border py-1.5">
                <dt className="text-text-muted">APR (fixed)</dt>
                <dd className="tabular-nums font-semibold">{(offer.apr_bps / 100).toFixed(0)}%</dd>
              </div>
              <div className="flex justify-between border-b border-border py-1.5">
                <dt className="text-text-muted">Cooling-off period</dt>
                <dd className="font-semibold">{offer.kfs_json.cooling_off_hours} hours (free cancel)</dd>
              </div>
              <div className="py-1.5">
                <dt className="text-text-muted">Schedule rule</dt>
                <dd className="mt-0.5 text-text">{offer.kfs_json.schedule_rule_summary}</dd>
              </div>
              <div className="py-1.5">
                <dt className="text-text-muted">Grievance contact</dt>
                <dd className="mt-0.5 font-mono text-xs text-text">
                  {offer.kfs_json.grievance_contact}
                </dd>
              </div>
            </dl>
            <div className="mt-5 flex justify-end">
              <button
                type="button"
                onClick={() => setShowKfsModal(false)}
                className="min-h-[48px] rounded-sm bg-primary px-5 py-2 text-sm font-semibold text-on-primary hover:bg-primary-hover"
              >
                Close &amp; Continue
              </button>
            </div>
          </div>
        </div>
      )}

      {/* 14-day Forecast chart + accessible data table */}
      <section className="rounded-md border border-border bg-surface p-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-lg font-semibold text-text">{t("merchant.forecastTitle")}</h2>
          <button
            type="button"
            onClick={() => setShowTable((prev) => !prev)}
            className="min-h-[48px] rounded-sm border border-border bg-surface px-3 py-1.5 text-sm font-medium text-accent-text hover:bg-surface-2"
          >
            {showTable ? t("merchant.hideTable") : t("merchant.showTable")}
          </button>
        </div>

        <div className="mt-4 h-64 w-full" aria-label={t("merchant.forecastTitle")}>
          <ResponsiveContainer width="100%" height="100%">
            <ComposedChart data={chartData}>
              <CartesianGrid stroke="var(--border)" strokeDasharray="3 3" />
              <XAxis dataKey="date" stroke="var(--text-muted)" fontSize={12} />
              <YAxis stroke="var(--text-muted)" fontSize={12} />
              <Tooltip />
              <Area
                type="monotone"
                dataKey="p90"
                stroke="none"
                fill="var(--accent)"
                fillOpacity={0.15}
                name="Upper band (p90 ₹)"
              />
              <Line
                type="monotone"
                dataKey="p50"
                stroke="var(--accent)"
                strokeWidth={2.5}
                dot={false}
                name="Expected sales (p50 ₹)"
              />
              <Line
                type="monotone"
                dataKey="p10"
                stroke="var(--text)"
                strokeDasharray="4 4"
                strokeWidth={1.5}
                dot={false}
                name="Conservative (p10 ₹)"
              />
            </ComposedChart>
          </ResponsiveContainer>
        </div>

        {showTable && (
          <div className="mt-4 overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b border-border bg-surface-2 text-text-muted">
                  <th className="p-2">Date</th>
                  <th className="p-2">Low (p10)</th>
                  <th className="p-2">Expected (p50)</th>
                  <th className="p-2">High (p90)</th>
                </tr>
              </thead>
              <tbody>
                {forecast.map((pt) => (
                  <tr key={pt.forecast_date} className="border-b border-border tabular-nums">
                    <td className="p-2">{pt.forecast_date}</td>
                    <td className="p-2">{formatPaiseToRupees(pt.p10_paise)}</td>
                    <td className="p-2 font-semibold">{formatPaiseToRupees(pt.p50_paise)}</td>
                    <td className="p-2">{formatPaiseToRupees(pt.p90_paise)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {/* Active loans */}
      <section className="rounded-md border border-border bg-surface p-5">
        <h2 className="text-lg font-semibold text-text">{t("merchant.activeLoans")}</h2>
        <div className="mt-3 space-y-3">
          {loans.map((ln) => (
            <div
              key={ln.id}
              className="flex flex-col gap-3 rounded-sm border border-border bg-surface-2 p-4 sm:flex-row sm:items-center sm:justify-between"
            >
              <div>
                <div className="flex flex-wrap items-center gap-2">
                  <span className="tabular-nums text-lg font-bold text-text">
                    {formatPaiseToRupees(ln.principal_paise)}
                  </span>
                  <span className="rounded-full bg-success-bg px-2.5 py-0.5 text-xs font-semibold text-success">
                    {ln.state}
                  </span>
                </div>
                <p className="mt-1 text-sm text-text-muted tabular-nums">
                  Remaining: {formatPaiseToRupees(ln.outstanding_principal_paise)} · Extension days
                  used: {ln.extension_days_used}/{ln.max_tenor_days - ln.base_tenor_days}
                </p>
              </div>
              {ln.state === "COOLING_OFF" && (
                <button
                  type="button"
                  onClick={() => onCancelLoan(ln.id)}
                  className="min-h-[48px] rounded-sm border border-danger bg-danger-bg px-4 py-2 text-sm font-semibold text-danger"
                >
                  {t("merchant.cancelDraw")}
                </button>
              )}
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}

import { useTranslation } from "react-i18next";
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { formatPaiseToRupees } from "../../lib/money";
import type { SlowWeekComparison } from "../../lib/types";

interface SlowWeekViewProps {
  data: SlowWeekComparison;
}

export function SlowWeekView({ data }: SlowWeekViewProps) {
  const { t } = useTranslation();

  const chartData = data.days.map((d) => ({
    day: `Day ${d.day_index}${d.is_slow_day ? " (Slow)" : ""}`,
    legacyCash: Math.round(d.legacy_closing_cash_paise / 100),
    flexCash: Math.round(d.flex_closing_cash_paise / 100),
  }));

  const restockRupees = Math.round(data.restocking_threshold_paise / 100);

  return (
    <div className="space-y-6">
      <section className="rounded-md border border-border bg-surface p-6">
        <h2 className="text-xl font-bold text-text">{t("slowWeek.title")}</h2>
        <p className="mt-1 text-sm text-text-muted">{t("slowWeek.subtitle")}</p>

        {/* Summary KPI strip */}
        <div className="mt-4 grid gap-3 sm:grid-cols-3">
          <div className="rounded-sm border border-border bg-success-bg p-4">
            <div className="text-xs font-medium text-success">{t("slowWeek.cashSaved")}</div>
            <div className="mt-1 tabular-nums text-2xl font-bold text-success">
              {formatPaiseToRupees(data.cash_saved_paise)}
            </div>
          </div>
          <div className="rounded-sm border border-border bg-warning-bg p-4">
            <div className="text-xs font-medium text-warning-text">{t("slowWeek.pausedDays")}</div>
            <div className="mt-1 tabular-nums text-2xl font-bold text-warning-text">
              {data.flex_paused_days} / 7
            </div>
          </div>
          <div className="rounded-sm border border-border bg-surface-2 p-4">
            <div className="text-xs font-medium text-text-muted">{t("slowWeek.belowRestock")}</div>
            <div className="mt-1 tabular-nums text-lg font-bold text-text">
              <span className="text-danger">{data.legacy_days_below_restock}</span> vs{" "}
              <span className="text-success">{data.flex_days_below_restock}</span>
            </div>
          </div>
        </div>

        {/* Shared-scale closing cash chart */}
        <div className="mt-6 h-72 w-full" aria-label={t("slowWeek.title")}>
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={chartData}>
              <CartesianGrid stroke="var(--border)" strokeDasharray="3 3" />
              <XAxis dataKey="day" stroke="var(--text-muted)" fontSize={12} />
              <YAxis stroke="var(--text-muted)" fontSize={12} />
              <Tooltip />
              <Legend />
              <ReferenceLine
                y={restockRupees}
                stroke="var(--warning-text)"
                strokeDasharray="3 3"
                label="Restocking Buffer"
              />
              <Line
                type="monotone"
                dataKey="flexCash"
                name={t("slowWeek.flexLabel")}
                stroke="var(--success)"
                strokeWidth={2.5}
                dot={{ r: 4 }}
              />
              <Line
                type="monotone"
                dataKey="legacyCash"
                name={t("slowWeek.legacyLabel")}
                stroke="var(--danger)"
                strokeWidth={2}
                strokeDasharray="5 5"
                dot={{ r: 4 }}
              />
            </LineChart>
          </ResponsiveContainer>
        </div>

        {/* Side-by-side split panels */}
        <div className="mt-6 grid gap-4 md:grid-cols-2">
          <div className="rounded-md border border-danger bg-danger-bg/30 p-4">
            <h3 className="text-base font-bold text-danger">{t("slowWeek.legacyLabel")}</h3>
            <p className="mt-1 text-sm text-text-muted">
              Closing cash: <strong className="tabular-nums">{formatPaiseToRupees(data.legacy_final_cash_paise)}</strong>
            </p>
            <ul className="mt-3 space-y-1.5 text-sm">
              {data.days.map((d) => (
                <li key={d.day_index} className="flex justify-between tabular-nums">
                  <span>
                    Day {d.day_index} ({formatPaiseToRupees(d.settlement_paise)})
                  </span>
                  <span className="text-danger">
                    -{formatPaiseToRupees(d.legacy_repayment_paise)} →{" "}
                    {formatPaiseToRupees(d.legacy_closing_cash_paise)}
                  </span>
                </li>
              ))}
            </ul>
          </div>

          <div className="rounded-md border border-success bg-success-bg/30 p-4">
            <h3 className="text-base font-bold text-success">{t("slowWeek.flexLabel")}</h3>
            <p className="mt-1 text-sm text-text-muted">
              Closing cash: <strong className="tabular-nums">{formatPaiseToRupees(data.flex_final_cash_paise)}</strong>
            </p>
            <ul className="mt-3 space-y-1.5 text-sm">
              {data.days.map((d) => (
                <li key={d.day_index} className="flex justify-between tabular-nums">
                  <span>
                    Day {d.day_index} ({formatPaiseToRupees(d.settlement_paise)})
                  </span>
                  <span className="text-success">
                    {d.flex_paused ? (
                      <span className="rounded-sm bg-warning-bg px-1.5 py-0.5 text-xs font-semibold text-warning-text">
                        PAUSED (₹0)
                      </span>
                    ) : (
                      `-${formatPaiseToRupees(d.flex_repayment_paise)}`
                    )}{" "}
                    → {formatPaiseToRupees(d.flex_closing_cash_paise)}
                  </span>
                </li>
              ))}
            </ul>
          </div>
        </div>
      </section>
    </div>
  );
}

import { useTranslation } from "react-i18next";
import { formatPaiseToRupees } from "../../lib/money";
import type { LoanItem } from "../../lib/types";

interface LenderViewProps {
  loans: LoanItem[];
}

export function LenderView({ loans }: LenderViewProps) {
  const { t } = useTranslation();
  const totalPrincipal = loans.reduce((acc, ln) => acc + ln.principal_paise, 0);
  const totalOutstanding = loans.reduce((acc, ln) => acc + ln.outstanding_principal_paise, 0);

  return (
    <section className="space-y-4 rounded-md border border-border bg-surface p-6">
      <div>
        <h2 className="text-xl font-bold text-text">{t("lender.title")}</h2>
        <p className="mt-1 text-sm text-text-muted">{t("lender.subtitle")}</p>
      </div>

      <div className="grid gap-3 sm:grid-cols-3">
        <div className="rounded-sm border border-border bg-surface-2 p-4">
          <div className="text-xs text-text-muted">Loans on Book</div>
          <div className="mt-1 tabular-nums text-2xl font-bold">{loans.length}</div>
        </div>
        <div className="rounded-sm border border-border bg-surface-2 p-4">
          <div className="text-xs text-text-muted">Total Disbursed</div>
          <div className="mt-1 tabular-nums text-2xl font-bold">
            {formatPaiseToRupees(totalPrincipal)}
          </div>
        </div>
        <div className="rounded-sm border border-border bg-surface-2 p-4">
          <div className="text-xs text-text-muted">Outstanding Principal</div>
          <div className="mt-1 tabular-nums text-2xl font-bold">
            {formatPaiseToRupees(totalOutstanding)}
          </div>
        </div>
      </div>

      <div className="overflow-x-auto">
        <table className="w-full text-left text-sm">
          <thead>
            <tr className="border-b border-border bg-surface-2 text-text-muted">
              <th className="p-2">Lender Ref</th>
              <th className="p-2">Principal</th>
              <th className="p-2">Outstanding</th>
              <th className="p-2">APR</th>
              <th className="p-2">State</th>
              <th className="p-2">Ext Days</th>
            </tr>
          </thead>
          <tbody>
            {loans.map((ln) => (
              <tr key={ln.id} className="border-b border-border tabular-nums">
                <td className="p-2 font-mono text-xs">{ln.lender_loan_ref}</td>
                <td className="p-2">{formatPaiseToRupees(ln.principal_paise)}</td>
                <td className="p-2">{formatPaiseToRupees(ln.outstanding_principal_paise)}</td>
                <td className="p-2">{(ln.apr_bps / 100).toFixed(0)}%</td>
                <td className="p-2 font-semibold">{ln.state}</td>
                <td className="p-2">{ln.extension_days_used}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

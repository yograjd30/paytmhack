import { Download, Shield, Trash2 } from "lucide-react";
import { useTranslation } from "react-i18next";
import type { ConsentItem } from "../../lib/types";

interface PrivacyViewProps {
  consents: ConsentItem[];
  erased: boolean;
  onToggleConsent: (consentId: string) => void;
  onExport: () => void;
  onErase: () => void;
}

export function PrivacyView({
  consents,
  erased,
  onToggleConsent,
  onExport,
  onErase,
}: PrivacyViewProps) {
  const { t } = useTranslation();

  return (
    <section className="space-y-5 rounded-md border border-border bg-surface p-6">
      <div className="flex items-start gap-3">
        <Shield className="mt-0.5 h-6 w-6 text-primary" strokeWidth={1.75} aria-hidden="true" />
        <div>
          <h2 className="text-xl font-bold text-text">{t("privacy.title")}</h2>
          <p className="mt-1 text-sm text-text-muted">{t("privacy.subtitle")}</p>
        </div>
      </div>

      {erased && (
        <div
          role="status"
          className="rounded-sm border border-border bg-surface-2 p-3 text-sm font-semibold text-text"
        >
          {t("privacy.erasedBanner")}
        </div>
      )}

      <div className="space-y-3">
        {consents.map((c) => {
          const active = c.revoked_at === null;
          return (
            <div
              key={c.id}
              className="flex flex-col gap-3 rounded-sm border border-border bg-surface-2 p-4 sm:flex-row sm:items-center sm:justify-between"
            >
              <div>
                <div className="flex items-center gap-2">
                  <span className="font-semibold text-text">{c.purpose}</span>
                  <span
                    className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${
                      active
                        ? "bg-success-bg text-success"
                        : "bg-surface text-text-muted border border-border"
                    }`}
                  >
                    {active ? t("privacy.active") : t("privacy.revoked")}
                  </span>
                </div>
                <p className="mt-1 text-xs text-text-muted">Scope: {c.scope}</p>
              </div>
              <button
                type="button"
                onClick={() => onToggleConsent(c.id)}
                className="min-h-[48px] rounded-sm border border-border bg-surface px-4 py-2 text-sm font-semibold text-text hover:bg-surface-2"
              >
                {active ? t("privacy.revoke") : t("privacy.grant")}
              </button>
            </div>
          );
        })}
      </div>

      <div className="flex flex-wrap gap-3 pt-2">
        <button
          type="button"
          onClick={onExport}
          className="inline-flex min-h-[48px] items-center gap-2 rounded-sm border border-border bg-surface px-4 py-2 text-sm font-semibold text-text hover:bg-surface-2"
        >
          <Download className="h-5 w-5" strokeWidth={1.75} aria-hidden="true" />
          {t("privacy.export")}
        </button>
        <button
          type="button"
          onClick={onErase}
          className="inline-flex min-h-[48px] items-center gap-2 rounded-sm border border-danger bg-danger-bg px-4 py-2 text-sm font-semibold text-danger"
        >
          <Trash2 className="h-5 w-5" strokeWidth={1.75} aria-hidden="true" />
          {t("privacy.erase")}
        </button>
      </div>
    </section>
  );
}

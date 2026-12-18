import { Suspense, lazy, useState } from "react";
import { ShieldCheck } from "lucide-react";
import { useTranslation } from "react-i18next";
import { MerchantHomeView } from "../features/merchant/MerchantHomeView";

const PrivacyView = lazy(() =>
  import("../features/consent/PrivacyView").then((m) => ({ default: m.PrivacyView }))
);
const LenderView = lazy(() =>
  import("../features/lender/LenderView").then((m) => ({ default: m.LenderView }))
);
const OpsConsoleView = lazy(() =>
  import("../features/ops/OpsConsoleView").then((m) => ({ default: m.OpsConsoleView }))
);
const SlowWeekView = lazy(() =>
  import("../features/slow-week/SlowWeekView").then((m) => ({ default: m.SlowWeekView }))
);
const SoundboxView = lazy(() =>
  import("../features/soundbox/SoundboxView").then((m) => ({ default: m.SoundboxView }))
);
import {
  SYNTHETIC_CONSENTS,
  SYNTHETIC_DECISIONS,
  SYNTHETIC_FORECAST,
  SYNTHETIC_LOANS,
  SYNTHETIC_OFFER,
  SYNTHETIC_PILOT,
  SYNTHETIC_PORTFOLIO,
  SYNTHETIC_SLOW_WEEK,
  getLocalExplainer,
} from "../lib/mockData";
import type {
  ConsentItem,
  LanguageCode,
  LoanItem,
  OfferItem,
  PilotSimResult,
  PortfolioMetrics,
  UserRole,
} from "../lib/types";

type TabId = "home" | "soundbox" | "slowWeek" | "privacy" | "ops" | "lender";

export function App() {
  const { t, i18n } = useTranslation();
  const [role, setRole] = useState<UserRole>("merchant");
  const [tab, setTab] = useState<TabId>("home");
  const [language, setLanguage] = useState<LanguageCode>("en");

  const [offer, setOffer] = useState<OfferItem | null>(SYNTHETIC_OFFER);
  const [loans, setLoans] = useState<LoanItem[]>(SYNTHETIC_LOANS);
  const [consents, setConsents] = useState<ConsentItem[]>(SYNTHETIC_CONSENTS);
  const [erased, setErased] = useState(false);
  const [holidayOffered, setHolidayOffered] = useState(true);
  const [portfolio, setPortfolio] = useState<PortfolioMetrics>(SYNTHETIC_PORTFOLIO);
  const [killSwitchPending, setKillSwitchPending] = useState(false);
  const [pendingKillTarget, setPendingKillTarget] = useState(false);
  const [pilot, setPilot] = useState<PilotSimResult>(SYNTHETIC_PILOT);

  const handleLanguageChange = (lang: LanguageCode) => {
    setLanguage(lang);
    void i18n.changeLanguage(lang);
    document.documentElement.lang = lang;
  };

  const handleRoleChange = (nextRole: UserRole) => {
    setRole(nextRole);
    if (nextRole === "ops") setTab("ops");
    else if (nextRole === "lender") setTab("lender");
    else setTab("home");
  };

  const handleAcceptOffer = () => {
    if (!offer) return;
    setOffer({ ...offer, status: "ACCEPTED" });
    const newLoan: LoanItem = {
      id: `loan-syn-${Date.now()}`,
      lender_loan_ref: "MOCK-LN-NEW01",
      principal_paise: offer.principal_paise,
      outstanding_principal_paise: offer.principal_paise,
      accrued_interest_paise: 0,
      apr_bps: offer.apr_bps,
      state: "COOLING_OFF",
      repay_pct_bps: offer.repay_pct_bps,
      daily_cap_paise: offer.daily_cap_paise,
      pause_threshold_paise: offer.pause_threshold_paise,
      base_tenor_days: offer.base_tenor_days,
      max_tenor_days: offer.max_tenor_days,
      extension_days_used: 0,
      callback_required: false,
      cooling_off_ends_at: new Date(Date.now() + 86_400_000).toISOString(),
    };
    setLoans((prev) => [newLoan, ...prev]);
  };

  const handleDeclineOffer = () => {
    if (!offer) return;
    setOffer({ ...offer, status: "DECLINED" });
  };

  const handleCancelLoan = (loanId: string) => {
    setLoans((prev) =>
      prev.map((ln) => (ln.id === loanId ? { ...ln, state: "CANCELLED" } : ln))
    );
  };

  const handleAcceptHoliday = () => {
    setHolidayOffered(false);
    setLoans((prev) =>
      prev.map((ln, idx) => (idx === 0 && ln.state === "REPAYING" ? { ...ln, state: "PAUSED" } : ln))
    );
  };

  const handleToggleConsent = (consentId: string) => {
    setConsents((prev) =>
      prev.map((c) =>
        c.id === consentId
          ? { ...c, revoked_at: c.revoked_at ? null : new Date().toISOString() }
          : c
      )
    );
  };

  const handleExportPrivacy = () => {
    const payload = JSON.stringify({ merchant_id: "syn-m-00001", consents }, null, 2);
    const blob = new Blob([payload], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "flex-line-synthetic-privacy-export.json";
    a.click();
    URL.revokeObjectURL(url);
  };

  const handleErasePrivacy = () => {
    setErased(true);
    const now = new Date().toISOString();
    setConsents((prev) => prev.map((c) => ({ ...c, revoked_at: c.revoked_at ?? now })));
  };

  const handleRequestKillSwitch = (enable: boolean) => {
    setPendingKillTarget(enable);
    setKillSwitchPending(true);
  };

  const handleApproveKillSwitch = () => {
    setPortfolio((prev) => ({ ...prev, ai_kill_switch_active: pendingKillTarget }));
    setKillSwitchPending(false);
  };

  const handleRunPilot = () => {
    setPilot((prev) => ({
      ...prev,
      weeks: 8,
    }));
  };

  const visibleTabs: { id: TabId; label: string }[] =
    role === "merchant"
      ? [
          { id: "home", label: t("tabs.home") },
          { id: "soundbox", label: t("tabs.soundbox") },
          { id: "slowWeek", label: t("tabs.slowWeek") },
          { id: "privacy", label: t("tabs.privacy") },
        ]
      : role === "ops"
        ? [
            { id: "ops", label: t("tabs.ops") },
            { id: "slowWeek", label: t("tabs.slowWeek") },
          ]
        : [{ id: "lender", label: t("tabs.lender") }];

  return (
    <div className="min-h-screen bg-bg text-text">
      <header className="border-b border-border bg-surface">
        <div className="mx-auto flex max-w-5xl flex-wrap items-center justify-between gap-3 px-4 py-3">
          <div className="flex items-center gap-2">
            <ShieldCheck className="h-6 w-6 text-primary" strokeWidth={1.75} aria-hidden="true" />
            <span className="text-lg font-bold text-primary">{t("appName")}</span>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <select
              aria-label="Demo role"
              value={role}
              onChange={(e) => handleRoleChange(e.target.value as UserRole)}
              className="min-h-[48px] rounded-sm border border-border bg-surface px-3 text-sm font-medium text-text"
            >
              <option value="merchant">{t("roles.merchant")}</option>
              <option value="ops">{t("roles.ops")}</option>
              <option value="lender">{t("roles.lender")}</option>
            </select>

            <select
              aria-label={t("languageLabel")}
              value={language}
              onChange={(e) => handleLanguageChange(e.target.value as LanguageCode)}
              className="min-h-[48px] rounded-sm border border-border bg-surface px-3 text-sm text-text"
            >
              <option value="en">English</option>
              <option value="hi">हिन्दी</option>
              <option value="kn">ಕನ್ನಡ</option>
            </select>
          </div>
        </div>

        <nav
          aria-label="Primary navigation"
          className="mx-auto flex max-w-5xl gap-2 overflow-x-auto px-4 pb-3"
        >
          {visibleTabs.map((item) => (
            <button
              key={item.id}
              type="button"
              onClick={() => setTab(item.id)}
              className={`min-h-[48px] shrink-0 rounded-sm px-4 text-sm font-semibold ${
                tab === item.id
                  ? "bg-primary text-on-primary"
                  : "border border-border bg-surface text-text hover:bg-surface-2"
              }`}
            >
              {item.label}
            </button>
          ))}
        </nav>
      </header>

      <main className="mx-auto max-w-5xl space-y-6 px-4 py-6">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h1 className="text-xl font-bold text-text">{t("merchant.greeting")}</h1>
          <span className="rounded-sm bg-surface-2 px-3 py-1 text-xs font-medium text-text-muted">
            {t("syntheticNotice")}
          </span>
        </div>

        {tab === "home" && (
          <MerchantHomeView
            forecast={SYNTHETIC_FORECAST}
            offer={offer}
            loans={loans}
            explainer={getLocalExplainer(language)}
            holidayOffered={holidayOffered}
            onAcceptOffer={handleAcceptOffer}
            onDeclineOffer={handleDeclineOffer}
            onCancelLoan={handleCancelLoan}
            onAcceptHoliday={handleAcceptHoliday}
            onOpenSoundbox={() => setTab("soundbox")}
          />
        )}

        <Suspense fallback={<div className="p-6 text-sm text-text-muted">Loading...</div>}>
          {tab === "soundbox" && (
            <SoundboxView
              explainer={getLocalExplainer(language)}
              language={language}
              onLanguageChange={handleLanguageChange}
            />
          )}

          {tab === "slowWeek" && <SlowWeekView data={SYNTHETIC_SLOW_WEEK} />}

          {tab === "privacy" && (
            <PrivacyView
              consents={consents}
              erased={erased}
              onToggleConsent={handleToggleConsent}
              onExport={handleExportPrivacy}
              onErase={handleErasePrivacy}
            />
          )}

          {tab === "ops" && (
            <OpsConsoleView
              portfolio={portfolio}
              decisions={SYNTHETIC_DECISIONS}
              pilot={pilot}
              killSwitchPending={killSwitchPending}
              onRequestKillSwitch={handleRequestKillSwitch}
              onApproveKillSwitch={handleApproveKillSwitch}
              onRunPilot={handleRunPilot}
            />
          )}

          {tab === "lender" && <LenderView loans={loans} />}
        </Suspense>
      </main>
    </div>
  );
}

import { useState } from "react";
import { Square, Volume2 } from "lucide-react";
import { useTranslation } from "react-i18next";
import type { ExplainerResponse, LanguageCode } from "../../lib/types";

interface SoundboxViewProps {
  explainer: ExplainerResponse;
  language: LanguageCode;
  onLanguageChange: (lang: LanguageCode) => void;
}

const SPEECH_LANG_MAP: Record<LanguageCode, string> = {
  en: "en-IN",
  hi: "hi-IN",
  kn: "kn-IN",
};

export function SoundboxView({ explainer, language, onLanguageChange }: SoundboxViewProps) {
  const { t } = useTranslation();
  const [speaking, setSpeaking] = useState(false);

  const handlePlay = () => {
    if (typeof window === "undefined" || !("speechSynthesis" in window)) {
      setSpeaking(true);
      setTimeout(() => setSpeaking(false), 3000);
      return;
    }
    window.speechSynthesis.cancel();
    const utterance = new SpeechSynthesisUtterance(explainer.voice_script);
    utterance.lang = SPEECH_LANG_MAP[language];
    utterance.rate = 0.95;
    utterance.onend = () => setSpeaking(false);
    utterance.onerror = () => setSpeaking(false);
    setSpeaking(true);
    window.speechSynthesis.speak(utterance);
  };

  const handleStop = () => {
    if (typeof window !== "undefined" && "speechSynthesis" in window) {
      window.speechSynthesis.cancel();
    }
    setSpeaking(false);
  };

  return (
    <section className="rounded-md border border-border bg-surface p-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold text-text">{t("soundbox.title")}</h2>
          <p className="mt-1 text-sm text-text-muted">{t("soundbox.subtitle")}</p>
        </div>
        <div className="flex gap-2" role="group" aria-label={t("languageLabel")}>
          {(["en", "hi", "kn"] as LanguageCode[]).map((code) => (
            <button
              key={code}
              type="button"
              onClick={() => onLanguageChange(code)}
              className={`min-h-[48px] rounded-sm border px-3 text-sm font-semibold ${
                language === code
                  ? "border-primary bg-primary text-on-primary"
                  : "border-border bg-surface text-text hover:bg-surface-2"
              }`}
            >
              {code === "en" ? "English" : code === "hi" ? "हिन्दी" : "ಕನ್ನಡ"}
            </button>
          ))}
        </div>
      </div>

      {/* Soundbox visual device */}
      <div className="mt-6 flex flex-col items-center rounded-lg border border-border bg-surface-2 p-6 text-center">
        <div className="flex h-20 w-20 items-center justify-center rounded-full bg-primary text-on-primary">
          <Volume2 className="h-10 w-10" strokeWidth={1.75} aria-hidden="true" />
        </div>

        {/* Waveform bars */}
        <div className="mt-4 flex h-8 items-center gap-1.5" aria-hidden="true">
          {[14, 24, 30, 18, 28, 20, 12].map((h, i) => (
            <span
              key={i}
              className="w-1.5 rounded-full bg-accent transition-all"
              style={{ height: speaking ? `${h}px` : "8px" }}
            />
          ))}
        </div>

        <p className="mt-4 max-w-xl text-base font-medium text-text">{explainer.voice_script}</p>
        <p className="mt-2 text-xs text-text-muted">{explainer.ai_disclosure}</p>

        <div className="mt-5 flex gap-3">
          {!speaking ? (
            <button
              type="button"
              onClick={handlePlay}
              className="inline-flex min-h-[48px] items-center gap-2 rounded-sm bg-primary px-6 py-2 text-sm font-semibold text-on-primary hover:bg-primary-hover"
            >
              <Volume2 className="h-5 w-5" strokeWidth={1.75} aria-hidden="true" />
              {t("soundbox.play")}
            </button>
          ) : (
            <button
              type="button"
              onClick={handleStop}
              className="inline-flex min-h-[48px] items-center gap-2 rounded-sm border border-danger bg-danger-bg px-6 py-2 text-sm font-semibold text-danger"
            >
              <Square className="h-5 w-5" strokeWidth={1.75} aria-hidden="true" />
              {t("soundbox.stop")} ({t("soundbox.speaking")})
            </button>
          )}
        </div>
      </div>
    </section>
  );
}

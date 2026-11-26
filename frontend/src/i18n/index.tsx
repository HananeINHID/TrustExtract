import { createContext, useContext, useState, type ReactNode } from "react";
import { en } from "./en";
import { fr } from "./fr";
import type { TranslationKey } from "./en";

export type Locale = "en" | "fr";

const translations: Record<Locale, TranslationKey> = { en, fr };

interface I18nContextValue {
  locale: Locale;
  t: TranslationKey;
  setLocale: (l: Locale) => void;
}

const I18nContext = createContext<I18nContextValue | null>(null);

export function I18nProvider({ children }: { children: ReactNode }) {
  const [locale, setLocale] = useState<Locale>(() => {
    const saved = localStorage.getItem("te_locale");
    return saved === "fr" ? "fr" : "en";
  });

  const handleSet = (l: Locale) => {
    setLocale(l);
    localStorage.setItem("te_locale", l);
  };

  return (
    <I18nContext.Provider value={{ locale, t: translations[locale], setLocale: handleSet }}>
      {children}
    </I18nContext.Provider>
  );
}

export function useI18n(): I18nContextValue {
  const ctx = useContext(I18nContext);
  if (!ctx) throw new Error("useI18n must be used inside I18nProvider");
  return ctx;
}

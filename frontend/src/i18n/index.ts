import i18n from "i18next";
import { initReactI18next } from "react-i18next";

import bnIN from "./bn-IN.json";
import enIN from "./en-IN.json";
import guIN from "./gu-IN.json";
import hiIN from "./hi-IN.json";
import mrIN from "./mr-IN.json";
import taIN from "./ta-IN.json";
import teIN from "./te-IN.json";

export const SUPPORTED_LOCALES = [
  "mr-IN",
  "hi-IN",
  "en-IN",
  "bn-IN",
  "te-IN",
  "ta-IN",
  "gu-IN",
] as const;
export type SupportedLocale = (typeof SUPPORTED_LOCALES)[number];
export const LOCALE_STORAGE_KEY = "jansetu.locale.v1";

export function isSupportedLocale(value: unknown): value is SupportedLocale {
  return typeof value === "string" && (SUPPORTED_LOCALES as readonly string[]).includes(value);
}

export function readStoredLocale(): SupportedLocale | null {
  try {
    const raw = window.localStorage.getItem(LOCALE_STORAGE_KEY);
    return isSupportedLocale(raw) ? raw : null;
  } catch {
    return null;
  }
}

export function persistLocalePreference(locale: SupportedLocale): void {
  try {
    window.localStorage.setItem(LOCALE_STORAGE_KEY, locale);
  } catch {
    // Ignore storage unavailability in restricted browser contexts.
  }
}

const envLocale = import.meta.env.VITE_DEFAULT_LOCALE;
const initialLocale: SupportedLocale =
  readStoredLocale() ?? (isSupportedLocale(envLocale) ? envLocale : "mr-IN");

void i18n.use(initReactI18next).init({
  resources: {
    "en-IN": { translation: enIN },
    "hi-IN": { translation: hiIN },
    "mr-IN": { translation: mrIN },
    "bn-IN": { translation: bnIN },
    "te-IN": { translation: teIN },
    "ta-IN": { translation: taIN },
    "gu-IN": { translation: guIN },
  },
  lng: initialLocale,
  fallbackLng: "en-IN",
  interpolation: {
    escapeValue: false,
  },
});

export default i18n;

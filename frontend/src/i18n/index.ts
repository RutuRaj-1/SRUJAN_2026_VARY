import i18n from "i18next";
import { initReactI18next } from "react-i18next";

import enIN from "./en-IN.json";
import hiIN from "./hi-IN.json";
import mrIN from "./mr-IN.json";

export const SUPPORTED_LOCALES = ["mr-IN", "hi-IN", "en-IN"] as const;
export type SupportedLocale = (typeof SUPPORTED_LOCALES)[number];

const defaultLocale = (import.meta.env.VITE_DEFAULT_LOCALE as SupportedLocale | undefined) ?? "mr-IN";

void i18n.use(initReactI18next).init({
  resources: {
    "en-IN": { translation: enIN },
    "hi-IN": { translation: hiIN },
    "mr-IN": { translation: mrIN },
  },
  lng: SUPPORTED_LOCALES.includes(defaultLocale) ? defaultLocale : "mr-IN",
  fallbackLng: "en-IN",
  interpolation: {
    escapeValue: false,
  },
});

export default i18n;

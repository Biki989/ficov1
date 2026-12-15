/** Minimal i18n for English + Assamese (Field/Farm interfaces). */
"use client";

import { createContext, useContext, useState } from "react";

type Dict = Record<string, string>;

const en: Dict = {
  home: "Home",
  visits: "Visits",
  map: "Map",
  survey: "Survey",
  sync: "Sync",
  profile: "Profile",
  my_farm: "My farm",
  my_ponds: "My ponds",
  record_harvest: "Record harvest",
  harvest_history: "Harvest history",
  stocking: "Stocking diary",
  feeding: "Feeding diary",
  weather: "Local weather",
  upcoming_visits: "Upcoming visits",
  help: "Help & support",
  weight_kg: "Weight (kg)",
  species: "Fish species",
  pond: "Pond / tank",
  purpose: "Purpose",
  save: "Save",
  saved_locally: "Saved on this phone",
  pending: "Waiting to send",
  synced: "Sent successfully",
  conflict: "Needs your attention",
  today: "Today",
  language: "Language",
  offline_notice: "You are offline — records are saved on this phone and sent later.",
};

const as_: Dict = {
  home: "ঘৰ",
  visits: "ভ্ৰমণ",
  map: "মানচিত্ৰ",
  survey: "সমীক্ষা",
  sync: "ছিংক",
  profile: "প্ৰফাইল",
  my_farm: "মোৰ খেতি",
  my_ponds: "মোৰ পুখুৰী",
  record_harvest: "মাছ ধৰা ৰেকৰ্ড কৰক",
  harvest_history: "মাছ ধৰাৰ ইতিহাস",
  stocking: "পোনা দিয়াৰ ডায়েৰী",
  feeding: "খাদ্য দিয়াৰ ডায়েৰী",
  weather: "স্থানীয় বতৰ",
  upcoming_visits: "আহিব লগা ভ্ৰমণ",
  help: "সহায়",
  weight_kg: "ওজন (কেজি)",
  species: "মাছৰ প্ৰজাতি",
  pond: "পুখুৰী / টেংক",
  purpose: "উদ্দেশ্য",
  save: "সংৰক্ষণ",
  saved_locally: "এই ফোনত সংৰক্ষিত",
  pending: "পঠিয়াবলৈ বাকী",
  synced: "সফলতাৰে পঠিয়াই দিয়া হৈছে",
  conflict: "আপোনাৰ মনোযোগ প্ৰয়োজন",
  today: "আজি",
  language: "ভাষা",
  offline_notice: "আপুনি অফলাইন — ৰেকৰ্ড এই ফোনত সংৰক্ষিত হৈ পিছত পঠিয়াই দিয়া হ'ব।",
};

export const LOCALES = { en, as: as_ };
export type Locale = keyof typeof LOCALES;

const I18nContext = createContext<{
  locale: Locale;
  setLocale: (l: Locale) => void;
  t: (key: keyof typeof en) => string;
}>({ locale: "en", setLocale: () => {}, t: (k) => en[k] || String(k) });

export function I18nProvider({ children }: { children: React.ReactNode }) {
  const [locale, setLocale] = useState<Locale>("en");
  const t = (key: keyof typeof en) => LOCALES[locale][key] ?? en[key] ?? String(key);
  return (
    <I18nContext.Provider value={{ locale, setLocale, t }}>
      {children}
    </I18nContext.Provider>
  );
}

export const useI18n = () => useContext(I18nContext);

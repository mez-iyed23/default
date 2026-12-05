import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";

import { LANGUES, MESSAGES } from "./messages";

/**
 * I18nProvider — langue d'affichage et direction du document.
 *
 * Le changement de langue se fait sans rechargement : `dir` et `lang` sont
 * posés sur `<html>`, tout le reste passe par des propriétés logiques CSS.
 * La langue est mémorisée dans `localStorage` (`p4.lang`).
 */

const LANG_STORAGE_KEY = "p4.lang";
const LANGUE_PAR_DEFAUT = "fr";

const I18nContext = createContext(null);

function langueInitiale() {
  try {
    const memorisee = window.localStorage.getItem(LANG_STORAGE_KEY);
    if (memorisee && MESSAGES[memorisee]) return memorisee;
  } catch {
    /* stockage indisponible : langue par défaut. */
  }
  return LANGUE_PAR_DEFAUT;
}

function directionPour(lang) {
  return LANGUES.find((langue) => langue.code === lang)?.dir ?? "ltr";
}

export function I18nProvider({ children }) {
  const [lang, setLangState] = useState(langueInitiale);
  const dir = directionPour(lang);

  useEffect(() => {
    const racine = document.documentElement;
    racine.lang = lang;
    racine.dir = dir;
  }, [lang, dir]);

  const setLang = useCallback((code) => {
    if (!MESSAGES[code]) return false;
    setLangState(code);
    try {
      window.localStorage.setItem(LANG_STORAGE_KEY, code);
    } catch {
      /* la langue reste en mémoire. */
    }
    return true;
  }, []);

  const t = useCallback(
    (cle, valeurs) => {
      const modele = MESSAGES[lang]?.[cle] ?? MESSAGES[LANGUE_PAR_DEFAUT][cle] ?? cle;
      if (!valeurs) return modele;
      return Object.entries(valeurs).reduce(
        (texte, [nom, valeur]) => texte.replace(`{${nom}}`, String(valeur)),
        modele,
      );
    },
    [lang],
  );

  const valeur = useMemo(
    () => ({ lang, dir, setLang, t, langues: LANGUES }),
    [lang, dir, setLang, t],
  );

  return <I18nContext.Provider value={valeur}>{children}</I18nContext.Provider>;
}

export function useI18n() {
  const contexte = useContext(I18nContext);
  if (!contexte) {
    throw new Error("useI18n doit être utilisé à l'intérieur de <I18nProvider>.");
  }
  return contexte;
}

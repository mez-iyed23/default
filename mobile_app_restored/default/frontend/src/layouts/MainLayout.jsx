import { useCallback, useEffect, useMemo, useState } from "react";
import { Outlet, useLocation } from "react-router-dom";

import Modal from "../design_system/Modal";
import { useAuth } from "../context/AuthContext";
import { useI18n } from "../i18n/I18nProvider";
import Sidebar from "./Sidebar";
import TopBar from "./TopBar";
import UserProfileCard from "./UserProfileCard";
import { filArianePourChemin, navigationPourRole } from "./navigation";

const COLLAPSE_STORAGE_KEY = "p4.sidebarCollapsed";

function lireCollapsed() {
  try {
    return window.localStorage.getItem(COLLAPSE_STORAGE_KEY) === "1";
  } catch {
    return false;
  }
}

/**
 * MainLayout — coquille commune à tous les espaces : barre latérale générée
 * par rôle, barre supérieure (fil d'Ariane, langue, notifications, profil) et
 * contenu à largeur contrainte.
 */
export default function MainLayout() {
  const { activeRole } = useAuth();
  const { t } = useI18n();
  const location = useLocation();

  const [collapsed, setCollapsed] = useState(lireCollapsed);
  const [tiroirOuvert, setTiroirOuvert] = useState(false);
  const [profilOuvert, setProfilOuvert] = useState(false);

  const sections = useMemo(() => navigationPourRole(activeRole), [activeRole]);
  const fil = useMemo(() => filArianePourChemin(location.pathname), [location.pathname]);

  useEffect(() => {
    setTiroirOuvert(false);
    setProfilOuvert(false);
    window.scrollTo({ top: 0 });
  }, [location.pathname]);

  const basculerCollapsed = useCallback(() => {
    setCollapsed((valeur) => {
      const suivant = !valeur;
      try {
        window.localStorage.setItem(COLLAPSE_STORAGE_KEY, suivant ? "1" : "0");
      } catch {
        /* l'état reste en mémoire. */
      }
      return suivant;
    });
  }, []);

  const fermerTiroir = useCallback(() => setTiroirOuvert(false), []);

  return (
    <div className="flex min-h-dvh bg-canvas text-ink">
      <a
        href="#contenu"
        className="sr-only focus:not-sr-only focus:fixed focus:start-3 focus:top-3 focus:z-50 focus:rounded-control focus:bg-white focus:px-3 focus:py-2 focus:text-sm focus:font-medium focus:text-ink focus:shadow-overlay"
      >
        {t("shell.skip")}
      </a>

      <Sidebar
        sections={sections}
        collapsed={collapsed}
        onToggleCollapse={basculerCollapsed}
        mobileOpen={tiroirOuvert}
        onCloseMobile={fermerTiroir}
      />

      <div className="flex min-w-0 flex-1 flex-col">
        <TopBar
          fil={fil}
          onOpenMobile={() => setTiroirOuvert(true)}
          onOpenProfile={() => setProfilOuvert(true)}
        />

        <main
          id="contenu"
          aria-label={t("shell.main")}
          className="mx-auto w-full max-w-[1280px] flex-1 px-3 pt-5 pb-16 sm:px-6 lg:px-8"
        >
          <div key={location.pathname} className="route-transition">
            <Outlet />
          </div>
        </main>
      </div>

      <Modal
        open={profilOuvert}
        onClose={() => setProfilOuvert(false)}
        title={t("shell.profile.details")}
        size="sm"
      >
        <UserProfileCard />
      </Modal>
    </div>
  );
}

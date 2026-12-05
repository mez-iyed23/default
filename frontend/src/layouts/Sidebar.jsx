import { useEffect, useRef } from "react";
import { Link, NavLink } from "react-router-dom";
import { PanelLeftClose, PanelLeftOpen, X } from "lucide-react";

import UniversityLogo from "../components/ui/UniversityLogo";
import { useI18n } from "../i18n/I18nProvider";
import RoleSwitcher from "./RoleSwitcher";

function ListeNavigation({ sections, t, collapsed, onNavigate }) {
  return (
    <nav aria-label={t("shell.nav")} className="scrollbar-thin flex-1 overflow-y-auto px-3 py-4">
      {sections.map((section) => (
        <div key={section.id} className="mb-5 last:mb-0">
          {collapsed ? (
            <div className="mx-auto mb-2 h-px w-8 bg-white/15" aria-hidden="true" />
          ) : (
            <p className="px-3 pb-2 text-[11px] font-semibold uppercase tracking-wide text-brand-200/70">
              {t(`nav.section.${section.id}`)}
            </p>
          )}
          <ul className="stagger-children flex flex-col gap-0.5">
            {section.items.map((item) => {
              const Icone = item.icon;
              const libelle = t(`nav.${item.to}`);
              return (
                <li key={item.to}>
                  <NavLink
                    to={item.to}
                    end={item.end}
                    onClick={onNavigate}
                    title={collapsed ? libelle : undefined}
                    className={({ isActive }) =>
                      [
                        "group relative flex min-h-11 items-center gap-2.5 rounded-control px-3 py-2 text-sm transition-all lg:min-h-9",
                        collapsed ? "justify-center px-0" : "",
                        isActive
                          ? "bg-white/12 font-medium text-white before:absolute before:inset-y-1.5 before:start-0 before:w-0.5 before:rounded-pill before:bg-gold-400 before:content-['']"
                          : "text-brand-100/80 hover:translate-x-0.5 hover:bg-white/8 hover:text-white",
                      ].join(" ")
                    }
                  >
                    <Icone aria-hidden="true" className="size-4 shrink-0" />
                    {collapsed ? (
                      <span className="sr-only">{libelle}</span>
                    ) : (
                      <span className="min-w-0 truncate">{libelle}</span>
                    )}
                  </NavLink>
                </li>
              );
            })}
          </ul>
        </div>
      ))}
    </nav>
  );
}

function EnTete({ t, collapsed, onToggleCollapse, onCloseMobile, mobile }) {
  return (
    <div className="flex min-h-16 shrink-0 items-center gap-2.5 border-b border-white/10 px-3 py-2.5">
      <Link
        to="/"
        onClick={onCloseMobile}
        aria-label={t("app.home")}
        className="flex min-w-0 flex-1 items-center gap-2.5"
      >
        <UniversityLogo className="size-10 shrink-0" />
        {collapsed ? null : (
          <span className="min-w-0 leading-tight">
            <span className="block truncate text-sm font-bold tracking-tight text-white">
              PUI R2 Pédagogie
            </span>
            <span className="block truncate text-[11px] text-brand-200/75">
              Université Badji Mokhtar
            </span>
          </span>
        )}
      </Link>

      {mobile ? (
        <button
          type="button"
          aria-label={t("shell.menu.close")}
          onClick={onCloseMobile}
          className="inline-flex size-9 shrink-0 items-center justify-center rounded-control text-brand-100/80 press-scale hover:bg-white/10 hover:text-white focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-white"
        >
          <X aria-hidden="true" className="size-5" />
        </button>
      ) : (
        <button
          type="button"
          aria-label={collapsed ? t("shell.sidebar.expand") : t("shell.sidebar.collapse")}
          onClick={onToggleCollapse}
          className="inline-flex size-9 shrink-0 items-center justify-center rounded-control text-brand-100/80 press-scale hover:bg-white/10 hover:text-white focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-white"
        >
          {collapsed ? (
            <PanelLeftOpen aria-hidden="true" className="rtl-flip size-5" />
          ) : (
            <PanelLeftClose aria-hidden="true" className="rtl-flip size-5" />
          )}
        </button>
      )}
    </div>
  );
}

/**
 * Sidebar — navigation générée à partir du rôle actif.
 *
 * Bureau : colonne repliable. Mobile : tiroir hors écran avec voile, blocage du
 * défilement, fermeture par Échap et restitution du focus.
 */
export default function Sidebar({
  sections,
  collapsed = false,
  onToggleCollapse,
  mobileOpen = false,
  onCloseMobile,
}) {
  const { t } = useI18n();
  const tiroir = useRef(null);
  const focusInitial = useRef(null);

  useEffect(() => {
    if (!mobileOpen) return undefined;

    focusInitial.current = document.activeElement;
    const surTouche = (event) => {
      if (event.key === "Escape") onCloseMobile?.();
    };
    document.addEventListener("keydown", surTouche);

    const overflowInitial = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    tiroir.current?.querySelector("a, button")?.focus();

    return () => {
      document.removeEventListener("keydown", surTouche);
      document.body.style.overflow = overflowInitial;
      focusInitial.current?.focus?.();
    };
  }, [mobileOpen, onCloseMobile]);

  return (
    <>
      <aside
        className={[
          "shell-dark sticky top-0 hidden h-dvh shrink-0 flex-col print:hidden lg:flex",
          collapsed ? "w-16" : "w-64",
        ].join(" ")}
      >
        <EnTete t={t} collapsed={collapsed} onToggleCollapse={onToggleCollapse} />
        <ListeNavigation sections={sections} t={t} collapsed={collapsed} />
        {collapsed ? null : (
          <div className="shrink-0 border-t border-white/10 p-3">
            <RoleSwitcher className="w-full" tone="dark" />
          </div>
        )}
      </aside>

      {mobileOpen ? (
        <div className="fixed inset-0 z-50 flex lg:hidden print:hidden">
          <div
            className="fixed inset-0 bg-slate-900/40 backdrop-blur-[2px]"
            onMouseDown={(event) => {
              if (event.target === event.currentTarget) onCloseMobile?.();
            }}
          />
          <div
            ref={tiroir}
            role="dialog"
            aria-modal="true"
            aria-label={t("shell.nav")}
            className="shell-dark relative z-10 flex h-full w-72 max-w-[85vw] flex-col shadow-overlay"
          >
            <EnTete t={t} collapsed={false} onCloseMobile={onCloseMobile} mobile />
            <ListeNavigation
              sections={sections}
              t={t}
              collapsed={false}
              onNavigate={onCloseMobile}
            />
            <div className="shrink-0 border-t border-white/10 p-3">
              <RoleSwitcher className="w-full" tone="dark" />
            </div>
          </div>
        </div>
      ) : null}
    </>
  );
}

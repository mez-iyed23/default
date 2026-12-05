import { useEffect, useRef } from "react";
import { Link, NavLink } from "react-router-dom";
import { GraduationCap, PanelLeftClose, PanelLeftOpen, X } from "lucide-react";

import IconButton from "../design_system/IconButton";
import { useI18n } from "../i18n/I18nProvider";
import RoleSwitcher from "./RoleSwitcher";

function ListeNavigation({ sections, t, collapsed, onNavigate }) {
  return (
    <nav aria-label={t("shell.nav")} className="scrollbar-thin flex-1 overflow-y-auto px-3 py-4">
      {sections.map((section) => (
        <div key={section.id} className="mb-5 last:mb-0">
          {collapsed ? (
            <div className="mx-auto mb-2 h-px w-8 bg-hairline" aria-hidden="true" />
          ) : (
            <p className="px-3 pb-2 text-[11px] font-semibold uppercase tracking-wide text-muted">
              {t(`nav.section.${section.id}`)}
            </p>
          )}
          <ul className="flex flex-col gap-0.5">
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
                        "group flex min-h-11 items-center gap-2.5 rounded-control px-3 py-2 text-sm transition-colors lg:min-h-9",
                        collapsed ? "justify-center px-0" : "",
                        isActive
                          ? "bg-brand-50 font-medium text-brand-700"
                          : "text-muted hover:bg-canvas hover:text-ink",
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
    <div className="flex h-14 shrink-0 items-center gap-2 border-b border-hairline px-3">
      <Link
        to="/"
        onClick={onCloseMobile}
        aria-label={t("app.home")}
        className="flex min-w-0 flex-1 items-center gap-2"
      >
        <span className="grid size-9 shrink-0 place-items-center rounded-control bg-brand-600 text-white">
          <GraduationCap aria-hidden="true" className="size-5" />
        </span>
        {collapsed ? null : (
          <span className="truncate text-sm font-semibold tracking-tight text-ink">
            <span className="text-brand-600">PUI</span> · R2 Pédagogie
          </span>
        )}
      </Link>

      {mobile ? (
        <IconButton
          label={t("shell.menu.close")}
          variant="ghost"
          size="sm"
          onClick={onCloseMobile}
        >
          <X aria-hidden="true" className="size-5" />
        </IconButton>
      ) : (
        <IconButton
          label={collapsed ? t("shell.sidebar.expand") : t("shell.sidebar.collapse")}
          variant="ghost"
          size="sm"
          onClick={onToggleCollapse}
        >
          {collapsed ? (
            <PanelLeftOpen aria-hidden="true" className="rtl-flip size-5" />
          ) : (
            <PanelLeftClose aria-hidden="true" className="rtl-flip size-5" />
          )}
        </IconButton>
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
          "sticky top-0 hidden h-dvh shrink-0 flex-col border-e border-hairline bg-white print:hidden lg:flex",
          collapsed ? "w-16" : "w-64",
        ].join(" ")}
      >
        <EnTete t={t} collapsed={collapsed} onToggleCollapse={onToggleCollapse} />
        <ListeNavigation sections={sections} t={t} collapsed={collapsed} />
        {collapsed ? null : (
          <div className="shrink-0 border-t border-hairline p-3">
            <RoleSwitcher className="w-full" />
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
            className="relative z-10 flex h-full w-72 max-w-[85vw] flex-col border-e border-hairline bg-white shadow-overlay"
          >
            <EnTete t={t} collapsed={false} onCloseMobile={onCloseMobile} mobile />
            <ListeNavigation
              sections={sections}
              t={t}
              collapsed={false}
              onNavigate={onCloseMobile}
            />
            <div className="shrink-0 border-t border-hairline p-3">
              <RoleSwitcher className="w-full" />
            </div>
          </div>
        </div>
      ) : null}
    </>
  );
}

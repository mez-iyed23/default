import { Languages, LogOut, Menu, UserRound } from "lucide-react";

import Breadcrumbs from "../design_system/Breadcrumbs";
import Dropdown from "../design_system/Dropdown";
import IconButton from "../design_system/IconButton";
import { roleLabel, useAuth } from "../context/AuthContext";
import { useI18n } from "../i18n/I18nProvider";
import NotificationBell from "./NotificationBell";

function initiales(nom = "") {
  return nom
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((mot) => mot[0]?.toUpperCase() ?? "")
    .join("");
}

/**
 * TopBar — fil d'Ariane, langue, notifications et menu du profil.
 */
export default function TopBar({ fil, onOpenMobile, onOpenProfile }) {
  const { user, activeRole, logout } = useAuth();
  const { lang, setLang, t, langues } = useI18n();
  const nom = user?.full_name || t("shell.profile");

  const libellePage = fil.to && t(`nav.${fil.to}`) !== `nav.${fil.to}` ? t(`nav.${fil.to}`) : fil.label;
  const libelleSection =
    fil.sectionId && t(`nav.section.${fil.sectionId}`) !== `nav.section.${fil.sectionId}`
      ? t(`nav.section.${fil.sectionId}`)
      : fil.section;

  const elementsFil = [
    { label: t("shell.home"), to: "/" },
    { label: libelleSection },
    { label: libellePage },
  ];

  return (
    <header className="shell-dark sticky top-0 z-30 print:hidden">
      <div className="mx-auto flex h-14 w-full max-w-[1280px] items-center gap-2 px-3 sm:gap-3 sm:px-6 lg:px-8">
        <IconButton
          label={t("shell.menu.open")}
          variant="ghost"
          size="md"
          onClick={onOpenMobile}
          className="!text-brand-100/80 hover:!bg-white/10 hover:!text-white lg:hidden"
        >
          <Menu aria-hidden="true" className="size-5" />
        </IconButton>

        <Breadcrumbs
          items={elementsFil}
          ariaLabel={t("shell.breadcrumb")}
          tone="dark"
          className="hidden min-w-0 flex-1 sm:block"
        />

        <div className="ms-auto flex shrink-0 items-center gap-1.5 sm:gap-2">
          <Dropdown
            align="end"
            buttonClassName="min-h-11 sm:min-h-10 px-2 sm:px-3 !border-white/15 !bg-white/8 !text-white hover:!bg-white/15"
            items={langues.map((langue) => ({
              label: langue.label,
              icon: langue.code === lang ? "✓" : undefined,
              onSelect: () => setLang(langue.code),
            }))}
          >
            <span className="flex items-center gap-1.5">
              <Languages aria-hidden="true" className="size-4 text-brand-100/80" />
              <span className="hidden text-sm font-medium sm:inline">
                {langues.find((langue) => langue.code === lang)?.label}
              </span>
              <span className="sr-only">{t("shell.language")}</span>
            </span>
          </Dropdown>

          <NotificationBell tone="dark" />

          <Dropdown
            align="end"
            buttonClassName="min-h-11 sm:min-h-10 ps-2 pe-2 sm:pe-3 !border-white/15 !bg-white/8 !text-white hover:!bg-white/15"
            items={[
              {
                label: t("shell.profile.details"),
                icon: <UserRound className="size-4" />,
                onSelect: onOpenProfile,
              },
              { separator: true },
              {
                label: t("shell.logout"),
                icon: <LogOut className="size-4" />,
                danger: true,
                onSelect: logout,
              },
            ]}
          >
            <span className="flex min-w-0 items-center gap-2">
              {user?.photo_url ? (
                <img src={user.photo_url} alt="" className="size-7 rounded-pill object-cover" />
              ) : (
                <span className="grid size-7 shrink-0 place-items-center rounded-pill bg-brand-50 text-[11px] font-semibold text-brand-700">
                  {initiales(nom) || <UserRound aria-hidden="true" className="size-4" />}
                </span>
              )}
              <span className="hidden min-w-0 text-start sm:block">
                <span className="block max-w-[10rem] truncate text-sm font-medium text-white">
                  {nom}
                </span>
                <span className="block truncate text-[11px] text-brand-200/75">
                  {activeRole ? `${activeRole} · ${roleLabel(activeRole)}` : "—"}
                </span>
              </span>
              <span className="sr-only">{t("shell.profile.open")}</span>
            </span>
          </Dropdown>
        </div>
      </div>
    </header>
  );
}

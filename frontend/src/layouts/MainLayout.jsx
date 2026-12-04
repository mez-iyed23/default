import { useEffect, useState } from "react";
import { Outlet, useLocation } from "react-router-dom";

import Navbar from "./Navbar";
import MobileBottomNav from "./MobileBottomNav";
import UserProfileCard from "./UserProfileCard";

/**
 * MainLayout ? coquille commune ? tous les espaces.
 */
export default function MainLayout() {
  const [profilOuvert, setProfilOuvert] = useState(false);
  const location = useLocation();

  useEffect(() => {
    setProfilOuvert(false);
    window.scrollTo({ top: 0 });
  }, [location.pathname]);

  return (
    <div className="min-h-dvh bg-canvas text-ink">
      <Navbar
        onToggleProfile={() => setProfilOuvert((ouvert) => !ouvert)}
        profileOpen={profilOuvert}
      />
      {profilOuvert ? (
        <div id="profile-panel" className="mx-auto mt-3 w-full max-w-[1600px] px-3 lg:hidden sm:px-6">
          <UserProfileCard onClose={() => setProfilOuvert(false)} />
        </div>
      ) : null}
      <main className="mx-auto w-full max-w-[1600px] px-3 pt-5 pb-24 sm:px-6 md:pb-16 lg:px-8">
        <Outlet />
      </main>
      <MobileBottomNav onProfile={() => setProfilOuvert((v) => !v)} />
    </div>
  );
}

import { useEffect, useState } from "react";
import { Outlet, useLocation } from "react-router-dom";

import Navbar from "./Navbar";
import UserProfileCard from "./UserProfileCard";

/**
 * MainLayout — coquille commune à tous les espaces.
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
      <main className="mx-auto w-full max-w-[1600px] px-3 pt-5 pb-16 sm:px-6 lg:px-8">
        <Outlet />
      </main>
    </div>
  );
}

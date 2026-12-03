import { useEffect, useState } from "react";
import { Outlet, useLocation } from "react-router-dom";

import Navbar from "./Navbar";
import Sidebar from "./Sidebar";

/**
 * MainLayout — coquille commune à tous les espaces.
 *
 * Mobile (360 px+) : barre supérieure + tiroir de navigation.
 * Desktop (>= 1024 px) : barre latérale fixe de 288 px.
 */
export default function MainLayout() {
  const [drawerOuvert, setDrawerOuvert] = useState(false);
  const location = useLocation();

  useEffect(() => {
    setDrawerOuvert(false);
    window.scrollTo({ top: 0 });
  }, [location.pathname]);

  return (
    <div className="min-h-dvh bg-slate-50 text-slate-900">
      <Sidebar mobileOpen={drawerOuvert} onClose={() => setDrawerOuvert(false)} />

      <div className="lg:pl-72">
        <Navbar onOpenSidebar={() => setDrawerOuvert(true)} />
        <main className="mx-auto w-full max-w-7xl px-3 pt-5 pb-16 sm:px-6 lg:px-8">
          <Outlet />
        </main>
      </div>
    </div>
  );
}

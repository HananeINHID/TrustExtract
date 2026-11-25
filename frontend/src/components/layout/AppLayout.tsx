import { Shield } from "lucide-react";
import { NavLink, Outlet } from "react-router-dom";

const links = [
  { to: "/", label: "Home" },
  { to: "/dashboard", label: "Dashboard" },
  { to: "/upload", label: "Upload" },
  { to: "/anonymization", label: "Anonymization" },
  { to: "/extraction", label: "Extraction" },
  { to: "/results", label: "Results" },
  { to: "/history", label: "History" },
  { to: "/settings", label: "Settings" },
];

export function AppLayout() {
  return (
    <div className="min-h-screen bg-paper text-midnight">
      <header className="border-b border-slateish/20 bg-midnight text-paper">
        <div className="mx-auto flex max-w-6xl items-center justify-between gap-6 px-6 py-4">
          <div className="flex items-center gap-3">
            <Shield className="h-6 w-6 text-privacy" />
            <div>
              <p className="text-sm font-semibold tracking-wide">TrustExtract</p>
              <p className="text-xs text-paper/70">Protect locally. Extract intelligently.</p>
            </div>
          </div>
          <nav className="flex flex-wrap gap-3 text-sm">
            {links.map((link) => (
              <NavLink
                key={link.to}
                to={link.to}
                className={({ isActive }) =>
                  `rounded-full px-3 py-1 ${isActive ? "bg-trust text-white" : "text-paper/80 hover:text-white"}`
                }
              >
                {link.label}
              </NavLink>
            ))}
          </nav>
        </div>
      </header>
      <main className="mx-auto max-w-6xl px-6 py-10">
        <Outlet />
      </main>
    </div>
  );
}

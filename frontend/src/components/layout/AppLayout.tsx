import { NavLink, Outlet, useNavigate } from "react-router-dom";
import { FilePlus, Clock, Settings, LayoutDashboard } from "lucide-react";
import { Logo } from "../branding/Logo";
import { useI18n } from "../../i18n/index";
import { usePipeline } from "../../contexts/PipelineContext";
import { Badge } from "../ui/Badge";

export function AppLayout() {
  const { t, locale, setLocale } = useI18n();
  const { state } = usePipeline();
  const navigate = useNavigate();

  const links = [
    { to: "/", label: t.nav.home, icon: <LayoutDashboard size={15} /> },
    { to: "/upload", label: t.nav.newCase, icon: <FilePlus size={15} /> },
    { to: "/history", label: t.nav.history, icon: <Clock size={15} /> },
    { to: "/settings", label: t.nav.settings, icon: <Settings size={15} /> },
  ];

  return (
    <div className="min-h-screen bg-[#FFFEF8] text-[#20201E]">
      {/* Top bar */}
      <header className="border-b border-[#E2DDD4] bg-[#20201E]">
        <div className="mx-auto flex max-w-7xl items-center justify-between gap-6 px-6 py-3">
          <button onClick={() => navigate("/")} className="focus-visible:outline-none">
            <Logo size={30} />
          </button>
          <nav className="flex items-center gap-1">
            {links.map((link) => (
              <NavLink
                key={link.to}
                to={link.to}
                end={link.to === "/"}
                className={({ isActive }) =>
                  `flex items-center gap-1.5 rounded px-3 py-1.5 text-sm font-interface transition-colors ${
                    isActive
                      ? "bg-[#842D42] text-[#FFFEF8]"
                      : "text-[#D8CDBD] hover:text-[#FFFEF8] hover:bg-white/5"
                  }`
                }
              >
                {link.icon}
                {link.label}
              </NavLink>
            ))}
          </nav>
          <div className="flex items-center gap-3">
            {state.mode === "mock" && (
              <Badge tone="demo">{t.demoMode}</Badge>
            )}
            <button
              onClick={() => setLocale(locale === "en" ? "fr" : "en")}
              className="font-mono text-xs tracking-widest text-[#D8CDBD] hover:text-white border border-[#D8CDBD]/30 rounded px-2 py-1 transition-colors"
            >
              {t.switchLang}
            </button>
          </div>
        </div>
      </header>

      {/* Page content */}
      <main>
        <Outlet />
      </main>
    </div>
  );
}

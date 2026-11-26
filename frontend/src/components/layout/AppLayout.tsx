import { useEffect } from "react";
import { NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import { FilePlus, Clock, Settings } from "lucide-react";
import { Logo } from "../branding/Logo";
import { useI18n } from "../../i18n/index";
import { usePipeline } from "../../contexts/PipelineContext";


/* ─── Workspace Navigation (functional pages) ─────────────── */
function WorkspaceNav() {
  const { t, locale, setLocale } = useI18n();
  const { state } = usePipeline();
  const navigate = useNavigate();

  const links = [
    { to: "/upload", label: t.nav.newCase, icon: <FilePlus size={14} /> },
    { to: "/history", label: t.nav.history, icon: <Clock size={14} /> },
    { to: "/settings", label: t.nav.settings, icon: <Settings size={14} /> },
  ];

  return (
    <header className="sticky top-0 z-50 border-b border-[#2E2C2A] bg-[#20201E]">
      <div className="mx-auto flex max-w-7xl items-center justify-between gap-6 px-6 py-3">
        <button onClick={() => navigate("/")} className="focus-visible:outline-none" aria-label="Go to homepage">
          <Logo size={28} variant="dark" />
        </button>

        <nav className="flex items-center gap-1">
          {links.map((link) => (
            <NavLink
              key={link.to}
              to={link.to}
              className={({ isActive }) =>
                `flex items-center gap-1.5 px-3 py-1.5 text-sm font-interface rounded transition-colors ${
                  isActive
                    ? "bg-[#842D42] text-[#F4F0E6]"
                    : "text-[#C3C9AA] hover:text-[#F4F0E6] hover:bg-white/5"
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
            <span className="hidden sm:inline font-mono text-[10px] tracking-widest text-[#C3C9AA]/60 uppercase border border-[#C3C9AA]/20 px-2 py-1 rounded-sm">
              Demo
            </span>
          )}
          <button
            onClick={() => setLocale(locale === "en" ? "fr" : "en")}
            aria-label="Switch language"
            className="font-mono text-xs tracking-widest text-[#C3C9AA] hover:text-[#F4F0E6] border border-[#C3C9AA]/30 rounded-sm px-2 py-1 transition-colors"
          >
            {t.switchLang}
          </button>
        </div>
      </div>

      {/* Pipeline stage indicator */}
      {state.stage !== "idle" && state.stage !== "complete" && (
        <div className="bg-[#842D42]/10 border-b border-[#842D42]/20 px-6 py-1.5">
          <div className="mx-auto max-w-7xl flex items-center gap-3">
            <span className="w-1.5 h-1.5 rounded-full bg-[#842D42] pulse-dot" />
            <span className="font-mono text-[10px] tracking-widest text-[#C3C9AA] uppercase">
              {state.stage.replace(/_/g, " ")}
            </span>
            {state.session && (
              <span className="font-mono text-[10px] text-[#66645F] ml-auto">
                {state.session.documentId}
              </span>
            )}
          </div>
        </div>
      )}
    </header>
  );
}

/* ─── Landing Navigation (editorial, ivory) ───────────────── */
function LandingNav() {
  const { locale, setLocale, t } = useI18n();
  const navigate = useNavigate();

  const links = [
    { label: "Architecture", href: "#architecture" },
    { label: "Categories", href: "#categories" },
    { label: "Documents", href: "#documents" },
  ];

  return (
    <header className="sticky top-0 z-50 bg-[#F4F0E6] border-b border-[#D8CDBD]">
      <div className="mx-auto max-w-7xl px-6">
        {/* Top rule */}
        <div className="h-[2px] bg-[#20201E] mb-0" />
        <div className="flex items-center justify-between py-4">
          <button onClick={() => navigate("/")} className="focus-visible:outline-none" aria-label="Homepage">
            <Logo size={30} variant="light" />
          </button>

          <nav className="hidden md:flex items-center gap-6">
            {links.map((link, i) => (
              <a
                key={link.label}
                href={link.href}
                className="flex items-baseline gap-1.5 text-sm font-interface text-[#66645F] hover:text-[#20201E] transition-colors group"
              >
                <span className="font-mono text-[9px] tracking-widest text-[#842D42] group-hover:text-[#842D42]">
                  {String(i + 1).padStart(2, "0")}
                </span>
                {link.label}
              </a>
            ))}
          </nav>

          <div className="flex items-center gap-3">
            <button
              onClick={() => setLocale(locale === "en" ? "fr" : "en")}
              aria-label="Switch language"
              className="font-mono text-xs tracking-widest text-[#66645F] hover:text-[#20201E] transition-colors"
            >
              {t.switchLang}
            </button>
            <button
              onClick={() => navigate("/upload")}
              className="bg-[#842D42] text-[#F4F0E6] text-sm font-interface px-4 py-2 hover:bg-[#6E2537] transition-colors"
            >
              Open workspace →
            </button>
          </div>
        </div>
      </div>
    </header>
  );
}

/* ─── Root layout — switches nav based on route ───────────── */
export function AppLayout() {
  const location = useLocation();
  const isLanding = location.pathname === "/";

  useEffect(() => {
    window.scrollTo(0, 0);
  }, [location.pathname]);

  return (
    <div className="min-h-screen bg-[#FFFEF8] text-[#20201E]">
      {isLanding ? <LandingNav /> : <WorkspaceNav />}
      <main>
        <Outlet />
      </main>
    </div>
  );
}

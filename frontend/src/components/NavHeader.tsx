import { useEffect, useRef, useState } from "react";

export type CandidTab =
  | "landing"
  | "profile"
  | "ballot"
  | "maps"
  | "simulate"
  | "races"
  | "spending"
  | "representatives";

interface NavHeaderProps {
  activeTab: CandidTab;
  onNavigate: (tab: CandidTab) => void;
  zipCode: string | null;
  onChangeProfile: () => void;
}

export function NavHeader({ activeTab, onNavigate, zipCode, onChangeProfile }: NavHeaderProps) {
  const [menuOpen, setMenuOpen] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const menuRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    function handleClick(e: MouseEvent) {
      if (menuRef.current && !menuRef.current.contains(e.target as Node)) {
        setMenuOpen(false);
      }
    }
    if (menuOpen) document.addEventListener("mousedown", handleClick);
    return () => document.removeEventListener("mousedown", handleClick);
  }, [menuOpen]);

  useEffect(() => {
    setMobileOpen(false);
  }, [activeTab]);

  const hasProfile = !!zipCode;

  const navLinks: { tab: CandidTab; label: string }[] = [
    { tab: "landing", label: "Home" },
    { tab: hasProfile ? "ballot" : "profile", label: "Ballot" },
    { tab: "representatives", label: "Representatives" },
    { tab: "maps", label: "Map" },
    { tab: "simulate", label: "Simulate" },
    { tab: "races", label: "Races" },
    { tab: "spending", label: "Spending" },
  ];

  return (
    <header className="fixed top-0 inset-x-0 z-50 bg-white/90 backdrop-blur-md border-b border-zinc-200">
      <div className="max-w-6xl mx-auto flex items-center justify-between h-12 px-4 md:px-6">
        <button
          type="button"
          onClick={() => onNavigate("landing")}
          className="text-base font-black tracking-tight text-zinc-900 hover:text-zinc-600 transition-colors flex-shrink-0"
        >
          billcheck<span className="text-blue-500">.</span>
        </button>

        <nav className="hidden md:flex items-center gap-1">
          {navLinks.map((link) => {
            const isActive =
              link.label === "Ballot" ? activeTab === "ballot" || activeTab === "profile" : activeTab === link.tab;
            return (
              <button
                key={link.label}
                type="button"
                onClick={() => onNavigate(link.tab)}
                className={`px-3 py-1.5 rounded-lg text-sm font-medium transition-colors ${
                  isActive ? "bg-zinc-100 text-zinc-900" : "text-zinc-500 hover:text-zinc-900 hover:bg-zinc-50"
                }`}
              >
                {link.label}
              </button>
            );
          })}
        </nav>

        <div className="hidden md:flex items-center gap-2">
          {hasProfile && (
            <div className="relative" ref={menuRef}>
              <button
                type="button"
                onClick={() => setMenuOpen(!menuOpen)}
                className="flex items-center gap-2 pl-3 pr-2 py-1 rounded-full border border-zinc-200 hover:border-zinc-400 bg-white text-sm transition-colors"
              >
                <svg className="w-3.5 h-3.5 text-zinc-400" fill="none" stroke="currentColor" strokeWidth={2} viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" d="M17.657 16.657L13.414 20.9a1.998 1.998 0 01-2.827 0l-4.244-4.243a8 8 0 1111.314 0z" />
                  <path strokeLinecap="round" strokeLinejoin="round" d="M15 11a3 3 0 11-6 0 3 3 0 016 0z" />
                </svg>
                <span className="text-zinc-700 font-medium">{zipCode}</span>
                <svg
                  className={`w-3 h-3 text-zinc-400 transition-transform ${menuOpen ? "rotate-180" : ""}`}
                  fill="none"
                  stroke="currentColor"
                  strokeWidth={2}
                  viewBox="0 0 24 24"
                >
                  <path strokeLinecap="round" strokeLinejoin="round" d="M19 9l-7 7-7-7" />
                </svg>
              </button>

              {menuOpen && (
                <div className="absolute right-0 top-10 w-52 bg-white rounded-xl border border-zinc-200 shadow-xl py-1.5 z-50">
                  <button
                    type="button"
                    onClick={() => {
                      setMenuOpen(false);
                      onChangeProfile();
                    }}
                    className="w-full flex items-center gap-2.5 px-4 py-2.5 text-sm text-zinc-700 hover:bg-zinc-50 transition-colors text-left"
                  >
                    Edit profile
                  </button>
                </div>
              )}
            </div>
          )}

          {!hasProfile && (
            <button
              type="button"
              onClick={() => onNavigate("profile")}
              className="px-4 py-1.5 rounded-full text-sm font-semibold bg-zinc-900 text-white hover:bg-zinc-800 transition-colors"
            >
              Get started
            </button>
          )}
        </div>

        <button
          type="button"
          onClick={() => setMobileOpen(!mobileOpen)}
          className="md:hidden w-8 h-8 flex items-center justify-center rounded-lg hover:bg-zinc-100 transition-colors"
          aria-label="Menu"
        >
          {mobileOpen ? (
            <svg className="w-5 h-5 text-zinc-700" fill="none" stroke="currentColor" strokeWidth={2} viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" d="M6 18L18 6M6 6l12 12" />
            </svg>
          ) : (
            <svg className="w-5 h-5 text-zinc-700" fill="none" stroke="currentColor" strokeWidth={2} viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" d="M4 6h16M4 12h16M4 18h16" />
            </svg>
          )}
        </button>
      </div>

      {mobileOpen && (
        <div className="md:hidden border-t border-zinc-100 bg-white px-4 pb-4 pt-2">
          <nav className="flex flex-col gap-1">
            {navLinks.map((link) => {
              const isActive =
                link.label === "Ballot" ? activeTab === "ballot" || activeTab === "profile" : activeTab === link.tab;
              return (
                <button
                  key={link.label}
                  type="button"
                  onClick={() => onNavigate(link.tab)}
                  className={`px-3 py-2.5 rounded-lg text-sm font-medium transition-colors text-left ${
                    isActive ? "bg-zinc-100 text-zinc-900" : "text-zinc-600 hover:bg-zinc-50"
                  }`}
                >
                  {link.label}
                </button>
              );
            })}
          </nav>
        </div>
      )}
    </header>
  );
}

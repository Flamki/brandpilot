import { useEffect, useState } from "react";
import { User } from "lucide-react";
import { motion } from "framer-motion";

type NavTarget = "overview" | "strategy" | "channels" | "timeline" | "insights";

type NavbarProps = {
  onOpen: (target: NavTarget) => void;
};

const navItems: Array<{ label: string; target: NavTarget }> = [
  { label: "Overview", target: "overview" },
  { label: "Connectors", target: "channels" },
  { label: "Action plan", target: "timeline" },
  { label: "Live feed", target: "insights" },
];

const sectionByTarget: Record<NavTarget, string> = {
  overview: "lp-overview",
  strategy: "lp-overview",
  channels: "lp-connectors",
  timeline: "lp-action-plan",
  insights: "lp-live-feed",
};

export function Navbar({ onOpen }: NavbarProps) {
  const [isScrolled, setIsScrolled] = useState(false);

  useEffect(() => {
    const onScroll = () => setIsScrolled(window.scrollY > 18);
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  const scrollToTarget = (target: NavTarget) => {
    const id = sectionByTarget[target];
    const el = document.getElementById(id);
    if (!el) return;
    const top = el.getBoundingClientRect().top + window.scrollY - 96;
    window.scrollTo({ top, behavior: "smooth" });
  };

  return (
    <motion.nav
      initial={{ y: -20, opacity: 0 }}
      animate={{ y: 0, opacity: 1 }}
      transition={{ duration: 0.6, ease: [0.16, 1, 0.3, 1] }}
      className={`lxp-nav ${isScrolled ? "is-scrolled" : ""}`}
    >
      <button className="lxp-brand" type="button" onClick={() => scrollToTarget("overview")}>
        <span className="lxp-brand-mark">
          <span className="lxp-brand-core" />
        </span>
        <span className="lxp-brand-text">BrandPilot</span>
      </button>

      <div className="lxp-nav-links" role="navigation" aria-label="Landing navigation">
        {navItems.map((item) => (
          <button key={item.label} type="button" onClick={() => scrollToTarget(item.target)}>
            {item.label}
          </button>
        ))}
      </div>

      <button className="lxp-account" type="button" onClick={() => onOpen("overview")}>
        <User className="lxp-account-icon" size={14} />
        <span className="lxp-account-text">Launch App</span>
      </button>
    </motion.nav>
  );
}

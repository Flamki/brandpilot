import { motion, useScroll, useSpring } from "framer-motion";
import { ArrowRight } from "lucide-react";
import { Hero } from "./Hero";
import { Insights } from "./Insights";
import { Navbar } from "./Navbar";
import { PartnerLogos } from "./PartnerLogos";
import { Wallet } from "./Wallet";

type NavTarget = "overview" | "strategy" | "channels" | "timeline" | "insights";

type LandingExperienceProps = {
  onOpen: (target: NavTarget) => void;
  signals: number;
  runCount: number;
  runtimeLabel: string;
  connected: number;
  openTasks: number;
  brandName: string;
  digestHeadline: string;
  digestPriorities: string[];
};

export function LandingExperience({
  onOpen,
  signals,
  runCount,
  runtimeLabel,
  connected,
  openTasks,
  brandName,
  digestHeadline,
  digestPriorities,
}: LandingExperienceProps) {
  const { scrollYProgress } = useScroll();
  const scaleX = useSpring(scrollYProgress, { stiffness: 110, damping: 30, restDelta: 0.001 });

  return (
    <div className="lxp-root">
      <motion.div className="lxp-scroll-progress" style={{ scaleX }} />
      <div className="lxp-bg" aria-hidden="true" />
      <div className="lxp-noise" aria-hidden="true" />

      <Navbar onOpen={onOpen} />

      <main className="lxp-main">
        <div id="lp-overview" className="lxp-scroll-anchor">
          <Hero
            onOpen={onOpen}
            signals={signals}
            runtimeLabel={runtimeLabel}
            brandName={brandName}
            connected={connected}
          />
        </div>
        <div id="lp-connectors" className="lxp-scroll-anchor">
          <PartnerLogos />
        </div>
        <div id="lp-live-feed" className="lxp-scroll-anchor">
          <Insights
            connected={connected}
            runCount={runCount}
            openTasks={openTasks}
            digestHeadline={digestHeadline}
            onOpen={onOpen}
          />
        </div>
        <div id="lp-action-plan" className="lxp-scroll-anchor">
          <Wallet onOpen={onOpen} priorities={digestPriorities} />
        </div>
      </main>

      <footer className="lxp-footer">
        <div>
          <button type="button" onClick={() => onOpen("overview")}>Open Dashboard</button>
          <span>/</span>
          <button type="button" onClick={() => onOpen("channels")}>Connect Social Accounts</button>
        </div>
        <p>{brandName} on BrandPilot | Live market intelligence + action timeline</p>
        <button type="button" className="lxp-footer-cta" onClick={() => onOpen("overview")}>
          Start now
          <ArrowRight size={14} />
        </button>
      </footer>
    </div>
  );
}

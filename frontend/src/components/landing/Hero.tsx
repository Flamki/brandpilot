import { motion } from "framer-motion";
import { ChevronRight, ShieldCheck, Sparkles, Target, Zap } from "lucide-react";

type NavTarget = "overview" | "strategy" | "channels" | "timeline" | "insights";

type HeroProps = {
  onOpen: (target: NavTarget) => void;
  signals: number;
  runtimeLabel: string;
  brandName: string;
  connected: number;
};

type FloatingNodeProps = {
  name: string;
  value: string;
  x: string;
  y: string;
  delay: number;
  linePath?: string;
  Icon: typeof Target;
};

function FloatingNode({ name, value, x, y, delay, linePath, Icon }: FloatingNodeProps) {
  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      transition={{ delay, duration: 0.9 }}
      style={{ left: x, top: y }}
      className="lxp-floating-node"
    >
      {linePath ? (
        <svg className="lxp-node-line" aria-hidden="true">
          <motion.path
            d={linePath}
            fill="none"
            stroke="rgba(255,255,255,0.14)"
            strokeWidth="1"
            initial={{ pathLength: 0 }}
            animate={{ pathLength: 1 }}
            transition={{ delay: delay + 0.2, duration: 1.2 }}
          />
        </svg>
      ) : null}

      <span className="lxp-node-icon">
        <Icon size={16} />
      </span>
      <span className="lxp-node-copy">
        <strong>{name}</strong>
        <small>{value}</small>
      </span>
    </motion.div>
  );
}

export function Hero({ onOpen, signals, runtimeLabel, brandName, connected }: HeroProps) {
  return (
    <section className="lxp-hero">
      <motion.span
        className="lxp-hero-glow lxp-hero-glow-a"
        animate={{ x: [0, -16, 0], y: [0, 12, 0], opacity: [0.2, 0.33, 0.2] }}
        transition={{ duration: 12, repeat: Infinity, ease: "easeInOut" }}
      />
      <motion.span
        className="lxp-hero-glow lxp-hero-glow-b"
        animate={{ x: [0, 18, 0], y: [0, -10, 0], opacity: [0.14, 0.26, 0.14] }}
        transition={{ duration: 10, repeat: Infinity, ease: "easeInOut", delay: 1 }}
      />

      <FloatingNode name="Signals" value={`${signals} active`} Icon={Target} x="8%" y="26%" delay={0.3} linePath="M 0 0 C 45 0, 95 42, 150 42" />
      <FloatingNode name="Runtime" value={runtimeLabel} Icon={Zap} x="77%" y="30%" delay={0.4} linePath="M 0 0 C -45 0, -95 42, -150 42" />
      <FloatingNode name="Connected" value={`${connected} channels`} Icon={Sparkles} x="8%" y="66%" delay={0.5} linePath="M 0 0 C 45 0, 95 -42, 150 -42" />
      <FloatingNode name="Actions" value="Timeline-ready" Icon={ShieldCheck} x="78%" y="68%" delay={0.6} linePath="M 0 0 C -45 0, -95 -42, -150 -42" />

      <motion.div
        initial={{ opacity: 0, y: 14 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.65, ease: [0.16, 1, 0.3, 1] }}
        className="lxp-hero-content"
      >
        <button className="lxp-badge" type="button" onClick={() => onOpen("insights")}>
          <span className="lxp-badge-dot" />
          <span>Live execution mode: {runtimeLabel}</span>
          <ChevronRight size={14} />
        </button>

        <h1>
          {brandName || "Your brand"}
          <br />
          AI Growth Command Center
        </h1>
        <p>
          BrandPilot tracks competitors, social mentions, customer reviews, and opportunity signals, then converts them into an action timeline your team can execute fast.
        </p>

        <div className="lxp-hero-actions">
          <button className="lxp-btn lxp-btn-dark" type="button" onClick={() => onOpen("overview")}>
            Open Dashboard
            <ChevronRight size={14} />
          </button>
          <button className="lxp-btn lxp-btn-light" type="button" onClick={() => onOpen("strategy")}>
            Run AI Scan
          </button>
        </div>
      </motion.div>
    </section>
  );
}

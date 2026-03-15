import { useEffect, useMemo, useRef, useState } from "react";
import { useInView } from "framer-motion";

type NavTarget = "overview" | "strategy" | "channels" | "timeline" | "insights";

type InsightsProps = {
  connected: number;
  runCount: number;
  openTasks: number;
  digestHeadline: string;
  onOpen: (target: NavTarget) => void;
};

type WindowKey = "today" | "week" | "month";

type WindowConfig = {
  confidence: number;
  actionLift: number;
  responseLoop: string;
  mix: Array<{ key: string; label: string; value: number; tone: "t1" | "t2" | "t3" | "t4" }>;
};

const windowConfig: Record<WindowKey, WindowConfig> = {
  today: {
    confidence: 91.2,
    actionLift: 6,
    responseLoop: "2h",
    mix: [
      { key: "competitors", label: "Competitors", value: 68, tone: "t1" },
      { key: "mentions", label: "Mentions", value: 76, tone: "t2" },
      { key: "reviews", label: "Reviews", value: 63, tone: "t3" },
      { key: "opportunities", label: "Opportunities", value: 72, tone: "t4" },
    ],
  },
  week: {
    confidence: 94.6,
    actionLift: 18,
    responseLoop: "1d",
    mix: [
      { key: "competitors", label: "Competitors", value: 74, tone: "t1" },
      { key: "mentions", label: "Mentions", value: 82, tone: "t2" },
      { key: "reviews", label: "Reviews", value: 71, tone: "t3" },
      { key: "opportunities", label: "Opportunities", value: 79, tone: "t4" },
    ],
  },
  month: {
    confidence: 96.1,
    actionLift: 42,
    responseLoop: "3d",
    mix: [
      { key: "competitors", label: "Competitors", value: 79, tone: "t1" },
      { key: "mentions", label: "Mentions", value: 84, tone: "t2" },
      { key: "reviews", label: "Reviews", value: 76, tone: "t3" },
      { key: "opportunities", label: "Opportunities", value: 83, tone: "t4" },
    ],
  },
};

export function Insights({ connected, runCount, openTasks, digestHeadline, onOpen }: InsightsProps) {
  const [period, setPeriod] = useState<WindowKey>("today");
  const [animateBars, setAnimateBars] = useState(false);
  const [animatedConfidence, setAnimatedConfidence] = useState(0);
  const sectionRef = useRef<HTMLElement | null>(null);
  const isInView = useInView(sectionRef, { amount: 0.35 });

  const data = useMemo(() => windowConfig[period], [period]);
  const conciseHeadline = useMemo(() => {
    if (!digestHeadline.trim()) {
      return "Run AI scan to generate this week's decision summary.";
    }
    return digestHeadline.length > 170 ? `${digestHeadline.slice(0, 167).trim()}...` : digestHeadline;
  }, [digestHeadline]);

  const topSignal = useMemo(() => data.mix.reduce((best, row) => (row.value > best.value ? row : best), data.mix[0]), [data.mix]);

  useEffect(() => {
    setAnimateBars(false);
    const timeout = window.setTimeout(() => setAnimateBars(true), 90);
    return () => window.clearTimeout(timeout);
  }, [period]);

  useEffect(() => {
    if (!isInView) return;
    const target = data.confidence;
    const durationMs = 780;
    const start = performance.now();
    let frameId = 0;

    const tick = (now: number) => {
      const elapsed = now - start;
      const progress = Math.min(1, elapsed / durationMs);
      const eased = 1 - Math.pow(1 - progress, 3);
      setAnimatedConfidence(Number((target * eased).toFixed(1)));
      if (progress < 1) frameId = window.requestAnimationFrame(tick);
    };

    setAnimatedConfidence(0);
    frameId = window.requestAnimationFrame(tick);
    return () => window.cancelAnimationFrame(frameId);
  }, [period, isInView, data.confidence]);

  return (
    <section ref={sectionRef} className="lxp-insights ib-root">
      <div className="ib-ga" aria-hidden="true" />

      <div className="ib-top">
        <h2 className="ib-title">Insight Board</h2>
        <div className="ib-tabs" role="tablist" aria-label="Insight timeframe">
          <button type="button" className={`ib-tab ${period === "today" ? "on" : ""}`} onClick={() => setPeriod("today")}>Today</button>
          <button type="button" className={`ib-tab ${period === "week" ? "on" : ""}`} onClick={() => setPeriod("week")}>This week</button>
          <button type="button" className={`ib-tab ${period === "month" ? "on" : ""}`} onClick={() => setPeriod("month")}>This month</button>
        </div>
      </div>

      <div className="ib-grid">
        <article className="ib-left-card">
          <div className="ib-row">
            <div className="ib-badge"><span className="ib-dot" />Decision snapshot</div>
            <div className="ib-conf-badge">High confidence</div>
          </div>

          <div className="ib-number-wrap">
            <div className="ib-number-row">
              <div className="ib-number">{animatedConfidence.toFixed(1)}</div>
              <div className="ib-number-suffix">%</div>
            </div>
            <div className="ib-number-label">Confidence score</div>
          </div>

          <div className="ib-desc">{conciseHeadline}</div>

          <div className="ib-pills">
            <div className="ib-pill"><span className="ib-pill-dot p1" />{data.actionLift} priority moves</div>
            <div className="ib-pill"><span className="ib-pill-dot p2" />{topSignal.label} · {topSignal.value}% leading</div>
          </div>

          <div className="ib-buttons">
            <button className="ib-btn ib-btn-pri" type="button" onClick={() => onOpen("strategy")}>See strategy</button>
            <button className="ib-btn ib-btn-ghost" type="button" onClick={() => onOpen("timeline")}>Open timeline</button>
          </div>
        </article>

        <aside className="ib-right-col">
          <article className="ib-card">
            <div className="ib-card-label">Operational status</div>
            <div className="ib-stat-grid">
              <div className="ib-stat-cell"><div className="ib-stat-label">Connected</div><div className="ib-stat-val">{connected}</div></div>
              <div className="ib-stat-cell"><div className="ib-stat-label">Scans</div><div className="ib-stat-val em">{runCount}</div></div>
              <div className="ib-stat-cell"><div className="ib-stat-label">Actions</div><div className="ib-stat-val">{openTasks}</div></div>
              <div className="ib-stat-cell"><div className="ib-stat-label">Loop</div><div className="ib-stat-val">{data.responseLoop}</div></div>
            </div>
          </article>

          <article className="ib-card">
            <div className="ib-card-label">Signal mix</div>
            <div className="ib-bars">
              {data.mix.map((row) => (
                <div key={row.key} className="ib-bar-row">
                  <div className="ib-bar-meta">
                    <span className="ib-bar-name">{row.label}</span>
                    <span className="ib-bar-pct">{row.value}%</span>
                  </div>
                  <div className="ib-track">
                    <div className={`ib-fill ${row.tone}`} style={{ width: animateBars ? `${row.value}%` : "0%" }} />
                  </div>
                </div>
              ))}
            </div>
          </article>
        </aside>
      </div>
    </section>
  );
}

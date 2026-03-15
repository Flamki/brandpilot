import { AnimatePresence, motion } from "framer-motion";
import { useEffect, useMemo, useState } from "react";
import {
  ArrowRight,
  Check,
  CheckCircle2,
  Lock,
  Megaphone,
  Settings2,
  Shield,
  Sparkles,
  TrendingUp,
  Zap,
} from "lucide-react";

type NavTarget = "overview" | "strategy" | "channels" | "timeline" | "insights";

type WalletProps = {
  onOpen: (target: NavTarget) => void;
  priorities?: string[];
};

type BoardKey = "marketing" | "operations" | "growth";

type BoardTask = {
  id: string;
  title: string;
  owner: string;
  due: string;
  priority: "high" | "medium" | "low";
};

type BoardData = {
  label: string;
  blurb: string;
  icon: typeof Megaphone;
  tasks: BoardTask[];
};

const boardConfig: Record<BoardKey, BoardData> = {
  marketing: {
    label: "Marketing",
    blurb: "Content, reputation, and social proof actions",
    icon: Megaphone,
    tasks: [
      { id: "m1", title: "Publish trend-based Instagram reel", owner: "Ava", due: "Tue", priority: "high" },
      { id: "m2", title: "Reply to top 5 recent reviews", owner: "Noah", due: "Today", priority: "high" },
      { id: "m3", title: "Update competitor comparison post", owner: "Mia", due: "Thu", priority: "medium" },
    ],
  },
  operations: {
    label: "Operations",
    blurb: "Process, logistics, and team coordination actions",
    icon: Settings2,
    tasks: [
      { id: "o1", title: "Sync inventory data with POS system", owner: "Raj", due: "Mon", priority: "high" },
      { id: "o2", title: "Review vendor contracts for Q2", owner: "Priya", due: "Wed", priority: "medium" },
      { id: "o3", title: "Update SOP documentation", owner: "Sam", due: "Fri", priority: "low" },
    ],
  },
  growth: {
    label: "Growth",
    blurb: "Expansion, partnerships, and revenue signal actions",
    icon: TrendingUp,
    tasks: [
      { id: "g1", title: "Identify top 3 partnership opportunities in Mumbai", owner: "Ava", due: "Today", priority: "high" },
      { id: "g2", title: "Run A/B test on pricing page CTA", owner: "Noah", due: "Thu", priority: "high" },
      { id: "g3", title: "Analyse churn cohort from last quarter", owner: "Mia", due: "Fri", priority: "medium" },
    ],
  },
};

const fixedPriorities = [
  "Verify and update ARC landing page content to reflect accurate pricing and promotions",
  "Align landing page messaging with SMB hospitality needs in Mumbai",
  "Cross-check competitor Google landing page changes for actionable insights",
  "Implement manual price verification process within ARC offerings",
];

const sparklinePaths = [
  "M0 13 C25 13 35 5 60 8 C85 11 95 15 120 9 C145 3 165 7 200 5",
  "M0 9 C30 9 40 15 70 12 C100 9 110 3 140 6 C165 9 180 13 200 10",
  "M0 14 C30 14 45 6 70 9 C95 12 105 4 135 7 C158 9 175 13 200 11",
  "M0 7 C28 7 38 14 65 12 C92 10 105 3 132 6 C155 9 175 15 200 12",
];

const boardKeys: BoardKey[] = ["marketing", "operations", "growth"];

type LogItem = { time: string; msg: string };

function nowStamp() {
  return new Date().toLocaleTimeString("en-US", { hour12: false, hour: "2-digit", minute: "2-digit", second: "2-digit" });
}

export function Wallet({ onOpen }: WalletProps) {
  const [board, setBoard] = useState<BoardKey>("marketing");
  const [isDigestRunning, setIsDigestRunning] = useState(false);
  const [done, setDone] = useState<Set<string>>(new Set());
  const [timelineOpen, setTimelineOpen] = useState(false);
  const [windowMode, setWindowMode] = useState<"normal" | "minimized" | "maximized" | "closed">("normal");
  const [log, setLog] = useState<LogItem[]>([{ time: nowStamp(), msg: "BrandPilot ARC loaded - Live mode active" }]);

  const boardData = boardConfig[board];
  const tasks = boardData.tasks;
  const doneCount = tasks.filter((task) => done.has(task.id)).length;
  const completion = Math.round((doneCount / Math.max(tasks.length, 1)) * 100);
  const queue = useMemo(() => fixedPriorities, []);

  const addLog = (msg: string) => {
    setLog((prev) => [...prev.slice(-19), { time: nowStamp(), msg }]);
  };

  useEffect(() => {
    addLog(`Switched to ${boardData.label} board`);
    setDone(new Set());
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [board]);

  const runDigest = () => {
    if (isDigestRunning) return;
    setIsDigestRunning(true);
    addLog("Scanning market signals...");
    window.setTimeout(() => addLog("Analysing competitor moves..."), 650);
    window.setTimeout(() => addLog("Generating priority queue..."), 1300);
    window.setTimeout(() => {
      addLog("Digest ready");
      setIsDigestRunning(false);
    }, 2000);
  };

  const toggleTask = (id: string, title: string) => {
    setDone((prev) => {
      const next = new Set(prev);
      if (next.has(id)) {
        next.delete(id);
        addLog(`Reopened "${title}"`);
      } else {
        next.add(id);
        addLog(`Marked "${title}" complete`);
      }
      return next;
    });
  };

  const closeWindow = () => {
    setWindowMode("closed");
    addLog("Window closed");
  };

  const minimizeWindow = () => {
    setWindowMode((prev) => {
      const next = prev === "minimized" ? "normal" : "minimized";
      addLog(next === "minimized" ? "Window minimized" : "Window restored");
      return next;
    });
  };

  const maximizeWindow = () => {
    setWindowMode((prev) => {
      const next = prev === "maximized" ? "normal" : "maximized";
      addLog(next === "maximized" ? "Window maximized" : "Window restored");
      return next;
    });
  };

  const restoreWindow = () => {
    setWindowMode("normal");
    addLog("Window restored");
  };

  return (
    <section className={`lxp-wallet aw-root ${windowMode === "minimized" ? "is-minimized" : ""} ${windowMode === "maximized" ? "is-maximized" : ""} ${windowMode === "closed" ? "is-closed" : ""}`}>
      <span className="aw-grain" aria-hidden="true" />
      <span className="aw-amb aw-amb-a" aria-hidden="true" />
      <span className="aw-amb aw-amb-b" aria-hidden="true" />

      <div className="aw-chrome">
        <div className="aw-chrome-dots">
          <button className="aw-dot aw-dot-red" type="button" title="Close" aria-label="Close planner window" onClick={closeWindow} />
          <button className="aw-dot aw-dot-yellow" type="button" title="Minimize" aria-label="Minimize planner window" onClick={minimizeWindow} />
          <button className="aw-dot aw-dot-green" type="button" title="Maximize" aria-label="Maximize planner window" onClick={maximizeWindow} />
        </div>
        <div className="aw-chrome-title">BrandPilot - Action Planner & Weekly Digest</div>
        <div className="aw-live-chip"><i />Live</div>
      </div>

      {windowMode === "closed" ? (
        <div className="aw-closed-body">
          <p>Planner window is closed.</p>
          <button type="button" onClick={restoreWindow}>Reopen</button>
        </div>
      ) : null}

      <div className="aw-window-body">
        <header className="aw-header">
          <div>
            <h2>Action Planner and Weekly Digest</h2>
            <p>Pick a board, mark progress, and push your next moves into the timeline with one click.</p>
          </div>
          <button className="aw-open-timeline" type="button" onClick={() => onOpen("timeline")}>
            Open full timeline
            <ArrowRight size={14} />
          </button>
        </header>

        <div className="aw-summary-grid">
          <motion.article
            className="aw-summary-card"
            initial={{ opacity: 0, y: 8 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true, amount: 0.4 }}
            transition={{ duration: 0.2 }}
          >
            <span>Board completion</span>
            <strong>{doneCount}/{tasks.length}</strong>
            <p>Mark tasks done to keep team execution visible.</p>
          </motion.article>

          <motion.article
            className="aw-summary-card aw-summary-digest"
            initial={{ opacity: 0, y: 8 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true, amount: 0.4 }}
            transition={{ duration: 0.2, delay: 0.04 }}
          >
            <button className={`aw-digest-btn ${isDigestRunning ? "is-running" : ""}`} type="button" onClick={runDigest}>
              {isDigestRunning ? <CheckCircle2 size={16} /> : <Zap size={16} />}
              <span>{isDigestRunning ? "Digest ready" : "Run weekly digest"}</span>
            </button>
          </motion.article>

          <motion.article
            className="aw-summary-card aw-summary-guardrails"
            initial={{ opacity: 0, y: 8 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true, amount: 0.4 }}
            transition={{ duration: 0.2, delay: 0.08 }}
          >
            <div><Shield size={14} />Live market guardrails</div>
            <div><Lock size={14} />Safe action recommendations</div>
            <div><Sparkles size={14} />Owner + due date auto-plan</div>
          </motion.article>
        </div>

        <div className="aw-toolbar">
          <div className="aw-board-tabs" role="tablist" aria-label="Action boards">
            {boardKeys.map((key) => {
              const item = boardConfig[key];
              const Icon = item.icon;
              return (
                <button key={key} type="button" className={board === key ? "is-active" : ""} onClick={() => setBoard(key)}>
                  <Icon size={14} />
                  <span>{item.label}</span>
                </button>
              );
            })}
          </div>
          <div className="aw-toolbar-right">
            <span>{completion}% complete</span>
            <button type="button" onClick={() => setTimelineOpen((v) => !v)}>
              {timelineOpen ? "Hide timeline" : "Timeline"}
            </button>
          </div>
        </div>

        {timelineOpen ? (
          <div className="aw-timeline">
            {["Mon", "Tue", "Wed", "Thu", "Fri"].map((day, idx) => (
              <article key={day}>
                <small>{day}</small>
                <p>{idx === 0 ? "Review competitor offers" : idx === 1 ? "Push social reel + review replies" : "Track execution + optimize"}</p>
              </article>
            ))}
          </div>
        ) : null}

        <div className="aw-workspace">
          <section className="aw-pane">
            <div className="aw-pane-head">
              <div>
                <h3>{boardData.label}</h3>
                <p>{boardData.blurb}</p>
              </div>
              <div className="aw-pane-progress">
                <span>{completion}% complete</span>
                <i><b style={{ width: `${completion}%` }} /></i>
              </div>
            </div>

            <AnimatePresence mode="wait">
              <motion.div
                key={board}
                className="aw-task-list"
                initial={{ opacity: 0, y: 8 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -6 }}
                transition={{ duration: 0.2 }}
              >
                {tasks.map((task, index) => (
                  <motion.button
                    key={task.id}
                    type="button"
                    className={`aw-task ${done.has(task.id) ? "is-done" : ""}`}
                    onClick={() => toggleTask(task.id, task.title)}
                    initial={{ opacity: 0, y: 8 }}
                    animate={{ opacity: 1, y: 0 }}
                    transition={{ duration: 0.2, delay: index * 0.04 }}
                  >
                    <span className={`aw-task-check ${done.has(task.id) ? "is-done" : ""}`}>
                      {done.has(task.id) ? <Check size={13} /> : index + 1}
                    </span>

                    <span className="aw-task-main">
                      <strong>{task.title}</strong>
                      <span className="aw-task-meta">
                        <em>{task.owner}</em>
                        <em>due {task.due}</em>
                      </span>
                    </span>

                    <span className={`aw-task-priority ${task.priority}`}>{task.priority}</span>
                  </motion.button>
                ))}
              </motion.div>
            </AnimatePresence>
          </section>

          <aside className="aw-pane">
            <div className="aw-pane-head aw-pane-head-tight">
              <div>
                <h3>Priority Queue</h3>
                <p>Direct actions to push into execution timeline</p>
              </div>
            </div>

            <div className="aw-priority-list">
              {queue.map((item, index) => (
                <article key={`${item}-${index}`} className="aw-priority-item">
                  <small>Priority {index + 1}</small>
                  <p>{item}</p>
                  <div className="aw-priority-foot">
                    <span><i />Ready</span>
                    <svg viewBox="0 0 200 18" aria-hidden="true">
                      <path d={sparklinePaths[index % sparklinePaths.length]} />
                    </svg>
                  </div>
                </article>
              ))}
            </div>
          </aside>

          <aside className="aw-pane aw-pane-log">
            <div className="aw-pane-head aw-pane-head-tight">
              <div>
                <h3>Activity Log</h3>
                <p>Live execution notes</p>
              </div>
              <span className="aw-live-pill"><i />Live</span>
            </div>
            <div className="aw-log-body">
              {log.map((entry, idx) => (
                <div key={`${entry.time}-${idx}`} className="aw-log-item">
                  <span>{entry.time}</span>
                  <p>{entry.msg}</p>
                </div>
              ))}
            </div>
          </aside>
        </div>
      </div>
    </section>
  );
}

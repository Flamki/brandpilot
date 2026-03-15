import { AnimatePresence, motion } from "framer-motion";
import {
  Activity,
  AlertTriangle,
  Bolt,
  BellRing,
  ChevronDown,
  CheckCircle2,
  Compass,
  Globe,
  LayoutDashboard,
  Link2,
  Plus,
  RefreshCcw,
  Save,
  Search,
  Send,
  Settings2,
  Target,
  Timer,
  User,
  WifiOff,
} from "lucide-react";
import { FormEvent, useEffect, useMemo, useRef, useState } from "react";
import { api } from "./api/client";
import { LandingExperience } from "./components/landing/LandingExperience";
import {
  AgencyReport,
  AuthSessionResponse,
  AuthUser,
  DashboardPayload,
  DeliveryStatusResponse,
  IntegrationStatus,
  OnboardingConfig,
  RunSummary,
  SocialConnection,
  StrategyPlan,
  SystemStatus,
  TimelineItem,
  TimelinePatchRequest,
  TimelinePriority,
  TimelineStatus,
} from "./types/api";

type NavKey = "overview" | "company" | "channels" | "strategy" | "timeline" | "insights";
type NoticeTone = "info" | "success" | "warning" | "error";

type UiNotice = {
  id: string;
  tone: NoticeTone;
  title: string;
  detail: string;
  at: string;
  read: boolean;
};

type RunTone = "idle" | "running" | "queued" | "success" | "error";
type RunAgentState = "waiting" | "running" | "done";

type FormState = {
  business_name: string;
  brand_name: string;
  industry: string;
  location: string;
  company_description: string;
  website_url: string;
  target_audience: string;
  primary_goals: string;
  product_catalog: string;
  competitor_urls: string;
  tracking_keywords: string;
  notification_email: string;
  digest_frequency: string;
  timezone: string;
  planning_horizon_days: string;
  social_connections: SocialConnection[];
};

const navItems: Array<{ key: NavKey; label: string; icon: typeof LayoutDashboard }> = [
  { key: "overview", label: "Overview", icon: LayoutDashboard },
  { key: "company", label: "Company", icon: Settings2 },
  { key: "channels", label: "Channels", icon: Link2 },
  { key: "strategy", label: "Strategy", icon: Target },
  { key: "timeline", label: "Timeline", icon: Timer },
  { key: "insights", label: "Insights", icon: Compass },
];

const panelDescriptions: Record<NavKey, string> = {
  overview: "Run your market intelligence and monitor real-time execution.",
  company: "Control your business profile and campaign targeting context.",
  channels: "Manage social connections and OAuth states by platform.",
  strategy: "Review AI recommendations and market move priorities.",
  timeline: "Execute, assign, and track tactical actions with deadlines.",
  insights: "Track digest highlights and historical run performance.",
};

const emptyDashboard: DashboardPayload = {
  persona: "smb",
  output: { competitor_scout: [], review_guardian: [], mention_tracker: [], opportunity_hunter: [] },
  timeline: [],
  metadata: {},
};

const defaultConnections = (): SocialConnection[] => [
  { platform: "Instagram", account_handle: "", status: "not_connected", scopes: [], notes: "" },
  { platform: "Google Business Profile", account_handle: "", status: "not_connected", scopes: [], notes: "" },
  { platform: "X / Twitter", account_handle: "", status: "not_connected", scopes: [], notes: "" },
  { platform: "Facebook", account_handle: "", status: "not_connected", scopes: [], notes: "" },
];

const defaultForm: FormState = {
  business_name: "",
  brand_name: "",
  industry: "Hospitality",
  location: "Mumbai",
  company_description: "",
  website_url: "",
  target_audience: "Local professionals and families",
  primary_goals: "",
  product_catalog: "",
  competitor_urls: "",
  tracking_keywords: "",
  notification_email: "",
  digest_frequency: "weekly",
  timezone: "Asia/Kolkata",
  planning_horizon_days: "14",
  social_connections: defaultConnections(),
};

const newTimelineDefault = {
  title: "",
  owner: "Marketing Lead",
  due_date: "",
  priority: "medium" as TimelinePriority,
  description: "",
  notes: "",
};

const industryOptions = [
  "Hospitality",
  "Retail",
  "E-commerce",
  "SaaS",
  "SaaS (CRM)",
  "Fintech",
  "Healthcare",
  "Education",
  "Professional Services",
  "Real Estate",
  "Logistics",
  "Agency / Services",
  "Consumer Brand (D2C)",
];
const locationOptions = ["Mumbai", "Delhi", "Bengaluru", "Hyderabad", "Pune", "Chennai", "Remote / Global"];
const audienceOptions = [
  "Local professionals and families",
  "Students and young adults",
  "SMB founders and operators",
  "Enterprise buyers",
  "Creators and freelancers",
  "Online shoppers",
];
const digestOptions = ["daily", "weekly", "biweekly"];
const timezoneOptions = ["Asia/Kolkata", "UTC", "Europe/London", "America/New_York", "Asia/Singapore"];
const runAgentsPlan = [
  { key: "competitor_scout", label: "Competitor Scout" },
  { key: "review_guardian", label: "Review Guardian" },
  { key: "mention_tracker", label: "Mention Tracker" },
  { key: "opportunity_hunter", label: "Opportunity Hunter" },
] as const;

type WizardStepDef = {
  section: "Business Identity" | "Intelligence Settings";
  label: string;
  field: keyof FormState;
  type: "text" | "textarea" | "select" | "email_readonly";
  placeholder?: string;
  required?: boolean;
  options?: string[];
  note?: string;
};

const quickSetupSteps: WizardStepDef[] = [
  { section: "Business Identity", label: "Business name *", field: "business_name", type: "text", required: true, placeholder: "Bluebird Coffee" },
  { section: "Business Identity", label: "Brand name (optional)", field: "brand_name", type: "text", placeholder: "Bluebird" },
  { section: "Business Identity", label: "Industry", field: "industry", type: "select", options: industryOptions, required: true },
  { section: "Business Identity", label: "Location", field: "location", type: "select", options: locationOptions, required: true },
  {
    section: "Business Identity",
    label: "Description",
    field: "company_description",
    type: "textarea",
    placeholder: "Neighborhood specialty coffee brand focused on weekday office crowd.",
    required: true,
  },
  {
    section: "Business Identity",
    label: "Website URL",
    field: "website_url",
    type: "text",
    placeholder: "https://yourbrand.com",
    note: "Used as your baseline so BrandPilot can compare your page against competitors.",
  },
  {
    section: "Intelligence Settings",
    label: "Keywords",
    field: "tracking_keywords",
    type: "text",
    placeholder: "specialty coffee, latte art",
    required: true,
  },
  {
    section: "Intelligence Settings",
    label: "Competitors",
    field: "competitor_urls",
    type: "textarea",
    placeholder: "https://example.com",
    required: true,
  },
  {
    section: "Intelligence Settings",
    label: "Email *",
    field: "notification_email",
    type: "email_readonly",
    note: "Locked to your account login email.",
  },
  {
    section: "Intelligence Settings",
    label: "Frequency",
    field: "digest_frequency",
    type: "select",
    options: digestOptions,
  },
  {
    section: "Intelligence Settings",
    label: "Timezone",
    field: "timezone",
    type: "select",
    options: timezoneOptions,
  },
];

function providerForPlatform(platform: string): string | null {
  const value = platform.toLowerCase();
  if (value.includes("instagram") || value.includes("facebook") || value.includes("meta")) return "meta";
  if (value.includes("google")) return "google";
  if (value.includes("linkedin")) return "linkedin";
  if (value.includes("x") || value.includes("twitter")) return "x";
  return null;
}

function buildAutomatedConnections(
  integrations: IntegrationStatus[],
  existingConnections: SocialConnection[],
): SocialConnection[] {
  const nextConnections = integrations.map((integration) => {
    const matched = existingConnections.find((connection) => {
      const provider = providerForPlatform(connection.platform);
      if (provider) return provider === integration.provider;
      return connection.platform.toLowerCase() === integration.platform_name.toLowerCase();
    });

    const notes = matched?.notes ?? "";
    return {
      platform: integration.platform_name,
      account_handle: integration.account_handle || matched?.account_handle || "",
      status: integration.connected ? "connected" : "not_connected",
      scopes: integration.scopes?.length ? integration.scopes : matched?.scopes ?? [],
      notes,
      last_sync_at: integration.last_connected_at ?? matched?.last_sync_at ?? null,
    } satisfies SocialConnection;
  });

  const automatedProviders = new Set(nextConnections.map((connection) => providerForPlatform(connection.platform)).filter(Boolean));
  const manualConnections = existingConnections.filter((connection) => {
    const provider = providerForPlatform(connection.platform);
    if (!provider) return true;
    return !automatedProviders.has(provider);
  });

  return [...nextConnections, ...manualConnections];
}

function normalizeList(raw: string): string[] {
  const seen = new Set<string>();
  return raw
    .split(/\n|,/g)
    .map((v) => v.trim())
    .filter(Boolean)
    .filter((v) => {
      const k = v.toLowerCase();
      if (seen.has(k)) return false;
      seen.add(k);
      return true;
    });
}

function normalizeUrls(raw: string): { urls: string[]; invalidCount: number } {
  const entries = raw.split(/\n|,/g).map((v) => v.trim()).filter(Boolean);
  const out = new Set<string>();
  let invalidCount = 0;
  for (const entry of entries) {
    const candidate = /^https?:\/\//i.test(entry) ? entry : `https://${entry}`;
    try {
      const parsed = new URL(candidate);
      out.add(parsed.toString());
    } catch {
      invalidCount += 1;
    }
  }
  return { urls: Array.from(out), invalidCount };
}

function normalizeOptionalUrl(raw: string): { value: string; valid: boolean } {
  const trimmed = raw.trim();
  if (!trimmed) return { value: "", valid: true };
  const candidate = /^https?:\/\//i.test(trimmed) ? trimmed : `https://${trimmed}`;
  try {
    const parsed = new URL(candidate);
    return { value: parsed.toString(), valid: true };
  } catch {
    return { value: "", valid: false };
  }
}

function toForm(config: OnboardingConfig): FormState {
  return {
    business_name: config.business_name,
    brand_name: config.brand_name,
    industry: config.industry,
    location: config.location,
    company_description: config.company_description ?? "",
    website_url: config.website_url ?? "",
    target_audience: config.target_audience ?? "",
    primary_goals: (config.primary_goals ?? []).join(", "),
    product_catalog: (config.product_catalog ?? []).join(", "),
    competitor_urls: config.competitor_urls.join("\n"),
    tracking_keywords: config.tracking_keywords.join(", "),
    notification_email: config.notification_email,
    digest_frequency: config.notification_preferences?.digest_frequency ?? "weekly",
    timezone: config.timeline_preferences?.timezone ?? "UTC",
    planning_horizon_days: String(config.timeline_preferences?.planning_horizon_days ?? 14),
    social_connections: config.social_connections?.length ? config.social_connections : defaultConnections(),
  };
}

function toPayload(
  form: FormState,
  integrations: IntegrationStatus[],
): { payload: OnboardingConfig; invalidUrlCount: number; invalidWebsiteUrl: boolean } {
  const urls = normalizeUrls(form.competitor_urls);
  const normalizedWebsite = normalizeOptionalUrl(form.website_url);
  const horizon = Math.min(90, Math.max(7, Number.parseInt(form.planning_horizon_days, 10) || 14));
  const businessName = form.business_name.trim();
  const brandName = form.brand_name.trim() || businessName || "My Brand";
  const industry = form.industry.trim() || "Hospitality";
  const location = form.location.trim() || "Global";
  const notificationEmail = form.notification_email.trim();
  const targetAudience = form.target_audience.trim() || "Local professionals and families";
  const automatedConnections = buildAutomatedConnections(integrations, form.social_connections);
  return {
    payload: {
      business_name: businessName,
      brand_name: brandName,
      industry,
      location,
      company_description: form.company_description.trim(),
      website_url: normalizedWebsite.value,
      target_audience: targetAudience,
      primary_goals: normalizeList(form.primary_goals),
      product_catalog: normalizeList(form.product_catalog),
      target_persona: "smb",
      competitor_urls: urls.urls,
      tracking_keywords: normalizeList(form.tracking_keywords),
      notification_email: notificationEmail,
      social_connections: automatedConnections,
      notification_preferences: {
        digest_enabled: true,
        digest_email: notificationEmail,
        digest_frequency: form.digest_frequency,
        alerts_enabled: true,
      },
      timeline_preferences: { timezone: form.timezone || "UTC", planning_horizon_days: horizon },
    },
    invalidUrlCount: urls.invalidCount,
    invalidWebsiteUrl: !normalizedWebsite.valid,
  };
}

const runtime = (ms?: number) => (!ms ? "-" : ms < 1000 ? `${ms} ms` : `${(ms / 1000).toFixed(1)} s`);
const snsDeliveryMeta = (reason?: string): { label: string; tone: RunTone; detail: string } => {
  switch ((reason ?? "").toLowerCase()) {
    case "sent":
      return { label: "Sent", tone: "success", detail: "Digest was published to SNS." };
    case "pending_confirmation":
      return {
        label: "Pending Confirm",
        tone: "queued",
        detail: "Check your inbox and click the SNS Confirm subscription link for this account email.",
      };
    case "cooldown_active":
      return { label: "Cooldown", tone: "idle", detail: "Digest skipped because cooldown window is active." };
    case "publish_failed":
      return { label: "Publish failed", tone: "error", detail: "SNS publish failed for this run." };
    case "subscription_sync_failed":
      return { label: "Sync failed", tone: "error", detail: "Could not sync SNS subscription state." };
    case "disabled":
      return { label: "Disabled", tone: "idle", detail: "SNS delivery is disabled in backend settings." };
    default:
      return { label: "Not sent", tone: "idle", detail: "Digest email was not sent for this run." };
  }
};

const dueDateBadge = (dueDate?: string) => {
  if (!dueDate) return "No date";
  if (/^\d{4}-\d{2}-\d{2}$/.test(dueDate)) {
    const [year, month, day] = dueDate.split("-").map(Number);
    const localDate = new Date(year, month - 1, day);
    return localDate.toLocaleDateString(undefined, { month: "short", day: "numeric" });
  }
  const parsed = new Date(dueDate);
  if (Number.isNaN(parsed.getTime())) return dueDate;
  return parsed.toLocaleDateString(undefined, { month: "short", day: "numeric" });
};
type RuntimeBadgeTone = "idle" | "live" | "fallback" | "mixed" | "mock";

type RuntimeBadge = {
  label: string;
  tone: RuntimeBadgeTone;
  detail: string;
};

function resolveRuntimeBadge(dashboard: DashboardPayload): RuntimeBadge {
  const tasks = dashboard.metadata.execution?.agent_runtime?.tasks;
  const sources = Object.values(tasks ?? {})
    .map((item) => item.source?.toLowerCase().trim())
    .filter((value): value is string => Boolean(value));

  if (sources.length === 0) {
    return { label: "No run yet", tone: "idle", detail: "Run a scan to initialize agent runtime telemetry." };
  }

  const liveCount = sources.filter((source) => source === "live").length;
  const fallbackCount = sources.filter((source) => source.includes("fallback")).length;
  const mockCount = sources.filter((source) => source === "mock").length;

  if (fallbackCount > 0 && liveCount > 0) {
    return { label: "Mixed", tone: "mixed", detail: `${liveCount} live, ${fallbackCount} fallback tasks.` };
  }
  if (fallbackCount > 0) {
    return { label: "Fallback", tone: "fallback", detail: `${fallbackCount}/${sources.length} tasks used fallback.` };
  }
  if (liveCount > 0) {
    return { label: "Live", tone: "live", detail: `${liveCount}/${sources.length} tasks ran live.` };
  }
  if (mockCount > 0) {
    return { label: "Mock", tone: "mock", detail: `${mockCount}/${sources.length} tasks ran in mock mode.` };
  }
  return { label: "Unknown", tone: "idle", detail: "Runtime source data is not recognized." };
}

const prettyTaskName = (value: string) =>
  value
    .split("_")
    .map((item) => item.charAt(0).toUpperCase() + item.slice(1))
    .join(" ");

const agentAccentClass = (taskName: string): string => {
  if (taskName.includes("competitor")) return "agent-competitor";
  if (taskName.includes("review")) return "agent-review";
  if (taskName.includes("mention")) return "agent-mention";
  if (taskName.includes("opportunity")) return "agent-opportunity";
  return "agent-generic";
};

const stripArcText = (text: string, businessName: string): string =>
  text
    .replace(/\bARC\s+by\s+/gi, "")
    .replace(/\bARC\b/gi, businessName || "")
    .replace(/\s{2,}/g, " ")
    .trim();

const cleanUiText = (text: string, businessName: string): string =>
  stripArcText(text, businessName)
    .replace(/â€¦/g, "...")
    .replace(/â˜…/g, "/5")
    .replace(/â/g, "")
    .replace(/\s{2,}/g, " ")
    .trim();

const cleanInsightItems = (items: string[], businessName: string, limit = 4): string[] => {
  const unique: string[] = [];
  const seen = new Set<string>();
  for (const item of items) {
    const clean = cleanUiText(item, businessName);
    const key = clean.toLowerCase();
    if (!key || seen.has(key)) continue;
    seen.add(key);
    unique.push(clean);
    if (unique.length >= limit) break;
  }
  return unique;
};

const cleanTimelineTitle = (title: string, businessName: string): string =>
  cleanUiText(
    title
      .replace(/^risk mitigation:\s*/i, "")
      .replace(/^risk mitigation\s*/i, "")
      .trim(),
    businessName,
  );

const profileConfidenceTone = (confidence?: number): "high" | "mid" | "low" => {
  if (typeof confidence !== "number") return "low";
  if (confidence >= 90) return "high";
  if (confidence >= 75) return "mid";
  return "low";
};

const profileConfidenceLabel = (mode?: string): string => {
  if (!mode) return "fallback";
  if (mode === "exact") return "exact";
  if (mode === "alias_exact" || mode === "alias_contains") return "alias";
  return "fallback";
};

const ensureAgencyReport = (dashboard: DashboardPayload, businessName: string): AgencyReport => {
  const existing = dashboard.metadata.agency_report;
  if (existing) return existing;

  const fallbackActions = (dashboard.timeline || [])
    .filter((item) => item.status !== "done")
    .slice(0, 6)
    .map((item) => ({
      title: cleanUiText(item.title, businessName),
      owner: item.owner || "Team",
      due_date: item.due_date || "This week",
      impact: item.priority === "critical" ? 95 : item.priority === "high" ? 84 : item.priority === "medium" ? 70 : 58,
      urgency: item.priority === "critical" ? 90 : item.priority === "high" ? 78 : 62,
      priority_score: item.priority === "critical" ? 93 : item.priority === "high" ? 81 : item.priority === "medium" ? 68 : 56,
      source: item.source || "timeline",
      reason: cleanUiText(item.description || "Generated from timeline.", businessName),
      status: item.status,
    }));

  return {
    generated_at: new Date().toISOString(),
    business: businessName,
    location: "Market",
    competitor_intelligence: {
      summary: "Run a scan to load competitor pricing, promotions, keyword targets, and website changes.",
      pricing_changes: ["No pricing movement captured yet."],
      new_offers: ["No promotion launch captured yet."],
      keyword_targets: ["No keyword intelligence captured yet."],
      website_changes: ["No website change intelligence captured yet."],
    },
    brand_health: {
      summary: "Run a scan to compute sentiment, reviews, and mention velocity.",
      sentiment_score: 0,
      reviews: { positive: 0, negative: 0, total: 0, recent: [] },
      mentions: { positive: 0, neutral: 0, negative: 0, total: 0, recent: [] },
    },
    market_opportunities: {
      summary: "Run a scan to discover grants, trend topics, and unserved market gaps.",
      grants_or_funding: ["No opportunities surfaced yet."],
      trending_topics: ["No trend topics surfaced yet."],
      competitor_gaps: ["No market gap surfaced yet."],
      pipeline_size: 0,
    },
    action_plan: {
      summary: "Prioritized weekly actions ranked by impact and urgency.",
      this_week: fallbackActions,
      top_action: fallbackActions[0] ?? null,
    },
    scoring_profile: {
      industry: "General",
      profile_name: "General Growth",
      weights: { impact: 0.62, urgency: 0.38 },
      confidence: 55,
      match_mode: "fallback",
      resolved_profile_key: "general",
      matched_on: "",
    },
  };
};

export default function App() {
  const [showWorkspace, setShowWorkspace] = useState(() => (typeof window !== "undefined" ? window.localStorage.getItem("bp_open_workspace") === "1" : false));
  const [activeNav, setActiveNav] = useState<NavKey>("overview");
  const [navQuery, setNavQuery] = useState("");
  const [form, setForm] = useState<FormState>(defaultForm);
  const [dashboard, setDashboard] = useState<DashboardPayload>(emptyDashboard);
  const [strategy, setStrategy] = useState<StrategyPlan | null>(null);
  const [timeline, setTimeline] = useState<TimelineItem[]>([]);
  const [timelineDrafts, setTimelineDrafts] = useState<Record<string, TimelinePatchRequest>>({});
  const [newAction, setNewAction] = useState(newTimelineDefault);
  const [integrations, setIntegrations] = useState<IntegrationStatus[]>([]);
  const [systemStatus, setSystemStatus] = useState<SystemStatus | null>(null);
  const [runs, setRuns] = useState<RunSummary[]>([]);
  const [snapshot, setSnapshot] = useState("");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [running, setRunning] = useState(false);
  const [deliveryStatus, setDeliveryStatus] = useState<DeliveryStatusResponse | null>(null);
  const [deliveryChecking, setDeliveryChecking] = useState(false);
  const [runTone, setRunTone] = useState<RunTone>("idle");
  const [runProgress, setRunProgress] = useState(0);
  const [runStageLabel, setRunStageLabel] = useState("Ready");
  const [runStageDetail, setRunStageDetail] = useState("Run AI Scan to fetch fresh signals, update timeline, and trigger digest delivery.");
  const [runAgentState, setRunAgentState] = useState<Record<string, RunAgentState>>(
    () =>
      runAgentsPlan.reduce<Record<string, RunAgentState>>((acc, agent) => {
        acc[agent.key] = "waiting";
        return acc;
      }, {}),
  );
  const [itemSaving, setItemSaving] = useState<string | null>(null);
  const [isOffline, setIsOffline] = useState(typeof navigator !== "undefined" ? !navigator.onLine : false);
  const [wizardComplete, setWizardComplete] = useState(false);
  const [wizardStep, setWizardStep] = useState(0);
  const [showAdvancedCompanySettings, setShowAdvancedCompanySettings] = useState(false);
  const [showAddTimelineForm, setShowAddTimelineForm] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [hint, setHint] = useState<string | null>(null);
  const [authUser, setAuthUser] = useState<AuthUser | null>(null);
  const [authMode, setAuthMode] = useState<"login" | "register">("login");
  const [authEmail, setAuthEmail] = useState("");
  const [authPassword, setAuthPassword] = useState("");
  const [authName, setAuthName] = useState("");
  const [authBusy, setAuthBusy] = useState(false);
  const [showAuthPrompt, setShowAuthPrompt] = useState(false);
  const [pendingNavAfterAuth, setPendingNavAfterAuth] = useState<NavKey>("overview");
  const [userMenuOpen, setUserMenuOpen] = useState(false);
  const [showNotificationPanel, setShowNotificationPanel] = useState(false);
  const [notifications, setNotifications] = useState<UiNotice[]>([]);
  const userMenuRef = useRef<HTMLDivElement | null>(null);
  const notificationRef = useRef<HTMLDivElement | null>(null);
  const runProgressTimerRef = useRef<number | null>(null);
  const previousHintRef = useRef<string | null>(null);
  const previousErrorRef = useRef<string | null>(null);
  const previousConnectivityRef = useRef<boolean | null>(null);

  const prepared = useMemo(() => toPayload(form, integrations), [form, integrations]);
  const emailLooksValid = /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(prepared.payload.notification_email);
  const configReady = Boolean(prepared.payload.business_name.length >= 2 && emailLooksValid);
  const unsaved = snapshot ? JSON.stringify(prepared.payload) !== snapshot : false;
  const signals =
    dashboard.output.competitor_scout.length +
    dashboard.output.review_guardian.length +
    dashboard.output.mention_tracker.length +
    dashboard.output.opportunity_hunter.length;
  const connected = integrations.filter((item) => item.connected).length;
  const runtimeBadge = useMemo(() => resolveRuntimeBadge(dashboard), [dashboard]);
  const filteredNavItems = useMemo(
    () => navItems.filter((item) => item.label.toLowerCase().includes(navQuery.toLowerCase().trim())),
    [navQuery],
  );
  const activePanelLabel = navItems.find((item) => item.key === activeNav)?.label ?? "Overview";
  const activePanelDescription = panelDescriptions[activeNav];
  const agentRows = useMemo(
    () => Object.entries(dashboard.metadata.execution?.agent_runtime?.tasks ?? {}),
    [dashboard],
  );
  const renderedAgentRows = useMemo(
    () => (agentRows.length ? agentRows : [["agent_runtime", { source: "live", duration_ms: 0 }] as const]),
    [agentRows],
  );
  const liveAgentCount = useMemo(
    () =>
      renderedAgentRows.filter(([, task]) =>
        String(task?.source ?? "")
          .toLowerCase()
          .includes("live"),
      ).length,
    [renderedAgentRows],
  );
  const businessLabel = form.brand_name.trim() || form.business_name.trim() || "Your business";
  const sanitizedDigestHeadline = useMemo(
    () => cleanUiText(dashboard.digest?.headline ?? "Run scan to generate digest.", businessLabel),
    [dashboard.digest?.headline, businessLabel],
  );
  const strategySummary = useMemo(() => {
    if (!strategy) return "";
    const latestSignalCount = runs[0]?.signals_total ?? signals;
    const base = cleanUiText(strategy.market_summary || "", businessLabel);
    if (base) {
      return base.replace(/has\s+\d+\s+active/gi, `has ${latestSignalCount} active`);
    }
    return `${businessLabel} has ${latestSignalCount} active market signals from the latest run.`;
  }, [strategy, runs, signals, businessLabel]);
  const agencyReport = useMemo(
    () => ensureAgencyReport(dashboard, businessLabel),
    [dashboard, businessLabel],
  );

  const highPriorityItems = useMemo(
    () => timeline.filter((item) => item.status !== "done" && (item.priority === "critical" || item.priority === "high")),
    [timeline],
  );
  const mediumPriorityItems = useMemo(
    () => timeline.filter((item) => item.status !== "done" && (item.priority === "medium" || item.priority === "low")),
    [timeline],
  );
  const completedItems = useMemo(() => timeline.filter((item) => item.status === "done"), [timeline]);
  const latestRun = runs[0] ?? null;
  const latestDelivery = useMemo(() => snsDeliveryMeta(latestRun?.sns_reason), [latestRun?.sns_reason]);
  const insightPriorities = useMemo(
    () => cleanInsightItems(dashboard.digest?.priorities ?? [], businessLabel, 4),
    [dashboard.digest?.priorities, businessLabel],
  );
  const insightOpportunities = useMemo(
    () => cleanInsightItems(dashboard.digest?.opportunities ?? [], businessLabel, 4),
    [dashboard.digest?.opportunities, businessLabel],
  );
  const insightRisks = useMemo(
    () => cleanInsightItems(dashboard.digest?.risk_alerts ?? [], businessLabel, 4),
    [dashboard.digest?.risk_alerts, businessLabel],
  );
  const accountLabel = (authUser?.full_name?.trim() || authUser?.email || "Account").trim();
  const unreadNotifications = notifications.filter((item) => !item.read).length;
  const notificationButtonLabel = isOffline ? "offline" : "online";
  const unreadBadgeLabel = unreadNotifications > 9 ? "9+" : String(unreadNotifications);
  const wizardStorageKey = authUser ? `bp_wizard_complete_${authUser.user_id}` : "bp_wizard_complete_guest";
  const wizardCurrentStep = quickSetupSteps[Math.min(wizardStep, quickSetupSteps.length - 1)];
  const wizardProgressPct = Math.round(((wizardStep + 1) / quickSetupSteps.length) * 100);
  const showConfirmBanner = Boolean(
    showWorkspace &&
      authUser &&
      deliveryStatus?.status === "pending_confirmation" &&
      (deliveryStatus.target_email || authUser.email),
  );

  const pushNotification = (tone: NoticeTone, title: string, detail: string) => {
    const next: UiNotice = {
      id: `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`,
      tone,
      title,
      detail,
      at: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
      read: false,
    };
    setNotifications((prev) => [next, ...prev].slice(0, 28));
  };

  const refreshDeliveryStatus = async () => {
    if (!api.getAuthToken()) return;
    setDeliveryChecking(true);
    try {
      const status = await api.getDeliveryStatus();
      setDeliveryStatus(status);
      if (status.status === "active") {
        setError((prev) =>
          prev === "Digest email pending confirmation. Check your inbox and click the SNS confirmation link." ? null : prev,
        );
      }
    } catch {
      // Keep UI resilient even if this check fails transiently.
    } finally {
      setDeliveryChecking(false);
    }
  };

  const clearRunProgressTimer = () => {
    if (runProgressTimerRef.current !== null) {
      window.clearInterval(runProgressTimerRef.current);
      runProgressTimerRef.current = null;
    }
  };

  const resetRunAgentState = () => {
    setRunAgentState(
      runAgentsPlan.reduce<Record<string, RunAgentState>>((acc, agent) => {
        acc[agent.key] = "waiting";
        return acc;
      }, {}),
    );
  };

  const markAllAgentsDone = () => {
    setRunAgentState(
      runAgentsPlan.reduce<Record<string, RunAgentState>>((acc, agent) => {
        acc[agent.key] = "done";
        return acc;
      }, {}),
    );
  };

  const beginExecutionProgress = () => {
    clearRunProgressTimer();
    setRunTone("running");
    setRunProgress(8);
    setRunStageLabel("Preparing run");
    setRunStageDetail("Validating configuration and dispatching agent fleet.");
    resetRunAgentState();
    const startedAt = Date.now();
    runProgressTimerRef.current = window.setInterval(() => {
      const elapsed = Date.now() - startedAt;
      const slot = Math.floor(elapsed / 4500);
      setRunProgress((prev) => Math.min(86, prev + 1.8));
      if (slot <= 0) {
        setRunStageLabel("Preparing run");
        setRunStageDetail("Sending run request and syncing configuration.");
      } else if (slot <= 2) {
        setRunStageLabel("Agents executing");
        setRunStageDetail("Collecting competitors, reviews, mentions, and opportunities.");
      } else {
        setRunStageLabel("Building outputs");
        setRunStageDetail("Generating timeline updates and digest insights.");
      }
      setRunAgentState(
        runAgentsPlan.reduce<Record<string, RunAgentState>>((acc, agent, index) => {
          if (index < slot) acc[agent.key] = "done";
          else if (index === slot) acc[agent.key] = "running";
          else acc[agent.key] = "waiting";
          return acc;
        }, {}),
      );
    }, 700);
  };

  const beginQueuedProgress = () => {
    clearRunProgressTimer();
    setRunTone("queued");
    setRunProgress((prev) => Math.max(prev, 35));
    setRunStageLabel("Queued on AWS");
    setRunStageDetail("Run is executing in background. Waiting for completion sync.");
    resetRunAgentState();
    runProgressTimerRef.current = window.setInterval(() => {
      setRunProgress((prev) => Math.min(95, prev + 0.8));
    }, 1000);
  };

  const markNotificationsRead = () => {
    setNotifications((prev) => prev.map((entry) => (entry.read ? entry : { ...entry, read: true })));
  };

  const clearNotifications = () => {
    setNotifications([]);
  };

  const openNotificationPanel = () => {
    setShowNotificationPanel(true);
    markNotificationsRead();
  };

  const toggleNotificationPanel = () => {
    if (!showNotificationPanel) {
      openNotificationPanel();
      return;
    }
    setShowNotificationPanel(false);
  };

  const handleRuntimeStatusClick = () => {
    setActiveNav("overview");
    setHint(runtimeBadge.detail || "Runtime status is available in Overview.");
    pushNotification("info", "Runtime status", runtimeBadge.detail || runtimeBadge.label);
  };

  const handleConnectorStatusClick = () => {
    setActiveNav("channels");
    setHint(`Connected ${connected}/${integrations.length} channels. Open Channels to manage connectors.`);
    pushNotification(
      "info",
      "Connector status",
      `Connected ${connected}/${integrations.length}. Agents still run even when social connectors are not connected.`,
    );
  };

  const refresh = async () => {
    const token = api.getAuthToken();
    if (!token) {
      setAuthUser(null);
      setShowWorkspace(false);
      setLoading(false);
      return;
    }
    setLoading(true);
    try {
      const me = await api.me();
      setAuthUser(me.user);
      const status = await api.getSystemStatus();
      const onboarding = await api.getOnboarding();
      const data = await api.getDashboard(onboarding.target_persona);
      const history = await api.getRuns(8);
      const tl = await api.getTimeline();
      const integrationsResponse = await api.getIntegrations();
      const delivery = await api.getDeliveryStatus();
      const onboardingForm = toForm(onboarding);
      const automatedConnections = buildAutomatedConnections(integrationsResponse.items, onboardingForm.social_connections);
      setSystemStatus(status);
      setForm({ ...onboardingForm, social_connections: automatedConnections });
      setSnapshot(JSON.stringify({ ...onboarding, social_connections: automatedConnections }));
      setDashboard(data);
      setStrategy(data.strategy ?? null);
      setTimeline(tl.items.length ? tl.items : data.timeline ?? []);
      setRuns(history);
      setIntegrations(integrationsResponse.items);
      setDeliveryStatus(delivery);
      setError(null);
    } catch (err) {
      const message = err instanceof Error ? err.message : "Failed to load workspace";
      if (/auth|401|token|authentication|required|invalid/i.test(message)) {
        api.clearAuthToken();
        setAuthUser(null);
        setError(null);
      } else {
        setError(message);
      }
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (typeof window !== "undefined") {
      const url = new URL(window.location.href);
      const authToken = url.searchParams.get("auth_token");
      const authError = url.searchParams.get("auth_error");
      const authStatus = url.searchParams.get("auth_status");

      if (authToken) {
        api.setAuthToken(authToken);
        setShowWorkspace(true);
        setShowAuthPrompt(false);
        window.localStorage.setItem("bp_open_workspace", "1");
        setHint(authStatus === "success" ? "Google sign-in successful." : "Signed in.");
      } else if (authError) {
        setShowAuthPrompt(true);
        setError(authError);
      }

      if (authToken || authError || authStatus) {
        url.searchParams.delete("auth_token");
        url.searchParams.delete("auth_error");
        url.searchParams.delete("auth_status");
        url.searchParams.delete("auth_email");
        window.history.replaceState({}, "", url.toString());
      }
    }
    void refresh();
  }, []);

  useEffect(() => {
    if (typeof window === "undefined") return;
    const url = new URL(window.location.href);
    const provider = url.searchParams.get("oauth_provider");
    const oauthStatus = url.searchParams.get("oauth_status");
    const oauthMessage = url.searchParams.get("oauth_message");
    if (!provider || !oauthStatus) return;

    if (oauthStatus === "success") {
      setHint(oauthMessage || `Connected ${provider}`);
      setError(null);
      void refresh();
    } else {
      setError(oauthMessage || `OAuth failed for ${provider}`);
    }

    url.searchParams.delete("oauth_provider");
    url.searchParams.delete("oauth_status");
    url.searchParams.delete("oauth_message");
    window.history.replaceState({}, "", url.toString());
  }, []);

  useEffect(() => {
    const off = () => setIsOffline(true);
    const on = () => setIsOffline(false);
    window.addEventListener("offline", off);
    window.addEventListener("online", on);
    return () => {
      window.removeEventListener("offline", off);
      window.removeEventListener("online", on);
    };
  }, []);

  useEffect(() => {
    if (typeof document === "undefined") return;
    document.body.style.overflow = showWorkspace ? "hidden" : "";
    return () => {
      document.body.style.overflow = "";
    };
  }, [showWorkspace]);

  useEffect(() => {
    if (typeof window === "undefined") return;
    const onBeforeUnload = (event: BeforeUnloadEvent) => {
      if (!showWorkspace || !unsaved) return;
      event.preventDefault();
      event.returnValue = "";
    };
    window.addEventListener("beforeunload", onBeforeUnload);
    return () => window.removeEventListener("beforeunload", onBeforeUnload);
  }, [showWorkspace, unsaved]);

  useEffect(() => () => clearRunProgressTimer(), []);

  useEffect(() => {
    if (!userMenuOpen || typeof document === "undefined") return;
    const onMouseDown = (event: MouseEvent) => {
      const target = event.target as Node | null;
      if (!target) return;
      if (userMenuRef.current && !userMenuRef.current.contains(target)) {
        setUserMenuOpen(false);
      }
    };
    document.addEventListener("mousedown", onMouseDown);
    return () => document.removeEventListener("mousedown", onMouseDown);
  }, [userMenuOpen]);

  useEffect(() => {
    if (!showNotificationPanel || typeof document === "undefined") return;
    const onMouseDown = (event: MouseEvent) => {
      const target = event.target as Node | null;
      if (!target) return;
      if (notificationRef.current && !notificationRef.current.contains(target)) {
        setShowNotificationPanel(false);
      }
    };
    document.addEventListener("mousedown", onMouseDown);
    return () => document.removeEventListener("mousedown", onMouseDown);
  }, [showNotificationPanel]);

  useEffect(() => {
    if (typeof window === "undefined") return;
    if (!authUser) {
      setWizardComplete(false);
      setWizardStep(0);
      return;
    }
    if (authUser.onboarding_completed) {
      setWizardComplete(true);
      window.localStorage.setItem(wizardStorageKey, "1");
    } else {
      const done = window.localStorage.getItem(wizardStorageKey) === "1";
      setWizardComplete(done);
    }
    setWizardStep(0);
  }, [authUser, wizardStorageKey]);

  useEffect(() => {
    setNotifications([]);
    setShowNotificationPanel(false);
    previousHintRef.current = null;
    previousErrorRef.current = null;
    previousConnectivityRef.current = isOffline;
  }, [authUser?.user_id, isOffline]);

  useEffect(() => {
    if (hint && hint !== previousHintRef.current) {
      pushNotification("success", "Update", hint);
    }
    previousHintRef.current = hint;
  }, [hint]);

  useEffect(() => {
    if (error && error !== previousErrorRef.current) {
      pushNotification("error", "Attention required", error);
    }
    previousErrorRef.current = error;
  }, [error]);

  useEffect(() => {
    if (previousConnectivityRef.current === null) {
      previousConnectivityRef.current = isOffline;
      return;
    }
    if (previousConnectivityRef.current !== isOffline) {
      if (isOffline) {
        pushNotification("warning", "Connection lost", "You are offline. Runs and saves are paused until connection returns.");
      } else {
        pushNotification("success", "Back online", "Connection restored. You can run scans and save changes.");
      }
      previousConnectivityRef.current = isOffline;
    }
  }, [isOffline]);

  useEffect(() => {
    if (!showWorkspace || !authUser || deliveryStatus?.status !== "pending_confirmation") return;
    const id = window.setInterval(() => {
      void refreshDeliveryStatus();
    }, 15000);
    return () => window.clearInterval(id);
  }, [showWorkspace, authUser, deliveryStatus?.status]);

  const onAuthSuccess = async (session: AuthSessionResponse) => {
    api.setAuthToken(session.access_token);
    setAuthUser(session.user);
    setActiveNav(pendingNavAfterAuth);
    setShowAuthPrompt(false);
    setForm((prev) => ({ ...prev, notification_email: session.user.email }));
    setAuthEmail(session.user.email);
    setAuthPassword("");
    setAuthBusy(false);
    setError(null);
    setHint(`Signed in as ${session.user.email}`);
    setShowWorkspace(true);
    if (typeof window !== "undefined") {
      window.localStorage.setItem("bp_open_workspace", "1");
    }
    await refresh();
    await refreshDeliveryStatus();
  };

  const submitAuth = async (event: FormEvent) => {
    event.preventDefault();
    if (!authEmail.trim() || !authPassword.trim()) {
      setError("Enter email and password.");
      return;
    }
    setAuthBusy(true);
    setError(null);
    try {
      if (authMode === "register") {
        await api.register(authEmail.trim(), authPassword, authName.trim());
        setAuthBusy(false);
        setAuthMode("login");
        setAuthName("");
        setAuthPassword("");
        setHint("Account created. Sign in to continue.");
        return;
      } else {
        const session = await api.login(authEmail.trim(), authPassword);
        await onAuthSuccess(session);
      }
    } catch (err) {
      setAuthBusy(false);
      setError(err instanceof Error ? err.message : "Authentication failed");
    }
  };

  const startGoogleLogin = async () => {
    setAuthBusy(true);
    setError(null);
    try {
      const frontendRedirect = typeof window !== "undefined" ? window.location.origin : "";
      const response = await api.getGoogleLoginUrl(frontendRedirect, authMode);
      if (typeof window !== "undefined") {
        window.location.href = response.authorization_url;
      }
    } catch (err) {
      setAuthBusy(false);
      setError(err instanceof Error ? err.message : "Google sign-in failed");
    }
  };

  const logout = () => {
    api.clearAuthToken();
    setUserMenuOpen(false);
    setShowNotificationPanel(false);
    setNotifications([]);
    setShowAuthPrompt(false);
    setAuthUser(null);
    setShowWorkspace(false);
    setHint(null);
    setError(null);
    setSystemStatus(null);
    setRuns([]);
    setDashboard(emptyDashboard);
    setTimeline([]);
    setStrategy(null);
    previousHintRef.current = null;
    previousErrorRef.current = null;
    previousConnectivityRef.current = null;
    if (typeof window !== "undefined") {
      window.localStorage.removeItem("bp_open_workspace");
    }
  };

  const continueToWorkspace = () => {
    if (!authUser) return;
    setShowAuthPrompt(false);
    setShowWorkspace(true);
    setActiveNav(pendingNavAfterAuth);
    setHint(`Signed in as ${authUser.email}`);
    if (typeof window !== "undefined") {
      window.localStorage.setItem("bp_open_workspace", "1");
    }
  };

  const switchAccountFromPrompt = () => {
    api.clearAuthToken();
    setAuthUser(null);
    setShowWorkspace(false);
    setShowAuthPrompt(true);
    setAuthMode("login");
    setAuthPassword("");
    setError(null);
    setHint("Sign in with another account.");
    setSystemStatus(null);
    setRuns([]);
    setDashboard(emptyDashboard);
    setTimeline([]);
    setStrategy(null);
    if (typeof window !== "undefined") {
      window.localStorage.removeItem("bp_open_workspace");
    }
  };

  const saveSetup = async (showHint = true): Promise<boolean> => {
    if (!configReady) {
      setError("Add business name and a valid notification email.");
      return false;
    }
    try {
      setSaving(true);
      const accountEmail = (authUser?.email ?? prepared.payload.notification_email).trim();
      const payloadToSave: OnboardingConfig = {
        ...prepared.payload,
        notification_email: accountEmail,
        notification_preferences: {
          digest_enabled: prepared.payload.notification_preferences?.digest_enabled ?? true,
          digest_email: accountEmail,
          digest_frequency: prepared.payload.notification_preferences?.digest_frequency ?? form.digest_frequency,
          alerts_enabled: prepared.payload.notification_preferences?.alerts_enabled ?? true,
        },
      };
      const saved = await api.saveOnboarding(payloadToSave);
      setForm(toForm(saved));
      setSnapshot(JSON.stringify(saved));
      if (prepared.invalidWebsiteUrl) {
        setHint("Saved. Website URL was invalid, so it was skipped. Add a valid URL (e.g., https://yourbrand.com).");
      } else if (prepared.invalidUrlCount > 0) {
        setHint(`Saved. Ignored ${prepared.invalidUrlCount} invalid competitor URLs.`);
      }
      else if (showHint) setHint("Workspace saved.");
      return true;
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save");
      return false;
    } finally {
      setSaving(false);
    }
  };

  const refreshWithGuard = async () => {
    if (unsaved) {
      const ok = await saveSetup(false);
      if (!ok) return;
      setHint("Changes saved.");
    }
    await refresh();
  };

  const discardUnsavedChanges = async () => {
    await refresh();
    setHint("Unsaved edits discarded.");
    setError(null);
  };

  const runScan = async () => {
    if (isOffline) return setError("You are offline.");
    if (!configReady) return setError("Complete required setup first.");
    setRunning(true);
    clearRunProgressTimer();
    beginExecutionProgress();
    try {
      if (unsaved) {
        const ok = await saveSetup(false);
        if (!ok) {
          clearRunProgressTimer();
          setRunTone("error");
          setRunStageLabel("Run blocked");
          setRunStageDetail("Save setup failed. Fix form errors and try again.");
          setRunProgress(0);
          resetRunAgentState();
          return;
        }
      }
      const baselineRunId = latestRun?.run_id ?? "";
      const result = await api.runAgents();
      if (result.status === "queued") {
        beginQueuedProgress();
        setHint(result.message || "Live scan queued.");
        setError(null);
        let completed = false;
        for (let attempt = 0; attempt < 8; attempt += 1) {
          await new Promise((resolve) => window.setTimeout(resolve, 10000));
          const latestRuns = await api.getRuns(1);
          const nextRunId = latestRuns[0]?.run_id ?? "";
          if (nextRunId && nextRunId !== baselineRunId) {
            completed = true;
            break;
          }
          setRunStageDetail(`Waiting for AWS completion sync (${attempt + 1}/8 checks)...`);
        }
        if (completed) {
          await refresh();
          const latestRuns = await api.getRuns(1);
          const delivery = snsDeliveryMeta(latestRuns[0]?.sns_reason);
          markAllAgentsDone();
          clearRunProgressTimer();
          setRunTone(delivery.tone);
          setRunProgress(100);
          setRunStageLabel("Run completed");
          setRunStageDetail(`Signals, timeline, and digest data have been synced. Email: ${delivery.label}.`);
          if (latestRuns[0]?.sns_reason === "pending_confirmation") {
            setHint("Run completed. Digest email is pending SNS confirmation for your login email.");
          } else if (latestRuns[0]?.sns_reason === "sent") {
            setHint("Run completed. Digest email sent.");
          }
        } else {
          clearRunProgressTimer();
          setRunTone("queued");
          setRunStageLabel("Still processing");
          setRunStageDetail("Run is still in queue. Keep this page open and press Refresh in ~1 minute.");
          setRunProgress(95);
        }
        return;
      }
      setRunStageLabel("Finalizing");
      setRunStageDetail("Refreshing dashboard, timeline, and digest artifacts.");
      setRunProgress((prev) => Math.max(prev, 92));
      await refresh();
      const latestRuns = await api.getRuns(1);
      const delivery = snsDeliveryMeta(latestRuns[0]?.sns_reason);
      markAllAgentsDone();
      clearRunProgressTimer();
      setRunTone(delivery.tone);
      setRunProgress(100);
      setRunStageLabel("Run completed");
      setRunStageDetail(`Signals, timeline, and digest data are ready. Email: ${delivery.label}.`);
      if (latestRuns[0]?.sns_reason === "pending_confirmation") {
        setHint("Run completed. Digest email is pending SNS confirmation for your login email.");
      } else if (latestRuns[0]?.sns_reason === "sent") {
        setHint("Run completed. Digest email sent.");
      } else {
        setHint(result.message || "Scan complete. Strategy and timeline updated.");
      }
      setError(null);
    } catch (err) {
      clearRunProgressTimer();
      setRunTone("error");
      setRunStageLabel("Run failed");
      setRunStageDetail("Agent execution failed. Check error details and retry.");
      setError(err instanceof Error ? err.message : "Run failed");
    } finally {
      setRunning(false);
    }
  };

  const draft = (item: TimelineItem, field: keyof TimelinePatchRequest, base: string) =>
    String(timelineDrafts[item.id]?.[field] ?? base);

  const saveTimelineItem = async (item: TimelineItem) => {
    const patch = timelineDrafts[item.id];
    if (!patch) return;
    setItemSaving(item.id);
    try {
      const updated = await api.updateTimelineItem(item.id, patch);
      setTimeline((prev) => prev.map((t) => (t.id === updated.id ? updated : t)));
      setTimelineDrafts((prev) => {
        const next = { ...prev };
        delete next[item.id];
        return next;
      });
      setHint("Timeline item updated.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Timeline update failed");
    } finally {
      setItemSaving(null);
    }
  };

  const toggleTimelineDone = async (item: TimelineItem) => {
    const nextStatus: TimelineStatus = item.status === "done" ? "todo" : "done";
    setItemSaving(item.id);
    try {
      const updated = await api.updateTimelineItem(item.id, { status: nextStatus });
      setTimeline((prev) => prev.map((entry) => (entry.id === updated.id ? updated : entry)));
      setHint(nextStatus === "done" ? "Action marked done." : "Action moved back to todo.");
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Timeline update failed");
    } finally {
      setItemSaving(null);
    }
  };

  const addTimelineItem = async (e: FormEvent) => {
    e.preventDefault();
    if (!newAction.title.trim()) return setError("Add an action title.");
    try {
      const item = await api.createTimelineItem(newAction);
      setTimeline((prev) => [item, ...prev]);
      setNewAction(newTimelineDefault);
      setHint("Custom timeline action added.");
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not add timeline action");
    }
  };

  const connectProvider = async (provider: string) => {
    try {
      const frontendRedirect = `${window.location.origin}${window.location.pathname}`;
      const start = await api.startOAuth(provider, frontendRedirect);
      window.location.href = start.authorization_url;
    } catch (err) {
      setError(err instanceof Error ? err.message : `Could not start ${provider} OAuth`);
    }
  };

  const disconnectProvider = async (provider: string) => {
    try {
      await api.disconnectIntegration(provider);
      await refresh();
      setHint(`Disconnected ${provider}`);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : `Could not disconnect ${provider}`);
    }
  };

  const finishWizard = async () => {
    const ok = await saveSetup(false);
    if (!ok) return;
    setWizardComplete(true);
    setAuthUser((prev) => (prev ? { ...prev, onboarding_completed: true } : prev));
    if (typeof window !== "undefined") {
      window.localStorage.setItem(wizardStorageKey, "1");
    }
    setWizardStep(0);
    setHint("Onboarding completed. You can run your first scan.");
  };

  const openWorkspaceAt = (target: NavKey) => {
    setPendingNavAfterAuth(target);
    setAuthMode(authUser ? "login" : "register");
    setShowAuthPrompt(true);
    setError(null);
    setHint(authUser ? `Signed in as ${authUser.email}` : "Create account first, then sign in to open your private workspace.");
  };

  const wizardFieldValue = (field: keyof FormState): string => String(form[field] ?? "");
  const wizardCanProceed = (() => {
    if (!wizardCurrentStep) return true;
    if (!wizardCurrentStep.required) return true;
    return wizardFieldValue(wizardCurrentStep.field).trim().length > 0;
  })();

  const wizardNext = async () => {
    if (!wizardCanProceed) {
      setError(`Please fill ${wizardCurrentStep?.label || "this field"} before continuing.`);
      return;
    }
    setError(null);
    if (wizardStep >= quickSetupSteps.length - 1) {
      await finishWizard();
      return;
    }
    setWizardStep((prev) => Math.min(quickSetupSteps.length - 1, prev + 1));
  };

  const wizardBack = () => {
    setError(null);
    setWizardStep((prev) => Math.max(0, prev - 1));
  };

  if (loading) {
    return (
      <div className="bp-loading" aria-label="Loading">
        <div className="bp-loader-stage" aria-hidden="true">
          <span className="bp-loader-halo bp-loader-halo-a" />
          <span className="bp-loader-halo bp-loader-halo-b" />
          <span className="bp-loader-ring bp-loader-ring-a" />
          <span className="bp-loader-ring bp-loader-ring-b" />
          <span className="bp-loader-orb" />
          <span className="bp-loader-dot bp-loader-dot-a" />
          <span className="bp-loader-dot bp-loader-dot-b" />
        </div>
      </div>
    );
  }

  if (showAuthPrompt && authUser) {
    return (
      <div className="bp-auth-page">
        <div className="bp-auth-shell bp-auth-shell-compact">
          <div className="bp-auth-card bp-auth-card-premium">
            <div className="bp-auth-brand">
              <span className="lxp-brand-mark" aria-hidden="true">
                <span className="lxp-brand-core" />
              </span>
              <div>
                <strong>BrandPilot</strong>
                <small>Marketing Co-Pilot</small>
              </div>
            </div>
            <span className="bp-auth-kicker">Secure Access</span>
            <h1>Continue to BrandPilot</h1>
            <p>Your session is active. Choose how to continue.</p>
          <div className="bp-auth-session">
            <strong>{authUser.full_name?.trim() || "Signed in user"}</strong>
            <small>{authUser.email}</small>
          </div>
          <div className="bp-auth-actions">
            <button className="bp-btn bp-btn-primary" type="button" onClick={continueToWorkspace}>
              Continue as {authUser.full_name?.trim() || "current user"}
            </button>
            <button className="bp-btn bp-btn-secondary" type="button" onClick={switchAccountFromPrompt}>
              Switch account
            </button>
            <button className="bp-auth-back" type="button" onClick={() => setShowAuthPrompt(false)}>
              Continue browsing landing
            </button>
          </div>
          </div>
        </div>
      </div>
    );
  }

  if (showAuthPrompt && !authUser) {
    return (
      <div className="bp-auth-page">
        <div className="bp-auth-shell">
          <aside className="bp-auth-side">
            <div className="bp-auth-brand">
              <span className="lxp-brand-mark" aria-hidden="true">
                <span className="lxp-brand-core" />
              </span>
              <div>
                <strong>BrandPilot</strong>
                <small>Marketing Co-Pilot</small>
              </div>
            </div>
            <h2>Private AI workspace for every account</h2>
            <p>Sign in or create your account to keep onboarding, scans, reports, and timeline actions isolated by user.</p>
            <ul className="bp-auth-benefits">
              <li><span />User-level data isolation</li>
              <li><span />Email digest locked to account email</li>
              <li><span />Live agent telemetry and action planning</li>
            </ul>
            <button className="bp-auth-back" type="button" onClick={() => setShowAuthPrompt(false)}>
              Continue browsing landing
            </button>
          </aside>

          <div className="bp-auth-card bp-auth-card-premium">
            <span className="bp-auth-kicker">Workspace Login</span>
            <h1>BrandPilot Account Access</h1>
            <p>Use email/password or Google. In Google mode, Sign in only works for existing accounts.</p>
            <div className="bp-auth-tabs">
              <button
                type="button"
                className={authMode === "login" ? "is-active" : ""}
                onClick={() => setAuthMode("login")}
              >
                Sign in
              </button>
              <button
                type="button"
                className={authMode === "register" ? "is-active" : ""}
                onClick={() => setAuthMode("register")}
              >
                Create account
              </button>
            </div>
            <form className="bp-auth-form" onSubmit={submitAuth}>
              {authMode === "register" ? (
                <label>
                  Full name (optional)
                  <input value={authName} onChange={(e) => setAuthName(e.target.value)} placeholder="Ayush Singh" />
                </label>
              ) : null}
              <label>
                Email
                <input type="email" value={authEmail} onChange={(e) => setAuthEmail(e.target.value)} placeholder="you@company.com" />
              </label>
              <label>
                Password
                <input type="password" value={authPassword} onChange={(e) => setAuthPassword(e.target.value)} placeholder="Minimum 8 characters" />
              </label>
              <button className="bp-btn bp-btn-primary" type="submit" disabled={authBusy}>
                {authBusy ? "Please wait..." : authMode === "register" ? "Create account" : "Sign in"}
              </button>
            </form>
            <div className="bp-auth-divider">or</div>
            <button className="bp-btn bp-btn-secondary bp-auth-google" type="button" onClick={() => void startGoogleLogin()} disabled={authBusy}>
              Continue with Google
            </button>
            {error ? <div className="bp-alert bp-alert-error"><AlertTriangle size={16} />{error}</div> : null}
          </div>
        </div>
      </div>
    );
  }

  if (!showWorkspace) {
    const openTasks = timeline.filter((item) => item.status !== "done").length;
    return (
      <LandingExperience
        onOpen={openWorkspaceAt}
        signals={signals}
        runCount={runs.length}
        runtimeLabel={runtimeBadge.label}
        connected={connected}
        openTasks={openTasks}
        brandName={form.brand_name || form.business_name || "Your brand"}
        digestHeadline={dashboard.digest?.headline ?? "Run your first live scan to generate weekly priorities."}
        digestPriorities={dashboard.digest?.priorities ?? []}
      />
    );
  }

  if (!wizardComplete) {
    const step = wizardCurrentStep;
    return (
      <div className="wizard-page">
        <div className="wizard-card wizard-card-quick">
          <h1>Quick Setup</h1>
          <p>First-time setup for this account. We’ll collect one field at a time.</p>
          <div className="wizard-progress">
            <span style={{ width: `${wizardProgressPct}%` }} />
          </div>
          <div className="wizard-step-meta">
            <small>{step.section}</small>
            <small>Step {wizardStep + 1} of {quickSetupSteps.length}</small>
          </div>
          <div className="wizard-single-field">
            <label>
              {step.label}
              {step.type === "textarea" ? (
                <textarea
                  rows={4}
                  value={wizardFieldValue(step.field)}
                  placeholder={step.placeholder || ""}
                  onChange={(e) => setForm((prev) => ({ ...prev, [step.field]: e.target.value }))}
                />
              ) : step.type === "select" ? (
                <select
                  value={wizardFieldValue(step.field)}
                  onChange={(e) => setForm((prev) => ({ ...prev, [step.field]: e.target.value }))}
                >
                  {(step.options || []).map((option) => (
                    <option key={option} value={option}>
                      {option}
                    </option>
                  ))}
                </select>
              ) : step.type === "email_readonly" ? (
                <input type="email" value={form.notification_email} readOnly aria-readonly="true" />
              ) : (
                <input
                  value={wizardFieldValue(step.field)}
                  placeholder={step.placeholder || ""}
                  onChange={(e) => setForm((prev) => ({ ...prev, [step.field]: e.target.value }))}
                />
              )}
              {step.note ? <small className="bp-field-note">{step.note}</small> : null}
            </label>
          </div>
          <div className="wizard-snapshot">
            <strong>Live snapshot</strong>
            <span>
              {form.business_name || "Business"} · {form.industry || "Industry"} · {form.location || "Location"} · {form.digest_frequency} digest
            </span>
          </div>

          {error ? <div className="bp-alert bp-alert-error"><AlertTriangle size={16} />{error}</div> : null}

          <div className="wizard-actions">
            <button
              className="bp-btn bp-btn-ghost"
              onClick={() => {
                setShowWorkspace(false);
                window.localStorage.removeItem("bp_open_workspace");
              }}
            >
              Exit
            </button>
            {wizardStep > 0 ? (
              <button className="bp-btn bp-btn-secondary" onClick={wizardBack}>
                Back
              </button>
            ) : null}
            <button className="bp-btn bp-btn-primary" onClick={() => void wizardNext()} disabled={!wizardCanProceed}>
              {wizardStep >= quickSetupSteps.length - 1 ? "Complete Setup" : "Next"}
            </button>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="bp-shell theme-dark">
<aside className="bp-nav-panel">
        <div className="bp-nav-brand">
          <button className="lxp-brand bp-brand-link" type="button" onClick={() => setActiveNav("overview")}>
            <span className="lxp-brand-mark">
              <span className="lxp-brand-core" />
            </span>
            <span className="lxp-brand-text">BrandPilot</span>
          </button>
          <p>Marketing Co-Pilot</p>
        </div>
        <div className="bp-side-search">
          <Search size={15} />
          <input
            value={navQuery}
            placeholder="Search section"
            onChange={(e) => setNavQuery(e.target.value)}
          />
        </div>
        <nav className="bp-nav">
          {filteredNavItems.map((item) => {
            const Icon = item.icon;
            return (
              <button key={item.key} className={`bp-nav-item ${activeNav === item.key ? "is-active" : ""}`} onClick={() => setActiveNav(item.key)}>
                <span className="bp-nav-item-left"><Icon size={15} />{item.label}</span>
              </button>
            );
          })}
          {filteredNavItems.length === 0 ? <div className="bp-empty bp-empty-mini">No section matched your search.</div> : null}
        </nav>
        <div className="bp-nav-runtime">
          <span className="bp-live-dot" />
          <p>Live | Nova Act | AWS AgentCore</p>
        </div>
        <div className="bp-account-menu" ref={userMenuRef}>
          <button className="bp-account-trigger" type="button" onClick={() => setUserMenuOpen((prev) => !prev)}>
            <span className="bp-account-avatar"><User size={13} /></span>
            <span className="bp-account-name">{accountLabel}</span>
            <ChevronDown size={14} className={userMenuOpen ? "is-open" : ""} />
          </button>
          {userMenuOpen ? (
            <div className="bp-account-dropdown">
              <button type="button" onClick={logout}>Sign out</button>
            </div>
          ) : null}
        </div>
      </aside>

      <main className="bp-main">
        <header className="bp-topbar">
          <div>
            <h1>{activePanelLabel}</h1>
            <p>{activePanelDescription}</p>
          </div>
          <div className="bp-topbar-actions">
            <button
              type="button"
              className={`bp-chip bp-chip-runtime bp-chip-button ${runtimeBadge.tone}`}
              title={runtimeBadge.detail}
              onClick={handleRuntimeStatusClick}
            >
              <Activity size={13} />
              {runtimeBadge.label}
            </button>
            <button type="button" className="bp-chip bp-chip-button" onClick={handleConnectorStatusClick}>
              <Globe size={13} />
              {connected}/{integrations.length} connected
            </button>
            <button type="button" className={`bp-chip bp-chip-button ${isOffline ? "warning" : ""}`} onClick={toggleNotificationPanel}>
              {isOffline ? <WifiOff size={13} /> : <BellRing size={13} />}
              {notificationButtonLabel}
            </button>
            <button type="button" className="bp-chip bp-chip-button bp-notice-button" onClick={toggleNotificationPanel}>
              <BellRing size={13} />
              Alerts
              {unreadNotifications > 0 ? <span className="bp-notice-badge">{unreadBadgeLabel}</span> : null}
            </button>
            <button className="bp-run-btn" type="button" onClick={runScan} disabled={running || saving || !configReady || isOffline}>
              <Bolt size={15} />
              {running ? "Running..." : "Run AI Scan"}
            </button>
          </div>
        </header>
        {showConfirmBanner ? (
          <div className="bp-email-confirm-banner">
            <div className="bp-email-confirm-copy">
              <strong>Confirm your digest email in Gmail</strong>
              <span>
                Check inbox/spam for <code>{deliveryStatus?.target_email || authUser?.email}</code>, click{" "}
                <em>Confirm subscription</em>, and this message will disappear automatically.
              </span>
            </div>
            <button
              type="button"
              className="bp-btn bp-btn-ghost"
              onClick={() => void refreshDeliveryStatus()}
              disabled={deliveryChecking}
            >
              {deliveryChecking ? "Checking..." : "I confirmed, recheck"}
            </button>
          </div>
        ) : null}
        {showNotificationPanel ? (
          <section className="bp-notice-panel" ref={notificationRef}>
            <div className="bp-notice-head">
              <h3>Notifications</h3>
              <div className="bp-notice-actions">
                <button type="button" onClick={markNotificationsRead}>Mark all read</button>
                <button type="button" onClick={clearNotifications}>Clear</button>
              </div>
            </div>
            <div className="bp-notice-list">
              {notifications.length === 0 ? (
                <p className="bp-notice-empty">No notifications yet. Run a scan or update settings to see live events.</p>
              ) : (
                notifications.map((entry) => (
                  <article key={entry.id} className={`bp-notice-item bp-notice-${entry.tone} ${entry.read ? "is-read" : ""}`}>
                    <header>
                      <strong>{entry.title}</strong>
                      <small>{entry.at}</small>
                    </header>
                    <p>{entry.detail}</p>
                  </article>
                ))
              )}
            </div>
          </section>
        ) : null}
        {error ? <div className="bp-alert bp-alert-error"><AlertTriangle size={16} />{error}</div> : null}
        {hint ? <div className="bp-alert bp-alert-info"><CheckCircle2 size={16} />{hint}</div> : null}

        <AnimatePresence mode="wait">
        {activeNav === "overview" ? (
        <motion.section key="overview" className="bp-section bp-panel" initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -8 }} transition={{ duration: 0.22 }}>
          <div className="bp-actions">
            <button className="bp-btn bp-btn-secondary" onClick={() => void saveSetup()} disabled={saving || running || !configReady}><Save size={16} />{saving ? "Saving..." : "Save Setup"}</button>
            <button className="bp-btn bp-btn-ghost" onClick={() => void refreshWithGuard()} disabled={saving || running}><RefreshCcw size={16} />Refresh</button>
          </div>
          <article className={`bp-run-progress-card tone-${runTone}`}>
            <div className="bp-run-progress-head">
              <div>
                <h3>{runStageLabel}</h3>
                <p>{runStageDetail}</p>
              </div>
              <strong>{Math.round(runProgress)}%</strong>
            </div>
            <div className="bp-run-progress-track">
              <span style={{ width: `${Math.max(0, Math.min(100, runProgress))}%` }} />
            </div>
            <div className="bp-run-agent-grid">
              {runAgentsPlan.map((agent) => {
                const state = runAgentState[agent.key] ?? "waiting";
                return (
                  <div key={agent.key} className={`bp-run-agent-state state-${state}`}>
                    <span>{agent.label}</span>
                    <small>{state === "running" ? "running" : state === "done" ? "done" : "waiting"}</small>
                  </div>
                );
              })}
            </div>
          </article>
          <div className="bp-kpi-grid">
            <article className="bp-kpi-card">
              <span className="bp-kpi-topline" />
              <strong>{signals}</strong>
              <p>Signal {"\u00b7"} Run scan for more</p>
              <small>Live opportunities detected from competitor, review, mention, and opportunity agents.</small>
            </article>
            <article className="bp-kpi-card">
              <span className="bp-kpi-topline" />
              <strong>{timeline.filter((t) => t.status !== "done").length}</strong>
              <p>Actions Ready</p>
              <small>Ready-to-execute timeline moves generated from the latest intelligence cycle.</small>
            </article>
            <article className="bp-kpi-card">
              <span className="bp-kpi-topline" />
              <strong>{runtime(dashboard.metadata.execution?.duration_ms)}</strong>
              <p>Scan Speed {"\u00b7"} {renderedAgentRows.length} agents parallel</p>
              <small>Time required for the full fleet to complete the most recent market scan.</small>
            </article>
          </div>
          <div className="bp-agent-rows">
            {renderedAgentRows.map(([taskName, task]) => {
              const sourceValue = String(task?.source ?? "live").toLowerCase();
              const liveTone = sourceValue.includes("live");
              return (
                <article key={taskName} className={`bp-agent-row ${agentAccentClass(taskName.toLowerCase())}`}>
                  <div className="bp-agent-name">
                    <span className={`bp-live-dot ${liveTone ? "" : "is-muted"}`} />
                    <strong>{prettyTaskName(taskName)}</strong>
                  </div>
                  <div className="bp-agent-meta">
                    <span className={`bp-live-pill ${liveTone ? "is-live" : "is-fallback"}`}>{sourceValue}</span>
                    <span className="bp-agent-time">{runtime(Number(task?.duration_ms ?? 0))}</span>
                  </div>
                </article>
              );
            })}
          </div>
          <div className="bp-fleet-progress">
            <div className="bp-fleet-track">
              <span style={{ width: `${(liveAgentCount / Math.max(1, renderedAgentRows.length)) * 100}%` }} />
            </div>
            <p>Fleet complete {"\u00b7"} {liveAgentCount}/{renderedAgentRows.length} live</p>
          </div>
          <section className="bp-agency-report">
            <header className="bp-agency-head">
              <h3>Weekly Agency Report</h3>
              <p>Built exactly like a real marketing agency report: intelligence, brand health, opportunities, and what to execute this week.</p>
              {agencyReport.scoring_profile ? (
                <small className="bp-scoring-meta">
                  <span>
                    Model: {agencyReport.scoring_profile.profile_name} ({agencyReport.scoring_profile.industry}) · Weights{" "}
                    {agencyReport.scoring_profile.weights.impact}/{agencyReport.scoring_profile.weights.urgency}
                  </span>
                  <i
                    className={`bp-profile-confidence tone-${profileConfidenceTone(
                      agencyReport.scoring_profile.confidence,
                    )}`}
                  >
                    Profile confidence {agencyReport.scoring_profile.confidence ?? 55}% ·{" "}
                    {profileConfidenceLabel(agencyReport.scoring_profile.match_mode)}
                  </i>
                </small>
              ) : null}
            </header>
            <div className="bp-agency-grid">
              <article className="bp-agency-card bp-agency-competitor">
                <h4>1. Competitor Intelligence</h4>
                <p>{cleanUiText(agencyReport.competitor_intelligence.summary, businessLabel)}</p>
                <div className="bp-agency-list-block">
                  <strong>What are they charging?</strong>
                  <ul>
                    {agencyReport.competitor_intelligence.pricing_changes.slice(0, 2).map((item) => <li key={`price-${item}`}>{cleanUiText(item, businessLabel)}</li>)}
                  </ul>
                </div>
                <div className="bp-agency-list-block">
                  <strong>What offers launched?</strong>
                  <ul>
                    {agencyReport.competitor_intelligence.new_offers.slice(0, 2).map((item) => <li key={`offer-${item}`}>{cleanUiText(item, businessLabel)}</li>)}
                  </ul>
                </div>
                <div className="bp-agency-list-block">
                  <strong>Website change this week</strong>
                  <ul>
                    {agencyReport.competitor_intelligence.website_changes.slice(0, 2).map((item) => <li key={`web-${item}`}>{cleanUiText(item, businessLabel)}</li>)}
                  </ul>
                </div>
              </article>

              <article className="bp-agency-card bp-agency-health">
                <h4>2. Your Brand Health</h4>
                <p>{cleanUiText(agencyReport.brand_health.summary, businessLabel)}</p>
                <div className="bp-health-score">
                  <strong>{agencyReport.brand_health.sentiment_score}</strong>
                  <span>Sentiment score</span>
                </div>
                <div className="bp-health-metrics">
                  <span>Reviews: {agencyReport.brand_health.reviews.total}</span>
                  <span>Positive: {agencyReport.brand_health.reviews.positive}</span>
                  <span>Negative: {agencyReport.brand_health.reviews.negative}</span>
                  <span>Mentions: {agencyReport.brand_health.mentions.total}</span>
                </div>
                <ul>
                  {agencyReport.brand_health.mentions.recent.slice(0, 2).map((item) => (
                    <li key={`${item.source}-${item.title}`}>{item.source}: {cleanUiText(item.title, businessLabel)}</li>
                  ))}
                </ul>
              </article>

              <article className="bp-agency-card bp-agency-market">
                <h4>3. Market Opportunities</h4>
                <p>{cleanUiText(agencyReport.market_opportunities.summary, businessLabel)}</p>
                {typeof agencyReport.market_opportunities.opportunity_strength === "number" ? (
                  <div className="bp-health-metrics">
                    <span>Opportunity strength: {agencyReport.market_opportunities.opportunity_strength}/100</span>
                    <span>Pipeline items: {agencyReport.market_opportunities.pipeline_size}</span>
                  </div>
                ) : null}
                <div className="bp-agency-list-block">
                  <strong>Grants / funding</strong>
                  <ul>
                    {agencyReport.market_opportunities.grants_or_funding.slice(0, 2).map((item) => <li key={`grant-${item}`}>{cleanUiText(item, businessLabel)}</li>)}
                  </ul>
                </div>
                <div className="bp-agency-list-block">
                  <strong>Trending topics</strong>
                  <ul>
                    {agencyReport.market_opportunities.trending_topics.slice(0, 2).map((item) => <li key={`trend-${item}`}>{cleanUiText(item, businessLabel)}</li>)}
                  </ul>
                </div>
                <div className="bp-agency-list-block">
                  <strong>Gaps competitors are not filling</strong>
                  <ul>
                    {agencyReport.market_opportunities.competitor_gaps.slice(0, 2).map((item) => <li key={`gap-${item}`}>{cleanUiText(item, businessLabel)}</li>)}
                  </ul>
                </div>
              </article>

              <article className="bp-agency-card bp-agency-action">
                <h4>4. Action Plan (This Week)</h4>
                <p>{cleanUiText(agencyReport.action_plan.summary, businessLabel)}</p>
                <div className="bp-action-list">
                  {agencyReport.action_plan.this_week.slice(0, 5).map((action, index) => (
                    <div key={`${action.title}-${index}`} className="bp-action-item">
                      <div className="bp-action-item-main">
                        <strong>{cleanUiText(action.title, businessLabel)}</strong>
                        <small>{action.owner} · {action.due_date || "No date"}</small>
                      </div>
                      <span className="bp-action-score">{action.priority_score}</span>
                    </div>
                  ))}
                  {agencyReport.action_plan.this_week.length === 0 ? (
                    <p className="bp-empty bp-empty-mini">Run scan to generate prioritized actions.</p>
                  ) : null}
                </div>
              </article>
            </div>
          </section>
        </motion.section>
        ) : null}

        {activeNav === "company" ? (
        <motion.section key="company" className="bp-section bp-panel" initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -8 }} transition={{ duration: 0.22 }}>
          <form className="bp-form" onSubmit={(e) => { e.preventDefault(); void saveSetup(); }}>
            <div className="bp-form-section full">
              <h3>Business Identity</h3>
              <div className="bp-form-grid">
                <label>Business name *<input value={form.business_name} onChange={(e) => setForm((p) => ({ ...p, business_name: e.target.value }))} /></label>
                <label>Brand name (optional)<input value={form.brand_name} placeholder="Auto-from business name if empty" onChange={(e) => setForm((p) => ({ ...p, brand_name: e.target.value }))} /></label>
                <label>Industry<select value={form.industry} onChange={(e) => setForm((p) => ({ ...p, industry: e.target.value }))}>{industryOptions.map((option) => <option key={option} value={option}>{option}</option>)}</select></label>
                <label>Location<select value={form.location} onChange={(e) => setForm((p) => ({ ...p, location: e.target.value }))}>{locationOptions.map((option) => <option key={option} value={option}>{option}</option>)}</select></label>
                <label>
                  Website URL
                  <input
                    value={form.website_url}
                    placeholder="https://yourbrand.com"
                    onChange={(e) => setForm((p) => ({ ...p, website_url: e.target.value }))}
                  />
                  <small className="bp-field-note">Used as baseline for competitor comparison.</small>
                </label>
                <label className="full">Description<textarea rows={3} value={form.company_description} onChange={(e) => setForm((p) => ({ ...p, company_description: e.target.value }))} /></label>
              </div>
            </div>
            <div className="bp-form-divider full" />
            <div className="bp-form-section full">
              <h3>Intelligence Settings</h3>
              <div className="bp-form-grid">
                <label>Keywords<input value={form.tracking_keywords} onChange={(e) => setForm((p) => ({ ...p, tracking_keywords: e.target.value }))} placeholder="coffee deals, local brunch, delivery discount" /></label>
                <label className="full">Competitors<textarea rows={3} value={form.competitor_urls} onChange={(e) => setForm((p) => ({ ...p, competitor_urls: e.target.value }))} /></label>
                <label>
                  Email *
                  <input type="email" value={form.notification_email} readOnly aria-readonly="true" />
                  <small className="bp-field-note">
                    Locked to your account login email.
                  </small>
                </label>
                <label>Frequency<select value={form.digest_frequency} onChange={(e) => setForm((p) => ({ ...p, digest_frequency: e.target.value }))}>{digestOptions.map((option) => <option key={option} value={option}>{option}</option>)}</select></label>
                <label>Timezone<select value={form.timezone} onChange={(e) => setForm((p) => ({ ...p, timezone: e.target.value }))}>{timezoneOptions.map((option) => <option key={option} value={option}>{option}</option>)}</select></label>
              </div>
            </div>
            <button className="bp-advanced-toggle full" type="button" onClick={() => setShowAdvancedCompanySettings((prev) => !prev)}>
              {showAdvancedCompanySettings ? "Hide Advanced settings" : "Advanced settings"}
            </button>
            {showAdvancedCompanySettings ? (
              <div className="bp-form-section full bp-form-advanced">
                <div className="bp-form-grid">
                  <label>Goals<input value={form.primary_goals} onChange={(e) => setForm((p) => ({ ...p, primary_goals: e.target.value }))} /></label>
                  <label>Products<input value={form.product_catalog} onChange={(e) => setForm((p) => ({ ...p, product_catalog: e.target.value }))} /></label>
                  <label>Planning horizon (days)<input type="number" min={7} max={90} value={form.planning_horizon_days} onChange={(e) => setForm((p) => ({ ...p, planning_horizon_days: e.target.value }))} /></label>
                </div>
              </div>
            ) : null}
            <div className="bp-company-actions full">
              <button className="bp-btn bp-btn-primary" type="submit" disabled={saving || !configReady}>
                <Save size={16} />
                {saving ? "Saving..." : unsaved ? "Save Changes" : "Saved"}
              </button>
              <button
                className="bp-btn bp-btn-ghost"
                type="button"
                onClick={() => void discardUnsavedChanges()}
                disabled={saving || running || !unsaved}
              >
                Discard Changes
              </button>
            </div>
          </form>
        </motion.section>
        ) : null}

        {activeNav === "channels" ? (
        <motion.section key="channels" className="bp-section bp-panel" initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -8 }} transition={{ duration: 0.22 }}>
          {integrations.some((integration) => integration.configured) ? (
            <div className="bp-channel-grid">
              {integrations.map((integration) => (
                <article key={integration.provider} className="bp-channel-card">
                  <h3>{integration.platform_name}</h3>
                  <small>
                    {integration.connected
                      ? `Connected${integration.account_handle ? ` as ${integration.account_handle}` : ""}`
                      : integration.configured
                        ? "Ready to connect"
                        : "OAuth credentials missing in backend"}
                  </small>
                  <div className="bp-channel-oauth">
                    <small>
                      {integration.connected
                        ? `Last connected: ${integration.last_connected_at ? new Date(integration.last_connected_at).toLocaleString() : "just now"}`
                        : "Connect once, then account handle and status update automatically."}
                    </small>
                    <div className="bp-inline-actions">
                      {integration.connected ? (
                        <button
                          className="bp-btn bp-btn-ghost"
                          type="button"
                          onClick={() => void disconnectProvider(integration.provider)}
                        >
                          Disconnect
                        </button>
                      ) : (
                        <button
                          className="bp-btn bp-btn-secondary"
                          type="button"
                          onClick={() => void connectProvider(integration.provider)}
                          disabled={!integration.configured}
                        >
                          {integration.configured ? "Connect" : "Not configured"}
                        </button>
                      )}
                    </div>
                  </div>
                </article>
              ))}
              {integrations.length === 0 ? <div className="bp-empty">No connector providers available.</div> : null}
            </div>
          ) : (
            <article className="bp-channel-empty-state">
              <h3>Social OAuth connections activate once provider credentials are configured.</h3>
              <p>Your agent fleet operates independently of social connections.</p>
              <p>Agents monitor public web data - social connections unlock direct posting and private analytics.</p>
            </article>
          )}
        </motion.section>
        ) : null}

        {activeNav === "strategy" ? (
        <motion.section key="strategy" className="bp-section bp-panel" initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -8 }} transition={{ duration: 0.22 }}>
          {!strategy ? <div className="bp-empty">Run a scan to generate strategy.</div> : null}
          {strategy ? <div className="bp-strategy-grid"><article className="bp-strategy-card bp-strategy-market full"><h3>Market summary</h3><p>{strategySummary}</p><small>{cleanUiText(strategy.owner_brief, businessLabel)}</small></article><article className="bp-strategy-card bp-strategy-trend"><h3>Trend signals</h3><ul>{strategy.trend_signals.map((i) => <li key={i}>{cleanUiText(i, businessLabel)}</li>)}</ul></article><article className="bp-strategy-card bp-strategy-product"><h3>Product moves</h3><ul>{strategy.product_moves.map((i) => <li key={i}>{cleanUiText(i, businessLabel)}</li>)}</ul></article><article className="bp-strategy-card bp-strategy-channel"><h3>Channel moves</h3><ul>{strategy.channel_moves.map((i) => <li key={i}>{cleanUiText(i, businessLabel)}</li>)}</ul></article></div> : null}
        </motion.section>
        ) : null}

        {activeNav === "timeline" ? (
        <motion.section key="timeline" className="bp-section bp-panel" initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -8 }} transition={{ duration: 0.22 }}>
          <button className="bp-timeline-add-toggle" type="button" onClick={() => setShowAddTimelineForm((prev) => !prev)}>
            {showAddTimelineForm ? "Hide add-new action" : "Add new action"}
          </button>
          {showAddTimelineForm ? <form className="bp-timeline-add" onSubmit={(e) => void addTimelineItem(e)}>
            <input placeholder="Action title" value={newAction.title} onChange={(e) => setNewAction((p) => ({ ...p, title: e.target.value }))} />
            <input placeholder="Owner" value={newAction.owner} onChange={(e) => setNewAction((p) => ({ ...p, owner: e.target.value }))} />
            <input type="date" value={newAction.due_date} onChange={(e) => setNewAction((p) => ({ ...p, due_date: e.target.value }))} />
            <select value={newAction.priority} onChange={(e) => setNewAction((p) => ({ ...p, priority: e.target.value as TimelinePriority }))}><option value="critical">Critical</option><option value="high">High</option><option value="medium">Medium</option><option value="low">Low</option></select>
            <button className="bp-btn bp-btn-primary" type="submit"><Plus size={16} />Add</button>
          </form> : null}

          <div className="bp-timeline-list bp-timeline-grouped">
            <section className="bp-timeline-group">
              <h3 className="bp-timeline-group-title">🔴 High Priority</h3>
              {highPriorityItems.length ? (
                highPriorityItems.map((t) => (
                  <article key={t.id} className="bp-timeline-item bp-timeline-inline bp-priority-high">
                    <button
                      className={`bp-timeline-check ${t.status === "done" ? "done" : ""}`}
                      type="button"
                      onClick={() => void toggleTimelineDone(t)}
                      disabled={itemSaving === t.id}
                      aria-label={`Toggle ${cleanTimelineTitle(t.title, businessLabel)}`}
                    >
                      {t.status === "done" ? "\u2713" : ""}
                    </button>
                    <strong>{cleanTimelineTitle(t.title, businessLabel)}</strong>
                    <span className="bp-timeline-date-badge">{dueDateBadge(t.due_date)}</span>
                  </article>
                ))
              ) : (
                <p className="bp-empty bp-empty-mini">No high-priority actions right now.</p>
              )}
            </section>

            <section className="bp-timeline-group">
              <h3 className="bp-timeline-group-title">🟡 Medium Priority</h3>
              {mediumPriorityItems.length ? (
                mediumPriorityItems.map((t) => (
                  <article key={t.id} className="bp-timeline-item bp-timeline-inline bp-priority-medium">
                    <button
                      className={`bp-timeline-check ${t.status === "done" ? "done" : ""}`}
                      type="button"
                      onClick={() => void toggleTimelineDone(t)}
                      disabled={itemSaving === t.id}
                      aria-label={`Toggle ${cleanTimelineTitle(t.title, businessLabel)}`}
                    >
                      {t.status === "done" ? "\u2713" : ""}
                    </button>
                    <strong>{cleanTimelineTitle(t.title, businessLabel)}</strong>
                    <span className="bp-timeline-date-badge">{dueDateBadge(t.due_date)}</span>
                  </article>
                ))
              ) : (
                <p className="bp-empty bp-empty-mini">No medium-priority actions right now.</p>
              )}
            </section>

            <section className="bp-timeline-group">
              <h3 className="bp-timeline-group-title">✅ Completed</h3>
              {completedItems.length ? (
                completedItems.map((t) => (
                  <article key={t.id} className="bp-timeline-item bp-timeline-inline bp-priority-done">
                    <button
                      className={`bp-timeline-check ${t.status === "done" ? "done" : ""}`}
                      type="button"
                      onClick={() => void toggleTimelineDone(t)}
                      disabled={itemSaving === t.id}
                      aria-label={`Toggle ${cleanTimelineTitle(t.title, businessLabel)}`}
                    >
                      {t.status === "done" ? "\u2713" : ""}
                    </button>
                    <strong>{cleanTimelineTitle(t.title, businessLabel)}</strong>
                    <span className="bp-timeline-date-badge">{dueDateBadge(t.due_date)}</span>
                  </article>
                ))
              ) : (
                <p className="bp-empty bp-empty-mini">No completed actions yet.</p>
              )}
            </section>
          </div>
          {timeline.length === 0 ? <div className="bp-empty">No timeline items yet.</div> : null}
        </motion.section>
        ) : null}
        {activeNav === "insights" ? (
        <motion.section key="insights" className="bp-section bp-panel" initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -8 }} transition={{ duration: 0.22 }}>
          <article className="bp-digest-headline"><Send size={16} /><span>{sanitizedDigestHeadline}</span></article>
          {latestRun ? (
            <div className={`bp-delivery-status tone-${latestDelivery.tone}`}>
              <strong>Email delivery: {latestDelivery.label}</strong>
              <span>{latestDelivery.detail}</span>
            </div>
          ) : null}
          <div className="bp-insights-grid">
            <article className="bp-insight-card bp-insight-priority"><h3>Priority actions</h3><ul>{insightPriorities.length ? insightPriorities.map((i) => <li key={i}>{i}</li>) : <li>No priority actions yet.</li>}</ul></article>
            <article className="bp-insight-card bp-insight-opportunity"><h3>Opportunities</h3><ul>{insightOpportunities.length ? insightOpportunities.map((i) => <li key={i}>{i}</li>) : <li>No opportunities yet.</li>}</ul></article>
            <article className="bp-insight-card bp-insight-risk"><h3>Risk alerts</h3><ul>{insightRisks.length ? insightRisks.map((i) => <li key={i}>{i}</li>) : <li>No risk alerts yet.</li>}</ul></article>
          </div>
          <div className="bp-run-table">
            <div className="bp-run-table-head">
              <span>Run ID</span>
              <span>Signals</span>
              <span>Duration</span>
              <span>Delivery</span>
            </div>
            {runs.map((r, index) => (
              <div key={r.run_id} className={`bp-run-table-row ${index % 2 ? "odd" : "even"}`}>
                <strong><i className={`bp-run-dot ${r.signals_total > 0 ? "active" : "idle"}`} />{r.run_id.slice(0, 8)}{index === 0 ? <span className="bp-latest-badge">Latest</span> : null}</strong>
                <span>{r.signals_total}</span>
                <span>{runtime(r.duration_ms)}</span>
                <span>
                  <em className={`bp-delivery-badge tone-${snsDeliveryMeta(r.sns_reason).tone}`}>{snsDeliveryMeta(r.sns_reason).label}</em>
                </span>
              </div>
            ))}
          </div>
        </motion.section>
        ) : null}
        </AnimatePresence>
      </main>
    </div>
  );
}




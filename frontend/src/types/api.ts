export type Persona = "smb" | "influencer" | "studio" | "scaleup";
export type ConnectionStatus = "not_connected" | "pending" | "connected" | "error";
export type TimelineStatus = "todo" | "in_progress" | "blocked" | "done";
export type TimelinePriority = "critical" | "high" | "medium" | "low";

export interface SocialConnection {
  platform: string;
  account_handle: string;
  status: ConnectionStatus;
  scopes: string[];
  notes: string;
  last_sync_at?: string | null;
}

export interface NotificationPreferences {
  digest_enabled: boolean;
  digest_email: string;
  digest_frequency: string;
  alerts_enabled: boolean;
}

export interface TimelinePreferences {
  timezone: string;
  planning_horizon_days: number;
}

export interface OnboardingConfig {
  business_name: string;
  brand_name: string;
  industry: string;
  location: string;
  company_description: string;
  website_url: string;
  target_audience: string;
  primary_goals: string[];
  product_catalog: string[];
  target_persona: Persona;
  competitor_urls: string[];
  tracking_keywords: string[];
  notification_email: string;
  social_connections: SocialConnection[];
  notification_preferences?: NotificationPreferences | null;
  timeline_preferences?: TimelinePreferences | null;
}

export interface CompetitorSignal {
  competitor_name: string;
  highlights: string[];
  prices: string[];
  promotions: string[];
}

export interface ReviewSignal {
  reviewer: string;
  rating: number;
  text: string;
  date: string;
  reply_suggestion: string;
}

export interface MentionSignal {
  source: string;
  title: string;
  sentiment: string;
  engagement: string;
  detected_at: string;
}

export interface OpportunitySignal {
  platform: string;
  title: string;
  summary: string;
  value: string;
  deadline: string;
  action_label: string;
}

export interface AgentOutput {
  competitor_scout: CompetitorSignal[];
  review_guardian: ReviewSignal[];
  mention_tracker: MentionSignal[];
  opportunity_hunter: OpportunitySignal[];
}

export interface Digest {
  generated_at: string;
  headline: string;
  priorities: string[];
  opportunities: string[];
  risk_alerts: string[];
}

export interface StrategyPlan {
  generated_at: string;
  run_id?: string | null;
  market_summary: string;
  trend_signals: string[];
  product_moves: string[];
  channel_moves: string[];
  campaign_ideas: string[];
  owner_brief: string;
}

export interface TimelineItem {
  id: string;
  title: string;
  description: string;
  due_date: string;
  owner: string;
  status: TimelineStatus;
  priority: TimelinePriority;
  source: string;
  notes: string;
  created_at: string;
  updated_at: string;
}

export interface TimelinePayload {
  generated_at?: string | null;
  run_id?: string | null;
  items: TimelineItem[];
}

export interface DashboardPayload {
  persona: Persona;
  last_run_id?: string;
  last_updated?: string;
  output: AgentOutput;
  digest?: Digest;
  strategy?: StrategyPlan;
  timeline: TimelineItem[];
  metadata: {
    agency_report?: AgencyReport;
    headline?: string;
    focus?: string[];
    channels_connected?: number;
    channels_total?: number;
    timeline_items?: number;
    execution?: {
      digest_source?: string;
      duration_ms?: number;
      agent_runtime?: {
        mode?: string;
        tasks?: Record<string, { source?: string; duration_ms?: number; items?: number; error?: string | null }>;
      };
      notifications?: {
        sns_sent?: boolean;
      };
    };
  };
}

export interface AgencyAction {
  title: string;
  owner: string;
  due_date: string;
  impact: number;
  urgency: number;
  priority_score: number;
  source: string;
  source_kind?: string;
  reason: string;
  status: string;
}

export interface AgencyReport {
  generated_at: string;
  business: string;
  location: string;
  competitor_intelligence: {
    summary: string;
    pricing_changes: string[];
    new_offers: string[];
    keyword_targets: string[];
    website_changes: string[];
  };
  brand_health: {
    summary: string;
    sentiment_score: number;
    reviews: {
      positive: number;
      negative: number;
      total: number;
      recent: Array<{ reviewer: string; rating: number; summary: string; tone: string }>;
    };
    mentions: {
      positive: number;
      neutral: number;
      negative: number;
      total: number;
      recent: Array<{ source: string; title: string; sentiment: string; engagement: string }>;
    };
  };
  market_opportunities: {
    summary: string;
    grants_or_funding: string[];
    trending_topics: string[];
    competitor_gaps: string[];
    pipeline_size: number;
    opportunity_strength?: number;
  };
  action_plan: {
    summary: string;
    this_week: AgencyAction[];
    top_action?: AgencyAction | null;
  };
  scoring_profile?: {
    industry: string;
    profile_name: string;
    weights: { impact: number; urgency: number };
    confidence?: number;
    match_mode?: string;
    resolved_profile_key?: string;
    matched_on?: string;
  };
}

export interface RunResponse {
  run_id: string;
  started_at: string;
  finished_at: string;
  output: AgentOutput;
  digest: Digest;
  execution: {
    digest_source?: string;
    duration_ms?: number;
    agent_runtime?: {
      mode?: string;
      tasks?: Record<string, { source?: string; duration_ms?: number; items?: number; error?: string | null }>;
    };
    notifications?: {
      sns_sent?: boolean;
    };
  };
}

export interface RunTriggerResponse {
  status: "queued" | "completed";
  mode: string;
  message: string;
  run_id?: string | null;
  queued_at?: string | null;
  started_at?: string | null;
  finished_at?: string | null;
}

export interface RunSummary {
  run_id: string;
  started_at: string;
  finished_at: string;
  duration_ms: number;
  digest_source: string;
  agent_mode: string;
  signals_total: number;
  sns_sent: boolean;
  sns_reason: string;
}

export interface DeliveryStatusResponse {
  status: "active" | "pending_confirmation" | "disabled" | "error" | string;
  target_email: string;
  checked_at: string;
}

export interface TimelineCreateRequest {
  title: string;
  description: string;
  due_date: string;
  owner: string;
  priority: TimelinePriority;
  notes: string;
}

export interface TimelinePatchRequest {
  title?: string;
  description?: string;
  due_date?: string;
  owner?: string;
  status?: TimelineStatus;
  priority?: TimelinePriority;
  notes?: string;
}

export interface IntegrationStatus {
  provider: string;
  platform_name: string;
  configured: boolean;
  connected: boolean;
  account_handle: string;
  scopes: string[];
  last_connected_at?: string;
}

export interface IntegrationsResponse {
  items: IntegrationStatus[];
}

export interface OAuthStartResponse {
  provider: string;
  authorization_url: string;
}

export interface AuthUser {
  user_id: string;
  email: string;
  full_name: string;
  onboarding_completed: boolean;
}

export interface AuthSessionResponse {
  access_token: string;
  token_type: string;
  expires_in_seconds: number;
  user: AuthUser;
}

export interface SystemStatus {
  app_name: string;
  app_version: string;
  environment: string;
  agent_mode: string;
  storage_backend: string;
  bedrock_enabled: boolean;
  bedrock_model_id?: string;
  sns_enabled: boolean;
  scheduler_enabled: boolean;
  nova_act_configured: boolean;
  oauth_providers_configured?: Record<string, boolean>;
  api_key_required: boolean;
  current_user?: AuthUser;
}

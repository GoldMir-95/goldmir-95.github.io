/**
 * NEXA Platform SSOT TypeScript Contract (Sprint 1 / Phase 1 -> Phase 2)
 *
 * Canonical slug rule:
 *   - All SSOT entities use canonical slugs (e.g. "silver-palace").
 *   - Legacy short keys ("silver") are retained ONLY in `legacy_aliases`
 *     to preserve backward compatibility with existing localStorage keys
 *     (`nexa:codes:used`, `nexa:cal:games`).
 */

export type LocaleCode = "ko" | "en" | "zh-Hant";
export type LocaleSlug = "ko" | "en" | "zh-hant";
export type LocalizedText = Record<LocaleCode, string>;

export interface SourceRef {
  label_key?: string;
  label?: string;
  url: string;
  verified_at: string; // ISO 8601 date or datetime
}

export interface LocaleConfig {
  code: LocaleCode;
  url_slug: LocaleSlug;
  hreflang: string;
  og_locale: string;
  fallback: LocaleCode;
  is_default: boolean;
}

export interface LocalesDocument {
  schema_version: "1.0.0";
  default_language: LocaleCode;
  items: LocaleConfig[];
}

export interface GameExternalRefs {
  riot?: {
    game_key: "lol" | "tft";
    patch_channel: "live";
    ddragon_locale: string;
  };
  steam?: {
    app_id: number | null;
  };
  hoyo?: {
    game_biz: string;
  };
}

export interface GameEntity {
  id: string; // canonical slug (e.g. "silver-palace", "genshin", "ananta")
  kind: "game";
  legacy_aliases: {
    cal_key: string | null;
    code_key: string | null;
  };
  status: "live" | "upcoming" | "archived";
  release_date: string | null;
  genre_ids: string[];
  name: LocalizedText;
  short_name: LocalizedText;
  route_mode: "localized" | "legacy_root_migrating";
  available_locales: LocaleCode[];
  canonical_locale: LocaleCode; // computed non-looping default target
  legacy_root_path: string | null;
  game_data_dir: string | null; // references data/game-data/<slug> or data/games/<slug>
  capabilities: {
    has_hub: boolean;
    has_codes: boolean;
    has_events: boolean;
    has_tasks: boolean;
    has_guides: boolean;
  };
  reset_policy?: {
    timezone: string;
    daily_reset_hour_kst: number;
    weekly_reset_day: number; // 1=Mon ... 7=Sun
    regions?: Record<string, { daily_reset_hour_utc: number }>;
  };
  external_refs?: GameExternalRefs; // Phase 2 API priority: Riot -> Steam -> HoYo
  cover_image_path: string;
  verified_at: string;
}

export interface GamesDocument {
  schema_version: "1.0.0";
  updated_at: string;
  items: GameEntity[];
}

export interface ToolEntity {
  id: "codes" | "calendar" | "my" | "feed";
  kind: "tool";
  name: LocalizedText;
  available_locales: LocaleCode[];
  canonical_locale: LocaleCode;
  legacy_root_path: string;
  storage_keys: string[];
  verified_at: string;
}

export interface ToolsDocument {
  schema_version: "1.0.0";
  updated_at: string;
  items: ToolEntity[];
}

export type EventCategory = "maintenance" | "patch" | "release" | "event" | "deadline" | "banner" | "code" | "season";

export interface GameEvent {
  id: string;
  game_id: string; // FK -> GameEntity.id (canonical slug)
  category: EventCategory;
  title: string;
  short_title: string;
  starts_at: string; // ISO 8601 (+09:00) or YYYY-MM-DD
  ends_at: string | null;
  time_precision: "exact" | "date_only" | "tbd";
  status: "scheduled" | "ongoing" | "ended" | "cancelled";
  sources: SourceRef[];
}

export interface EventsDocument {
  schema_version: "1.0.0";
  updated_at: string;
  timezone: "Asia/Seoul";
  items: GameEvent[];
}

export type CodeVerificationStatus =
  | "official_active"
  | "user_reported_success"
  | "unverified"
  | "verifying_expiry"
  | "expired";

export interface RedeemCode {
  id: string; // "{code_key}:{code}" for backward compatibility with nexa:codes:used
  game_id: string; // FK -> GameEntity.id (canonical slug)
  code_key: string; // legacy code prefix (e.g. "silver" for "silver-palace")
  code: string;
  reward: string;
  status: CodeVerificationStatus;
  expires_at: string | null;
  expiry_precision: "exact" | "date_only" | "unknown";
  note: string;
  sources: SourceRef[];
}

export interface RedeemCodesDocument {
  schema_version: "1.0.0";
  verified_at: string;
  metric_definitions: {
    active_all: string;
    official_unused: string;
  };
  items: RedeemCode[];
}

export interface GuideIndexEntry {
  slug: string;
  game_id: string | null; // FK -> GameEntity.id or null for platform-wide guides
  category: string;
  title: LocalizedText;
  available_locales: LocaleCode[];
  canonical_locale: LocaleCode;
  updated_at: string;
  sources: SourceRef[];
}

export interface GuidesIndexDocument {
  schema_version: "1.0.0";
  updated_at: string;
  items: GuideIndexEntry[];
}

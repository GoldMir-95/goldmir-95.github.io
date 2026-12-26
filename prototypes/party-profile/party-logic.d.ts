/** 145-B party-logic.js 타입 계약 (운영 미노출 프로토타입). */
export interface PartyPost {
  id: string; game: string; server: string; purpose: string;
  mic: boolean; title: string; authorId: string;
  createdAt: number; expiresAt: number;
}
export interface PartyFilters {
  game?: string; server?: string; purpose?: string;
  mic?: "any" | "on" | "off";
  expiresWithinMin?: number | null;
  favoritesOnly?: boolean; favoriteGames?: string[];
}
export interface ModerationState { reportedIds: string[]; blockedAuthorIds: string[] }
export interface RoutineGame { slug: string; label: string; href: string }
export interface ProfileView {
  routine: RoutineGame[]; favoriteGames: string[];
  myActivePosts: PartyPost[]; blockedCount: number;
  quickFilter: PartyFilters;
}
export const PURPOSES: string[];
export const PURPOSE_LABELS: Record<string, string>;
export const TTL_OPTIONS_MIN: number[];
export const TITLE_MAX: number;
export const ROUTINE_MAX: number;
export function isExpired(post: PartyPost, now: number): boolean;
export function nextExpiryMs(posts: PartyPost[], now: number): number | null;
export function remainingLabel(post: PartyPost, now: number): string;
export function createModerationState(): ModerationState;
export function reportPost(state: ModerationState, postId: string): ModerationState;
export function undoReport(state: ModerationState, postId: string): ModerationState;
export function blockAuthor(state: ModerationState, authorId: string): ModerationState;
export function unblockAuthor(state: ModerationState, authorId: string): ModerationState;
export function isHiddenByModeration(post: PartyPost, state?: ModerationState): boolean;
export function filterPosts(posts: PartyPost[], filters: PartyFilters, now: number, moderation?: ModerationState): PartyPost[];
export function filterOptions(posts: PartyPost[], now: number, moderation?: ModerationState): { games: string[]; servers: string[]; purposes: string[] };
export function validateCreateInput(input: { title: string; game: string; server?: string; purpose: string; mic: boolean; ttlMin?: number }, now: number):
  | { ok: true; draft: Omit<PartyPost, "id" | "authorId"> }
  | { ok: false; reason: string };
export function buildProfileView(opts: { games: RoutineGame[]; favorites: string[]; posts: PartyPost[]; myAuthorId: string; now: number; moderation?: ModerationState }): ProfileView;

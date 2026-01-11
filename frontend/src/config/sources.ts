/**
 * Data source configuration for Continuum.
 * Defines all available and coming-soon data sources organized by category.
 */

/**
 * Source category type defining the available categories for data sources.
 */
export type SourceCategory =
  | "communication"
  | "productivity"
  | "social_professional"
  | "health_fitness"
  | "media"
  | "manual";

/**
 * Configuration for a single data source.
 */
export interface SourceConfig {
  /** Unique identifier for the source */
  id: string;
  /** Display name for the source */
  name: string;
  /** Brief description of what data this source provides */
  description: string;
  /** Category this source belongs to */
  category: SourceCategory;
  /** Provider company/service (e.g., "google", "microsoft", "apple") */
  provider: string;
  /** Tailwind color class for the icon background (e.g., "blue-500", "red-500") */
  iconColor: string;
  /** Whether this source is currently available for connection */
  available: boolean;
  /** The backend source type identifier (matches DataSource.sourceType) */
  sourceType: string;
}

/**
 * Category metadata for display purposes.
 */
export interface CategoryInfo {
  /** Display title for the category */
  title: string;
  /** Brief description of sources in this category */
  description: string;
}

/**
 * Category metadata keyed by SourceCategory.
 */
export const SOURCE_CATEGORIES: Record<SourceCategory, CategoryInfo> = {
  communication: {
    title: "Communication",
    description: "Email, messaging, and chat platforms",
  },
  productivity: {
    title: "Productivity",
    description: "Notes, tasks, and document management",
  },
  social_professional: {
    title: "Social & Professional",
    description: "Social networks and professional platforms",
  },
  health_fitness: {
    title: "Health & Fitness",
    description: "Health tracking and fitness apps",
  },
  media: {
    title: "Media",
    description: "Music, books, and entertainment",
  },
  manual: {
    title: "Manual Input",
    description: "Add your own notes and context directly",
  },
};

/**
 * All data sources available in Continuum.
 * Available sources can be connected; others show as "Coming Soon".
 */
export const SOURCES: SourceConfig[] = [
  // Communication
  {
    id: "gmail",
    name: "Gmail",
    description: "Import emails, contacts, and communication patterns",
    category: "communication",
    provider: "google",
    iconColor: "red-500",
    available: true,
    sourceType: "google_gmail",
  },
  {
    id: "google_calendar",
    name: "Google Calendar",
    description: "Sync events, meetings, and scheduling data",
    category: "communication",
    provider: "google",
    iconColor: "blue-500",
    available: true,
    sourceType: "google_calendar",
  },
  {
    id: "google_contacts",
    name: "Google Contacts",
    description: "Import your contact list and relationships",
    category: "communication",
    provider: "google",
    iconColor: "green-500",
    available: true,
    sourceType: "google_contacts",
  },
  {
    id: "outlook",
    name: "Outlook",
    description: "Microsoft email and calendar integration",
    category: "communication",
    provider: "microsoft",
    iconColor: "blue-600",
    available: false,
    sourceType: "outlook",
  },
  {
    id: "slack",
    name: "Slack",
    description: "Workspace messages and channel history",
    category: "communication",
    provider: "slack",
    iconColor: "purple-500",
    available: false,
    sourceType: "slack",
  },
  {
    id: "discord",
    name: "Discord",
    description: "Server messages and DM history",
    category: "communication",
    provider: "discord",
    iconColor: "indigo-500",
    available: false,
    sourceType: "discord",
  },
  {
    id: "whatsapp",
    name: "WhatsApp",
    description: "Chat exports and message history",
    category: "communication",
    provider: "whatsapp",
    iconColor: "green-500",
    available: false,
    sourceType: "whatsapp",
  },
  {
    id: "telegram",
    name: "Telegram",
    description: "Chat exports and channel data",
    category: "communication",
    provider: "telegram",
    iconColor: "sky-500",
    available: false,
    sourceType: "telegram",
  },

  // Productivity
  {
    id: "notion",
    name: "Notion",
    description: "Notes, wikis, and workspace content",
    category: "productivity",
    provider: "notion",
    iconColor: "neutral-900",
    available: false,
    sourceType: "notion",
  },
  {
    id: "obsidian",
    name: "Obsidian",
    description: "Personal knowledge base and notes",
    category: "productivity",
    provider: "obsidian",
    iconColor: "violet-500",
    available: false,
    sourceType: "obsidian",
  },
  {
    id: "apple_notes",
    name: "Apple Notes",
    description: "iCloud notes and shared content",
    category: "productivity",
    provider: "apple",
    iconColor: "yellow-500",
    available: false,
    sourceType: "apple_notes",
  },
  {
    id: "todoist",
    name: "Todoist",
    description: "Tasks, projects, and productivity data",
    category: "productivity",
    provider: "todoist",
    iconColor: "red-500",
    available: false,
    sourceType: "todoist",
  },
  {
    id: "asana",
    name: "Asana",
    description: "Project management and task tracking",
    category: "productivity",
    provider: "asana",
    iconColor: "rose-500",
    available: false,
    sourceType: "asana",
  },
  {
    id: "dropbox",
    name: "Dropbox",
    description: "File metadata and sharing activity",
    category: "productivity",
    provider: "dropbox",
    iconColor: "blue-500",
    available: false,
    sourceType: "dropbox",
  },
  {
    id: "google_drive",
    name: "Google Drive",
    description: "Documents, sheets, and file metadata",
    category: "productivity",
    provider: "google",
    iconColor: "amber-500",
    available: false,
    sourceType: "google_drive",
  },

  // Social & Professional
  {
    id: "linkedin",
    name: "LinkedIn",
    description: "Professional profile, connections, and work history",
    category: "social_professional",
    provider: "linkedin",
    iconColor: "blue-700",
    available: true,
    sourceType: "linkedin_import",
  },
  {
    id: "github",
    name: "GitHub",
    description: "Repositories, contributions, and activity",
    category: "social_professional",
    provider: "github",
    iconColor: "neutral-900",
    available: false,
    sourceType: "github",
  },
  {
    id: "twitter",
    name: "X (Twitter)",
    description: "Tweets, likes, and social connections",
    category: "social_professional",
    provider: "twitter",
    iconColor: "neutral-900",
    available: false,
    sourceType: "twitter",
  },
  {
    id: "facebook",
    name: "Facebook",
    description: "Posts, friends, and activity history",
    category: "social_professional",
    provider: "facebook",
    iconColor: "blue-600",
    available: false,
    sourceType: "facebook",
  },
  {
    id: "instagram",
    name: "Instagram",
    description: "Photos, stories, and interactions",
    category: "social_professional",
    provider: "instagram",
    iconColor: "pink-500",
    available: false,
    sourceType: "instagram",
  },

  // Health & Fitness
  {
    id: "apple_health",
    name: "Apple Health",
    description: "Health metrics, workouts, and wellness data",
    category: "health_fitness",
    provider: "apple",
    iconColor: "red-500",
    available: false,
    sourceType: "apple_health",
  },
  {
    id: "fitbit",
    name: "Fitbit",
    description: "Activity, sleep, and fitness tracking",
    category: "health_fitness",
    provider: "fitbit",
    iconColor: "teal-500",
    available: false,
    sourceType: "fitbit",
  },
  {
    id: "strava",
    name: "Strava",
    description: "Running, cycling, and workout activities",
    category: "health_fitness",
    provider: "strava",
    iconColor: "orange-500",
    available: false,
    sourceType: "strava",
  },

  // Media
  {
    id: "spotify",
    name: "Spotify",
    description: "Listening history and music preferences",
    category: "media",
    provider: "spotify",
    iconColor: "green-500",
    available: false,
    sourceType: "spotify",
  },
  {
    id: "goodreads",
    name: "Goodreads",
    description: "Reading list, reviews, and book preferences",
    category: "media",
    provider: "goodreads",
    iconColor: "amber-700",
    available: false,
    sourceType: "goodreads",
  },
  {
    id: "youtube",
    name: "YouTube",
    description: "Watch history and subscriptions",
    category: "media",
    provider: "google",
    iconColor: "red-600",
    available: false,
    sourceType: "youtube",
  },

  // Manual Input
  {
    id: "manual_notes",
    name: "Manual Notes",
    description: "Add personal context, notes, and information directly",
    category: "manual",
    provider: "manual",
    iconColor: "primary",
    available: true,
    sourceType: "manual_notes",
  },
];

/**
 * Groups sources by their category.
 * @returns An object with category keys and arrays of SourceConfig as values.
 */
export function getSourcesByCategory(): Record<SourceCategory, SourceConfig[]> {
  const grouped: Record<SourceCategory, SourceConfig[]> = {
    communication: [],
    productivity: [],
    social_professional: [],
    health_fitness: [],
    media: [],
    manual: [],
  };

  for (const source of SOURCES) {
    grouped[source.category].push(source);
  }

  return grouped;
}

/**
 * Get a source by its ID.
 * @param id The source ID to find.
 * @returns The SourceConfig or undefined if not found.
 */
export function getSourceById(id: string): SourceConfig | undefined {
  return SOURCES.find((source) => source.id === id);
}

/**
 * Get a source by its backend source type.
 * @param sourceType The backend sourceType to find.
 * @returns The SourceConfig or undefined if not found.
 */
export function getSourceByType(sourceType: string): SourceConfig | undefined {
  return SOURCES.find((source) => source.sourceType === sourceType);
}

/**
 * Get all available (connectable) sources.
 * @returns Array of available SourceConfig objects.
 */
export function getAvailableSources(): SourceConfig[] {
  return SOURCES.filter((source) => source.available);
}

/**
 * Get all coming soon sources.
 * @returns Array of coming soon SourceConfig objects.
 */
export function getComingSoonSources(): SourceConfig[] {
  return SOURCES.filter((source) => !source.available);
}

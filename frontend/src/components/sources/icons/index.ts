/**
 * SVG icon components for data source providers.
 * Each icon accepts className prop for sizing and styling.
 */

// Export types
export type { IconProps } from "./types";

// Export individual icons
export { GoogleIcon } from "./GoogleIcon";
export { MicrosoftIcon } from "./MicrosoftIcon";
export { SlackIcon } from "./SlackIcon";
export { DiscordIcon } from "./DiscordIcon";
export { WhatsAppIcon } from "./WhatsAppIcon";
export { TelegramIcon } from "./TelegramIcon";
export { NotionIcon } from "./NotionIcon";
export { ObsidianIcon } from "./ObsidianIcon";
export { AppleIcon } from "./AppleIcon";
export { TodoistIcon } from "./TodoistIcon";
export { AsanaIcon } from "./AsanaIcon";
export { DropboxIcon } from "./DropboxIcon";
export { LinkedInIcon } from "./LinkedInIcon";
export { GitHubIcon } from "./GitHubIcon";
export { TwitterIcon } from "./TwitterIcon";
export { FacebookIcon } from "./FacebookIcon";
export { InstagramIcon } from "./InstagramIcon";
export { FitbitIcon } from "./FitbitIcon";
export { StravaIcon } from "./StravaIcon";
export { SpotifyIcon } from "./SpotifyIcon";
export { GoodreadsIcon } from "./GoodreadsIcon";
export { YouTubeIcon } from "./YouTubeIcon";
export { ManualIcon } from "./ManualIcon";
export { GenericSourceIcon } from "./GenericSourceIcon";

// Import icons for the map
import type { IconProps } from "./types";
import { GoogleIcon } from "./GoogleIcon";
import { MicrosoftIcon } from "./MicrosoftIcon";
import { SlackIcon } from "./SlackIcon";
import { DiscordIcon } from "./DiscordIcon";
import { WhatsAppIcon } from "./WhatsAppIcon";
import { TelegramIcon } from "./TelegramIcon";
import { NotionIcon } from "./NotionIcon";
import { ObsidianIcon } from "./ObsidianIcon";
import { AppleIcon } from "./AppleIcon";
import { TodoistIcon } from "./TodoistIcon";
import { AsanaIcon } from "./AsanaIcon";
import { DropboxIcon } from "./DropboxIcon";
import { LinkedInIcon } from "./LinkedInIcon";
import { GitHubIcon } from "./GitHubIcon";
import { TwitterIcon } from "./TwitterIcon";
import { FacebookIcon } from "./FacebookIcon";
import { InstagramIcon } from "./InstagramIcon";
import { FitbitIcon } from "./FitbitIcon";
import { StravaIcon } from "./StravaIcon";
import { SpotifyIcon } from "./SpotifyIcon";
import { GoodreadsIcon } from "./GoodreadsIcon";
import { YouTubeIcon } from "./YouTubeIcon";
import { ManualIcon } from "./ManualIcon";
import { GenericSourceIcon } from "./GenericSourceIcon";

/**
 * Map of provider names to icon components.
 * Use this to get the appropriate icon for a source.
 */
export const SourceIconMap: Record<string, React.FC<IconProps>> = {
  google: GoogleIcon,
  microsoft: MicrosoftIcon,
  slack: SlackIcon,
  discord: DiscordIcon,
  whatsapp: WhatsAppIcon,
  telegram: TelegramIcon,
  notion: NotionIcon,
  obsidian: ObsidianIcon,
  apple: AppleIcon,
  todoist: TodoistIcon,
  asana: AsanaIcon,
  dropbox: DropboxIcon,
  linkedin: LinkedInIcon,
  github: GitHubIcon,
  twitter: TwitterIcon,
  facebook: FacebookIcon,
  instagram: InstagramIcon,
  fitbit: FitbitIcon,
  strava: StravaIcon,
  spotify: SpotifyIcon,
  goodreads: GoodreadsIcon,
  youtube: YouTubeIcon,
  manual: ManualIcon,
};

/**
 * Get the appropriate icon component for a provider.
 * Falls back to GenericSourceIcon if no matching icon is found.
 *
 * @param provider - The provider name from SourceConfig
 * @returns The icon component for the provider
 */
export function getSourceIcon(provider: string): React.FC<IconProps> {
  return SourceIconMap[provider] ?? GenericSourceIcon;
}

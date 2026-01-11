# PRD: Data Sources Page Redesign

## Introduction

Redesign the Data Sources page to replace placeholder "Simulate Connect" buttons with a production-ready UI. The page will organize data sources by category (Communication, Productivity, Social, Health, Media, Manual), use real OAuth flows for available integrations, and show "Coming Soon" badges for planned but unimplemented sources. This gives users a clear view of what's available now and what's coming, while providing a polished connection experience.

## Goals

- Replace "Simulate Connect" placeholder buttons with real "Connect" functionality
- Organize 25+ data sources into 6 logical categories
- Wire up existing OAuth hooks (Google) and import flows (LinkedIn, Manual Notes)
- Show "Coming Soon" state for unimplemented sources (disabled, no interaction)
- Allow users to disconnect connected sources
- Display both inline connection status on cards AND a summary list of connected sources
- Create reusable components for future source additions

## User Stories

### US-001: Create source configuration data
**Description:** As a developer, I need a central configuration file defining all data sources so the UI can render them dynamically.

**Acceptance Criteria:**
- [ ] Create `/frontend/src/config/sources.ts`
- [ ] Define `SourceConfig` interface with: id, name, description, category, provider, iconColor, available, sourceType
- [ ] Define `SourceCategory` type: communication, productivity, social_professional, health_fitness, media, manual
- [ ] Define `SOURCE_CATEGORIES` object with title and description for each category
- [ ] Define `SOURCES` array with all 25+ sources (5 available, rest coming soon)
- [ ] Export helper function `getSourcesByCategory()` that groups sources
- [ ] npm run typecheck passes

### US-002: Create provider icon components
**Description:** As a developer, I need SVG icon components for each data source provider so cards display recognizable branding.

**Acceptance Criteria:**
- [ ] Create `/frontend/src/components/sources/SourceIcons.tsx`
- [ ] Add SVG icons for: Google, Microsoft, Slack, Discord, WhatsApp, Notion, Obsidian, Apple, Todoist, Asana, Dropbox, LinkedIn, GitHub, Twitter/X, Fitbit, Strava, Spotify, Goodreads
- [ ] Each icon is a React component accepting className prop for sizing
- [ ] Use official brand colors where appropriate
- [ ] Fallback generic icon for sources without custom icon
- [ ] npm run typecheck passes

### US-003: Create reusable SourceCard component
**Description:** As a user, I want to see data source cards that clearly show the source name, description, and connection status so I know what I can connect.

**Acceptance Criteria:**
- [ ] Create `/frontend/src/components/sources/SourceCard.tsx`
- [ ] Card displays: icon, source name, description, provider badge
- [ ] Three visual states: available (shows "Connect" button), connected (shows sync status + "Disconnect"), coming_soon (grayed out, disabled)
- [ ] Connected state shows: green "Connected" badge, last sync time, sync status (syncing/completed/error)
- [ ] Coming soon state: muted colors, "Coming Soon" badge, no click interaction
- [ ] Card has hover state for available sources
- [ ] Accepts `onConnect` and `onDisconnect` callback props
- [ ] npm run typecheck passes
- [ ] Verify in browser using dev-browser skill

### US-004: Create SourceCategorySection component
**Description:** As a user, I want data sources organized into clear categories so I can quickly find what I'm looking for.

**Acceptance Criteria:**
- [ ] Create `/frontend/src/components/sources/SourceCategorySection.tsx`
- [ ] Displays category title and description
- [ ] Contains a responsive grid of children (1 col mobile, 2 cols tablet, 3 cols desktop)
- [ ] Consistent spacing between sections
- [ ] npm run typecheck passes
- [ ] Verify in browser using dev-browser skill

### US-005: Create Google services selection modal
**Description:** As a user, I want to choose which Google services to connect (Gmail, Calendar, Contacts) before being redirected to Google OAuth so I have control over what data I share.

**Acceptance Criteria:**
- [ ] Create `/frontend/src/components/sources/GoogleServicesModal.tsx`
- [ ] Modal displays checkboxes for: Gmail, Calendar, Contacts
- [ ] Each service shows name and brief description
- [ ] Already-connected services appear checked and disabled
- [ ] "Connect with Google" button triggers OAuth with selected services
- [ ] Button disabled if no new services selected
- [ ] Loading state shows "Redirecting to Google..." with spinner
- [ ] Uses existing `useGoogleOAuth` hook from `use-onboarding.ts`
- [ ] npm run typecheck passes
- [ ] Verify in browser using dev-browser skill

### US-006: Create LinkedIn import modal
**Description:** As a user, I want to paste my LinkedIn data export so Continuum can learn about my professional background.

**Acceptance Criteria:**
- [ ] Create `/frontend/src/components/sources/LinkedInImportModal.tsx`
- [ ] Modal has tabs/toggle for import type: "Profile" or "Connections"
- [ ] Instructions section explaining how to export data from LinkedIn
- [ ] Textarea for pasting exported content
- [ ] "Import" button with loading state
- [ ] Success toast on completion
- [ ] Error display if import fails
- [ ] Uses existing `useLinkedInImport` hook
- [ ] npm run typecheck passes
- [ ] Verify in browser using dev-browser skill

### US-007: Create Manual Notes modal
**Description:** As a user, I want to add personal notes and context manually so Continuum knows things that aren't in my connected services.

**Acceptance Criteria:**
- [ ] Create `/frontend/src/components/sources/ManualNotesModal.tsx`
- [ ] Textarea with placeholder suggesting what to include (background, preferences, etc.)
- [ ] "Add Notes" button with loading state
- [ ] Success toast on completion
- [ ] Uses existing `useManualNotes` hook
- [ ] npm run typecheck passes
- [ ] Verify in browser using dev-browser skill

### US-008: Create barrel export for source components
**Description:** As a developer, I want a single import point for all source components.

**Acceptance Criteria:**
- [ ] Create `/frontend/src/components/sources/index.ts`
- [ ] Export all components: SourceCard, SourceCategorySection, SourceIcons, GoogleServicesModal, LinkedInImportModal, ManualNotesModal
- [ ] npm run typecheck passes

### US-009: Rewrite sources page with category sections
**Description:** As a user, I want to see all available and coming data sources organized by category on the Data Sources page.

**Acceptance Criteria:**
- [ ] Rewrite `/frontend/src/pages/sources.tsx`
- [ ] Hero section with title "Data Sources" and description
- [ ] 6 category sections rendered from config: Communication, Productivity, Social & Professional, Health & Fitness, Media, Manual Input
- [ ] Each category contains SourceCard components for its sources
- [ ] Available sources (Gmail, Calendar, Contacts, LinkedIn, Manual Notes) show "Connect" button
- [ ] Coming soon sources show disabled state with "Coming Soon" badge
- [ ] Remove old "Simulate Connect" code entirely
- [ ] npm run typecheck passes
- [ ] Verify in browser using dev-browser skill

### US-010: Wire up Google OAuth connection flow
**Description:** As a user, I want to click "Connect" on Gmail/Calendar/Contacts and be taken through the real Google OAuth flow.

**Acceptance Criteria:**
- [ ] Clicking Gmail, Calendar, or Contacts card opens GoogleServicesModal
- [ ] Modal pre-selects the clicked service
- [ ] "Connect with Google" redirects to Google OAuth
- [ ] On return, URL params indicate success/failure
- [ ] Success: refetch sources, show success toast, clear URL params
- [ ] Failure: show error toast
- [ ] Connected Google services update card state to "connected"
- [ ] npm run typecheck passes
- [ ] Verify in browser using dev-browser skill

### US-011: Wire up LinkedIn import flow
**Description:** As a user, I want to click "Connect" on LinkedIn and paste my data export to import my professional profile.

**Acceptance Criteria:**
- [ ] Clicking LinkedIn card opens LinkedInImportModal
- [ ] Pasting content and clicking Import triggers `useLinkedInImport` mutation
- [ ] On success: close modal, refetch sources, show success toast
- [ ] LinkedIn card updates to "connected" state
- [ ] npm run typecheck passes
- [ ] Verify in browser using dev-browser skill

### US-012: Wire up Manual Notes flow
**Description:** As a user, I want to click "Add Source" on Manual Notes and type personal context.

**Acceptance Criteria:**
- [ ] Clicking Manual Notes card opens ManualNotesModal
- [ ] Entering text and clicking Add triggers `useManualNotes` mutation
- [ ] On success: close modal, refetch sources, show success toast
- [ ] Manual Notes card updates to "connected" state
- [ ] npm run typecheck passes
- [ ] Verify in browser using dev-browser skill

### US-013: Display connected sources summary list
**Description:** As a user, I want to see a summary list of all my connected sources at the bottom of the page so I can quickly review what's connected.

**Acceptance Criteria:**
- [ ] "Connected Sources" section at bottom of page
- [ ] Lists all connected sources with: icon, name, connection date, last sync time, sync status badge
- [ ] Each row has "Disconnect" button (visible on hover or always visible on mobile)
- [ ] Empty state message when no sources connected
- [ ] Loading state while fetching sources
- [ ] npm run typecheck passes
- [ ] Verify in browser using dev-browser skill

### US-014: Implement disconnect functionality
**Description:** As a user, I want to disconnect a data source so I can remove access if I no longer want Continuum to use that data.

**Acceptance Criteria:**
- [ ] "Disconnect" button appears on connected source cards and in summary list
- [ ] Clicking shows confirmation dialog: "Disconnect [Source Name]? This will remove access to this data source."
- [ ] Confirming calls disconnect API endpoint
- [ ] On success: refetch sources, show success toast, card returns to "available" state
- [ ] On error: show error toast
- [ ] npm run typecheck passes
- [ ] Verify in browser using dev-browser skill

### US-015: Ensure responsive layout
**Description:** As a user, I want the Data Sources page to work well on mobile, tablet, and desktop.

**Acceptance Criteria:**
- [ ] Mobile (< 640px): Single column grid, full-width cards
- [ ] Tablet (640-1024px): 2 column grid
- [ ] Desktop (> 1024px): 3 column grid
- [ ] Category sections stack vertically on all sizes
- [ ] Modals are responsive and usable on mobile
- [ ] Connected sources list scrolls horizontally on small screens if needed
- [ ] npm run typecheck passes
- [ ] Verify in browser using dev-browser skill at multiple viewport sizes

## Functional Requirements

- FR-1: Page displays 6 category sections: Communication, Productivity, Social & Professional, Health & Fitness, Media, Manual Input
- FR-2: Each category contains source cards defined in central config
- FR-3: Available sources (Gmail, Calendar, Contacts, LinkedIn, Manual Notes) display "Connect" button
- FR-4: Coming soon sources display disabled state with "Coming Soon" badge and no click interaction
- FR-5: Clicking a Google source (Gmail/Calendar/Contacts) opens service selection modal
- FR-6: Google modal allows selecting multiple services before OAuth redirect
- FR-7: OAuth callback updates source status and shows toast notification
- FR-8: Clicking LinkedIn opens import modal with paste textarea
- FR-9: Clicking Manual Notes opens notes input modal
- FR-10: Connected sources show sync status badge (syncing/completed/error) and last sync time
- FR-11: Connected sources display "Disconnect" button
- FR-12: Disconnect requires confirmation before removing source
- FR-13: Connected sources summary list appears at bottom of page
- FR-14: Page is responsive across mobile, tablet, and desktop viewports

## Non-Goals

- No backend implementation for "Coming Soon" sources (UI only)
- No new OAuth integrations (use existing Google OAuth only)
- No sync trigger functionality (only display sync status)
- No source-specific settings or configuration
- No data preview or management per source
- No waitlist or notification signup for coming soon sources

## Design Considerations

- Follow existing card patterns from `frontend/src/components/onboarding/GoogleSourceCard.tsx`
- Use shadcn/ui components: Card, Dialog, Button, Badge, Checkbox
- Use Tailwind CSS for responsive grid layouts
- Provider icons should use official brand colors where possible
- "Coming Soon" sources should be visually muted but still recognizable
- Consistent spacing using Tailwind spacing scale (gap-4, space-y-6, etc.)

## Technical Considerations

- Reuse existing hooks: `useGoogleOAuth`, `useLinkedInImport`, `useManualNotes`, `useSources` from `use-onboarding.ts` and `use-continuum.ts`
- Source configuration should be easily extensible for adding new sources
- Google OAuth callback handling via URL search params (already implemented pattern)
- All API calls use existing `integrationsApi` from `lib/api.ts`
- Disconnect may require new API endpoint if not already implemented

## Success Metrics

- Users can connect Google services in < 3 clicks (click card → select services → click connect)
- Page clearly communicates which sources are available vs coming soon
- Zero "Simulate" or placeholder text visible to users
- All available integrations (Gmail, Calendar, Contacts, LinkedIn, Manual Notes) functional
- Page renders correctly on mobile, tablet, and desktop

## Open Questions

- Does the backend `/integrations/{source_id}` DELETE endpoint exist for disconnect functionality?
- Should we track/store user interest in "Coming Soon" sources for prioritization?
- Should connected sources in the summary list be sortable or filterable?

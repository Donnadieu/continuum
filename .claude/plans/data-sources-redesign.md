# Data Sources Page Redesign

## Goal
Fix the Data Sources page UX: replace "Simulate Connect" placeholders with proper UI, organize sources by category, and add all planned data sources with "Coming Soon" badges for unimplemented ones.

## Current Problems
- Buttons say "Simulate Connect" (dev placeholder text)
- Clicking injects fake data instead of triggering real OAuth
- No organization by category
- Missing many planned data sources

## Solution Overview
- Use existing `useGoogleOAuth` hook for real OAuth flow
- Create reusable `SourceCard` component
- Organize by category sections: Communication, Productivity, Social, Health, Media, Manual
- Show "Coming Soon" badge for unimplemented sources

---

## Files to Create

### 1. `/frontend/src/config/sources.ts`
Central configuration for all data sources:
- Source definitions with id, name, description, category, provider, available flag
- Category definitions with titles
- Maps sourceType to backend values

### 2. `/frontend/src/components/sources/SourceCard.tsx`
Reusable card component:
- Props: name, description, icon, status (available/connected/coming_soon), syncStatus
- "Connect" button or "Coming Soon" badge based on availability
- Connected state shows sync status badge

### 3. `/frontend/src/components/sources/SourceCategorySection.tsx`
Section wrapper with category header styling

### 4. `/frontend/src/components/sources/SourceIcons.tsx`
SVG icons for providers (Google, Slack, Notion, etc.)

### 5. `/frontend/src/components/sources/GoogleServicesModal.tsx`
Modal for selecting Google services (Gmail, Calendar, Contacts) before OAuth

### 6. `/frontend/src/components/sources/LinkedInImportModal.tsx`
Modal with paste textarea for LinkedIn data import

### 7. `/frontend/src/components/sources/ManualNotesModal.tsx`
Modal for adding manual notes

### 8. `/frontend/src/components/sources/index.ts`
Barrel export for all components

---

## Files to Modify

### `/frontend/src/pages/sources.tsx`
Complete rewrite:
- Import hooks: `useGoogleOAuth`, `useLinkedInImport`, `useManualNotes`, `useSources`
- Group sources by category from config
- Render category sections with source cards
- Handle OAuth callback via URL params
- Wire up connect buttons to real OAuth/import flows

---

## Data Sources to Include

**Communication**
- Gmail (available)
- Outlook (coming soon)
- Slack (coming soon)
- Discord (coming soon)
- WhatsApp (coming soon)

**Productivity**
- Google Calendar (available)
- Outlook Calendar (coming soon)
- Google Contacts (available)
- Notion (coming soon)
- Obsidian (coming soon)
- Apple Notes (coming soon)
- Todoist (coming soon)
- Asana (coming soon)
- Google Drive (coming soon)
- Dropbox (coming soon)

**Social & Professional**
- LinkedIn (available - manual import)
- GitHub (coming soon)
- X/Twitter (coming soon)

**Health & Fitness**
- Apple Health (coming soon)
- Fitbit (coming soon)
- Strava (coming soon)

**Media**
- Spotify (coming soon)
- Goodreads (coming soon)

**Manual**
- Manual Notes (available)
- File Upload (coming soon)

---

## Implementation Order

1. Create `/frontend/src/config/sources.ts` - source definitions
2. Create `/frontend/src/components/sources/SourceIcons.tsx` - provider icons
3. Create `/frontend/src/components/sources/SourceCard.tsx` - reusable card
4. Create `/frontend/src/components/sources/SourceCategorySection.tsx` - section wrapper
5. Create modals: GoogleServicesModal, LinkedInImportModal, ManualNotesModal
6. Create `/frontend/src/components/sources/index.ts` - barrel export
7. Rewrite `/frontend/src/pages/sources.tsx` - main page

---

## Key Patterns to Follow

**From existing code:**
- `frontend/src/components/onboarding/GoogleSourceCard.tsx` - OAuth flow pattern
- `frontend/src/components/onboarding/LinkedInSourceCard.tsx` - import modal pattern
- `frontend/src/hooks/use-onboarding.ts` - hooks to reuse (useGoogleOAuth, etc.)

**OAuth callback handling:**
```tsx
useEffect(() => {
  const params = new URLSearchParams(window.location.search);
  if (params.get("google_connected") === "true") {
    window.history.replaceState({}, "", "/sources");
    refetchSources();
    toast({ title: "Google Connected" });
  }
}, []);
```

---

## Verification

1. **Visual check**: Navigate to /sources, verify category sections display correctly
2. **Connect Gmail**: Click Gmail card → select services → verify OAuth redirect works
3. **Coming Soon**: Click a "Coming Soon" source → verify it shows disabled state
4. **Connected state**: After OAuth, verify source shows "Connected" with sync status
5. **LinkedIn import**: Click LinkedIn → paste data → verify import works
6. **Manual notes**: Click Manual Notes → add text → verify it saves
7. **Responsive**: Check mobile/tablet layouts

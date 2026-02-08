/**
 * Frontend types for Continuum API
 * These match the FastAPI backend schemas
 */

// User types
export interface User {
  id: string;
  email: string;
  displayName?: string | null;
  createdAt: string;
  updatedAt: string;
}

// Source types (raw data ingested)
export interface Source {
  id: number;
  userId: string;
  type: 'email' | 'calendar' | 'linkedin' | 'note';
  externalId?: string | null;
  content: string;
  metadata?: Record<string, unknown> | null;
  createdAt: string;
}

// Fact types (extracted knowledge)
export interface Fact {
  id: string;  // UUID
  userId: string;
  content: string;
  category?: 'person' | 'company' | 'project' | 'preference' | null;
  confidence: number;
  sourceId?: string | null;  // UUID
  createdAt: string;
}

export interface FactWithSource extends Fact {
  source?: Source | null;
}

// Entity types (people, companies, etc.)
export interface Entity {
  id: string;
  userId: string;
  entityType: 'person' | 'organization' | 'place';
  canonicalName: string;
  attributes: Record<string, unknown>;
  confidenceScore: number;
  createdAt: string;
  updatedAt: string;
}

export interface EntityAlias {
  id: string;
  entityId: string;
  aliasType: 'name' | 'email' | 'phone' | 'nickname';
  aliasValue: string;
  sourceId?: string | null;
}

// Relationship types
export interface Relationship {
  id: string;
  userId?: string;  // Optional - not always returned
  fromEntityId: string;
  toEntityId: string;
  fromEntityName?: string | null;  // New field
  toEntityName?: string | null;  // New field
  relationshipType: string;
  strength: number;
  confidenceScore: number;
  isInferred: boolean;
  inferenceReason?: string | null;
  validFrom?: string | null;  // New field
  validUntil?: string | null;  // New field
  createdAt: string;
  updatedAt: string;
}

// Paginated relationship list response
export interface RelationshipListResponse {
  items: Relationship[];
  pagination: PaginationMetadata;
}

// Evidence types
export interface EvidenceLink {
  id: string;
  userId?: string;  // Optional - not returned in new API
  claimType: 'entity_attribute' | 'relationship' | 'event' | 'fact';
  claimId: string;
  claimField?: string | null;
  sourceId?: string;  // Optional - new API uses sourceArtifactId
  sourceArtifactId?: string;  // New field in API response
  sourceArtifactType?: string | null;  // New field
  sourceArtifactDate?: string | null;  // New field
  extractionMethod: 'direct' | 'llm_extraction' | 'inference' | 'manual';
  extractionPrompt?: string | null;  // New field
  extractedText: string;
  confidenceScore: number;
  createdAt: string;
}

// Paginated evidence list response
export interface EvidenceListResponse {
  items: EvidenceLink[];
  pagination: PaginationMetadata;
}

// Chat types
export interface ChatRequest {
  message: string;
  conversationId?: string | null;
  includeEvidence?: boolean;
  attachmentIds?: string[];
}

export interface ChatResponse {
  message: string;
  conversationId: string;
  evidence: EvidenceItem[];
  entitiesMentioned: EntityBrief[];
  confidenceScore: number;
  suggestedPrompts?: SuggestedPrompt[];
}

export interface EvidenceItem {
  id: string;
  claim: string;
  sourceType: string;
  sourceDate: string;
  sourceSnippet: string;
  confidence: number;
  extractionMethod: string;
}

export interface EntityBrief {
  id: string;
  name: string;
  entityType: string;
  relevanceScore: number;
}

// Suggested prompt types for progressive capture in chat
export interface SuggestedPromptOption {
  value: string;
  label: string;
}

export interface SuggestedPrompt {
  promptType: string;
  question: string;
  entityId?: string | null;
  entityName?: string | null;
  options: SuggestedPromptOption[];
}

// Conversation types
export interface Conversation {
  id: string;
  userId: string;
  title?: string | null;
  messageCount?: number;
  lastMessageSnippet?: string | null;
  createdAt: string;
  updatedAt: string;
}

export interface Message {
  id: string;
  conversationId: string;
  role: 'user' | 'assistant';
  content: string;
  evidenceIds?: string[] | null;
  entityIds?: string[] | null;
  feedback?: 'up' | 'down' | null;
  evidence?: EvidenceItem[];
  createdAt: string;
}

// Chat attachment types
export interface AttachmentResponse {
  id: string;
  filename: string;
  mimeType: string;
  sizeBytes: number;
}

// Ingest types
export interface IngestRequest {
  text: string;
  type: 'note' | 'email' | 'linkedin' | 'calendar';
  metadata?: Record<string, unknown>;
}

export interface IngestResponse {
  source: Source;
  extractedFacts: Fact[];
  extractedEntities: Entity[];
}

// Onboarding types
export interface OnboardingStatus {
  onboardingCompleted: boolean;
  completedAt: string | null;
  connectedSources: string[];
}

export interface OnboardingCompleteResponse {
  success: boolean;
  completedAt: string;
}

// Data source types
export interface DataSource {
  id: string;
  sourceType: string;
  lastSyncAt: string | null;
  syncStatus: 'pending' | 'syncing' | 'completed' | 'error';
  createdAt: string;
}

export interface GoogleAuthUrlResponse {
  authUrl: string;
}

// API response types
export interface ApiError {
  detail: string;
}

// Standard pagination metadata returned by all list endpoints
export interface PaginationMetadata {
  page: number;
  pageSize: number;
  total: number;
  totalPages: number;
  hasMore: boolean;
}

// Standard paginated response format
export interface PaginatedResponse<T> {
  items: T[];
  pagination: PaginationMetadata;
}

// Prompt types for progressive capture
export interface PromptOption {
  value: string;
  label: string;
}

export interface Prompt {
  id: string;
  promptType: 'relationship' | 'preference' | 'significance' | 'disambiguation' | 'confirmation';
  question: string;
  context?: string | null;
  entityId?: string | null;
  entityType?: string | null;
  entityName?: string | null;
  options?: PromptOption[] | null;
  allowCustom: boolean;
  status: 'pending' | 'answered' | 'skipped' | 'dismissed' | 'expired';
  answer?: string | null;
  customInput?: string | null;
  answeredAt?: string | null;
  priority: number;
  showAfter?: string | null;
  expiresAt?: string | null;
  createdAt: string;
  updatedAt: string;
}

export interface PromptListResponse {
  items: Prompt[];
  pagination: PaginationMetadata;
}

export interface PromptRespondRequest {
  answer: string;
  customInput?: string;
}

export interface PromptStats {
  totalPending: number;
  totalAnswered: number;
  totalSkipped: number;
  totalDismissed: number;
  byType: Record<string, number>;
}

export interface GeneratePromptsResponse {
  promptsCreated: number;
  message: string;
}

export interface ApplyAnswerResponse {
  success: boolean;
  message: string;
  prompt: Prompt;
}

// Sync progress types
export interface SyncProgress {
  allComplete: boolean;
  sourcesPending: number;
  sourcesSyncing: number;
  sourcesCompleted: number;
  sourcesError: number;
}

// Sync trigger response types
export interface SourceSyncResult {
  sourceType: string;
  success: boolean;
  itemsSynced: number;
  error?: string | null;
}

export interface SyncTriggerResponse {
  message: string;
  sourcesSynced: number;
  results: SourceSyncResult[];
}

// Onboarding chat types
export interface ExtractedProfileData {
  displayName?: string | null;
  profession?: string | null;
  location?: string | null;
  about?: string | null;
}

export interface OnboardingChatStartResponse {
  message: string;
  conversationId: string;
  isComplete: boolean;
  progress: number;
  nextQuestionKey: string | null;
}

export interface OnboardingChatRequest {
  message: string;
  conversationId: string;
}

export interface OnboardingChatResponse {
  message: string;
  conversationId: string;
  isComplete: boolean;
  progress: number;
  nextQuestionKey: string | null;
  extractedData?: ExtractedProfileData | null;
}

export interface OnboardingChatMessage {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  createdAt: string;
}

// Memory Stats
export interface MemoryStats {
  peopleCount: number;
  episodeCount: number;
  relationshipCount: number;
  knowledgeCount: number;
  preferenceCount: number;
  lastSync: string | null;
}

// Data Health
export interface DataHealth {
  overallScore: number;
  lowConfidenceCount: number;
  untypedRelationshipsCount: number;
  potentialDuplicatesCount: number;
  totalEntities: number;
}

// Person Summary (for list views)
export interface PersonSummary {
  id: string;
  name: string;
  email: string | null;
  company: string | null;
  title: string | null;
  relationshipType: string | null;
  lastInteraction: string | null;
  confidence: number;
}

// Person Detail (full view)
export interface PersonDetail extends PersonSummary {
  phone: string | null;
  location: string | null;
  notes: string | null;
  aliases: string[];
  tags: string[];
  isVerified: boolean;
  episodeCount: number;
  recentEpisodes: EpisodeSummary[];
  createdAt: string | null;
  updatedAt: string | null;
  version: number;
}

// Episode Summary
export interface EpisodeSummary {
  id: string;
  summary: string;
  occurredAt: string | null;
  episodeType: string;
  participantCount: number;
  significance: string;
}

// Person list response
export interface PersonListResponse {
  items: PersonSummary[];
  pagination: PaginationMetadata;
}

// Episode list response
export interface EpisodeListResponse {
  items: EpisodeSummary[];
  pagination: PaginationMetadata;
}

// Person verify request
export interface PersonVerifyRequest {
  name?: string | null;
  email?: string | null;
  company?: string | null;
  title?: string | null;
  phone?: string | null;
  location?: string | null;
  notes?: string | null;
  relationshipType?: string | null;
}

// Person verify response
export interface PersonVerifyResponse {
  success: boolean;
  person: PersonDetail;
  message: string;
}

// Memory type export response (for knowledge browser)
export interface MemoryTypeExport {
  type: string;
  count: number;
  records: Record<string, unknown>[];
}

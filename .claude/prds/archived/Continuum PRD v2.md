# Product Requirements Document

# Continuum

**An AI That Actually Knows You**

## Target Customer

Our first paying users are professionals with complex contexts — many relationships, projects, and history — who are frustrated that every AI conversation starts from zero.

## Executive Summary

Continuum is an AI-powered personal context platform that builds a comprehensive, evidence-backed understanding of who you are — your relationships, memories, preferences, values, and reasoning patterns. Unlike generic AI assistants that start every conversation from zero, Continuum maintains persistent knowledge of your life and gets smarter over time.

**Core Invariant:** Every claim the system makes must be traceable to lived evidence or explicitly labeled inference. No hallucinated facts. No silent upgrades from inference to certainty. This is non-negotiable.

The platform solves an immediate, universal frustration: AI that doesn't know you. The architecture simultaneously builds toward a longer-term vision: a portable, durable representation of your identity that belongs to you.

## One-Line Pitch

> "We're building the first AI that actually knows you — and that knowledge belongs to you forever."

## Problem

### The Immediate Problem

Every AI assistant today is context-blind. Each conversation starts fresh. Professionals constantly re-explain themselves: who they are, what they're working on, who they met last quarter, what they decided three months ago. This creates friction, wastes time, and limits what AI can actually do for people.

### The Deeper Problem

There is no system that captures and structures the evidence of a life in a way that is queryable, portable, and durable. People accumulate decades of digital footprint — emails, photos, messages, documents — but this data is scattered, unstructured, and inaccessible to systems that could make it useful.

### Why Existing Solutions Fail

- **Generic assistants** have no memory across sessions
- **Note-taking apps** require manual input and don't synthesize
- **CRM tools** are relationship-focused but not identity-focused
- **No product** treats personal context as infrastructure

## Target Market

### Primary Early Adopters

- **Professionals with complex contexts** — executives, consultants, investors, founders with many relationships and projects to track
- **Knowledge workers** drowning in information who need an AI that understands their world
- **Second-brain and PKM enthusiasts** who already believe in capturing everything but want AI synthesis
- **Anyone frustrated** that AI doesn't remember what they told it yesterday

### Expansion Path

The broader market is anyone who uses AI assistants and wishes they were more personalized. As AI becomes ubiquitous, the lack of persistent personal context becomes a universal pain point. Future verticals include families, teams, and eventually healthcare and legacy planning.

## Value Proposition

### Immediate Value

- An assistant with full context on your life
- Never re-explain yourself
- "Who's that person I met at the conference last year?" — it knows
- "What did I decide about X?" — it remembers
- "Catch me up on the Johnson account" — it synthesizes
- Gets smarter the longer you use it

### Long-Term Value

- Your data, structured and portable — you own it
- A persistent representation of you that compounds over time
- Foundation for future interfaces and applications

## MVP Scope

### Core Features

1. **Data Integrations** — Connect Google, Outlook, iCloud, LinkedIn. Pull in the raw material of a professional life: emails, calendar, contacts, documents.

2. **Entity Extraction** — Automatically identify people, relationships, events, preferences, and patterns from ingested data.

3. **Conversational Interface** — Ask anything about your life. Get evidence-backed answers. "Who is Sarah Chen?" "When did I last talk to the Acme team?" "What do I know about Project X?"

4. **Progressive Capture** — The system prompts you over time to fill gaps, add context, and correct inferences. Not a massive upfront intake.

5. **Provenance and Evidence** — Every claim is traceable to source data. Confidence scores are visible. No hallucinated facts.

### Architecture Principles

- **Evidence-first:** Every claim traceable to source or explicitly labeled inference
- **Interface-agnostic:** The persona substrate works with chat today, voice tomorrow, future interfaces later
- **Portable:** Open formats, documented schemas, clear APIs. Your data is yours.
- **Privacy-centric:** Strong encryption, clear data ownership, user control

### Explicitly Out of Scope (MVP)

- Hardware integration
- Consumer social features
- Medical or diagnostic applications
- Autonomous decision-making on behalf of users

## AI Orchestration

The platform uses AI for synthesis and interpretation, not as unquestioned authority. Multiple specialized agents handle different aspects:

- **Ingest Agent** — Normalizes data from integrations
- **Entity Resolution Agent** — Deduplicates people and entities across sources
- **Relationship Inference Agent** — Proposes connections with confidence scores
- **Narrative Agent** — Generates human-readable summaries
- **Provenance Agent** — Enforces evidence requirements and labeling
- **Retrieval Orchestrator** — Assembles responses from structured data

## Data Architecture

### Storage Layers

- **Object Store** — Raw files: emails, documents, transcripts
- **Relational Database (Source of Truth)** — People, relationships, events, evidence links, permissions, confidence scores
- **Vector Database** — Semantic search and recall (never authoritative, always backed by structured data)

## Competitive Landscape

No direct competitor is building personal context as infrastructure with evidence-backed provenance.

| Competitor | Gap |
|------------|-----|
| **Generic assistants (ChatGPT, Claude, Gemini)** | No persistent memory, no personal data integration, no provenance |
| **ChatGPT Memory** | Stores conversation snippets, not structured life data. No evidence linking. No portability. |
| **Note-taking apps (Notion, Obsidian)** | Manual input, no AI synthesis, no identity modeling |
| **Personal CRM (Clay, Monica)** | Relationship-focused, not identity-focused, no AI layer |
| **Life logging apps** | Capture without structure or intelligence |

### Why Won't OpenAI/Google Just Add This?

Memory features that store conversation snippets are fundamentally different from structured identity infrastructure with provenance. The depth of integration, evidence-backing, and data portability requires architectural decisions that incumbents are unlikely to make:

- Their incentive is platform lock-in; ours is portability and user ownership
- Retrofitting provenance into an existing system is extremely hard
- They optimize AI capabilities; we optimize personal context as infrastructure
- By the time they recognize this matters, we own the trust relationship

## Why Now

- LLM capabilities have crossed the threshold for meaningful synthesis and inference
- API access to major platforms makes integration tractable
- Vector databases and retrieval systems have matured
- Growing frustration with generic AI creates market pull — users expect more
- Privacy-aware architecture is now table stakes

The window exists because incumbents are optimizing AI capabilities, not personal context infrastructure. By the time they realize this matters, we'll own the trust relationship.

## Success Metrics

### Quantitative

- Daily active users
- Queries per user per day
- Data sources connected per user
- Correction rate (lower is better — indicates inference quality)
- Time to first value (how quickly users get useful answers)

### Qualitative

- User trust in responses
- Perceived personalization quality
- Willingness to recommend
- "This actually knows me" moments

## Risks and Mitigations

| Risk | Mitigation |
|------|------------|
| **AI hallucination produces false claims** | Evidence-first invariant. Provenance agent enforces traceability. Confidence scores visible. This is architecturally prevented, not just discouraged. |
| **Users don't connect enough data sources** | Progressive onboarding. Immediate value from partial data. Clear prompts to expand. |
| **Privacy concerns prevent adoption** | Strong encryption. Transparent data practices. User owns and controls all data. Portability is a feature, not a bug. |
| **Integration maintenance burden** | Start with major platforms (Google, Microsoft). Prioritize by user demand. |
| **Incumbents add similar features** | Evidence-backed provenance and data portability are hard to retrofit. Trust is earned over time. We move faster on the specific problem. |

## Roadmap

### Phase 1: MVP

- Core integrations (Google, Outlook, LinkedIn)
- Entity extraction and relationship modeling
- Conversational interface with provenance
- Web app for professionals

### Phase 2: Expansion

- Additional integrations (iCloud, social, messaging)
- Progressive capture and gap-filling
- Mobile app
- Sharing and permissions for trusted contacts

### Phase 3: Platform

- API for third-party access (user-permissioned)
- Voice interface
- Team and household contexts

### Phase 4: Future Interfaces

As interface technologies mature, the persona substrate is designed to be accessed through new modalities — wearables, ambient interfaces, and beyond. The architecture is interface-agnostic by design.

## Use of Funds

- MVP build and iteration
- Security and privacy infrastructure
- Early user pilots and feedback loops
- Integration development and maintenance
- Team expansion (engineering, design)

## Long-Term Vision

Continuum is building personal context as infrastructure. The immediate product is an AI that knows you. Over time, this becomes a structured, evidence-backed representation of your identity that is portable, durable, and yours.

We believe the data layer for personal identity is a foundational technology. We're building it now, with the architecture to support whatever interfaces emerge in the future.

**We preserve the evidence of a life so identity does not disappear when memory does.**

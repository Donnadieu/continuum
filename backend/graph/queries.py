"""Common Cypher query templates for cognitive memory graph.

These query templates support the core cognitive memory use cases:
- Finding entities and their context
- Tracing relationship history
- Understanding how entities connect
- Retrieving episodic memories
"""

# =============================================================================
# Entity Discovery Queries
# =============================================================================

WHO_IS_QUERY = """
// Find a person by name and return their profile with episodes
// Parameters: $name (string), $user_id (string)
MATCH (e:Entity {user_id: $user_id})
WHERE e.entity_type = 'person' AND
      (toLower(e.canonical_name) CONTAINS toLower($name) OR
       EXISTS {
         MATCH (e)-[:HAS_ALIAS]->(a:Alias)
         WHERE toLower(a.value) CONTAINS toLower($name)
       })
OPTIONAL MATCH (e)-[:PARTICIPATED_IN]->(ep:Episode)
WITH e, ep
ORDER BY ep.timestamp DESC
LIMIT 10
WITH e, collect(ep {.*}) as recent_episodes
OPTIONAL MATCH (e)-[r:RELATES_TO]->(other:Entity)
WITH e, recent_episodes,
     collect({
       entity: other {.canonical_name, .entity_type},
       relationship: r.relationship_type,
       since: r.valid_from
     }) as relationships
RETURN e {
  .*,
  recent_episodes: recent_episodes,
  relationships: relationships
} as person
"""

HOW_DO_I_KNOW_QUERY = """
// Find how the user knows a person, with interaction history
// Parameters: $name (string), $user_id (string)
MATCH (e:Entity {user_id: $user_id})
WHERE e.entity_type = 'person' AND
      toLower(e.canonical_name) CONTAINS toLower($name)
OPTIONAL MATCH (e)-[:PARTICIPATED_IN]->(ep:Episode)
WHERE ep.user_id = $user_id
WITH e, ep
ORDER BY ep.timestamp ASC
WITH e, collect(ep {.*}) as all_episodes,
     head(collect(ep)) as first_encounter
OPTIONAL MATCH (e)-[r:RELATES_TO]->(other:Entity)
WHERE other.entity_type = 'organization'
WITH e, all_episodes, first_encounter,
     collect({
       org: other.canonical_name,
       role: r.context
     }) as work_history
RETURN {
  person: e {.canonical_name, .attributes},
  first_met: first_encounter.timestamp,
  first_context: first_encounter.summary,
  total_interactions: size(all_episodes),
  recent_interactions: all_episodes[-5..],
  professional_context: work_history
} as connection_history
"""

# =============================================================================
# Relationship Queries
# =============================================================================

FIND_CONNECTIONS_QUERY = """
// Find all connections between two entities (direct and indirect)
// Parameters: $entity1_name (string), $entity2_name (string), $user_id (string)
MATCH (e1:Entity {user_id: $user_id})
WHERE toLower(e1.canonical_name) CONTAINS toLower($entity1_name)
MATCH (e2:Entity {user_id: $user_id})
WHERE toLower(e2.canonical_name) CONTAINS toLower($entity2_name)
MATCH path = allShortestPaths((e1)-[*1..4]-(e2))
WITH path,
     [n in nodes(path) | n {.canonical_name, .entity_type}] as path_nodes,
     [r in relationships(path) | type(r)] as relationship_types
RETURN {
  path_length: length(path),
  nodes: path_nodes,
  relationships: relationship_types
} as connection
ORDER BY length(path)
LIMIT 5
"""

MUTUAL_CONNECTIONS_QUERY = """
// Find mutual connections between two people
// Parameters: $person1_name (string), $person2_name (string), $user_id (string)
MATCH (p1:Entity {user_id: $user_id, entity_type: 'person'})
WHERE toLower(p1.canonical_name) CONTAINS toLower($person1_name)
MATCH (p2:Entity {user_id: $user_id, entity_type: 'person'})
WHERE toLower(p2.canonical_name) CONTAINS toLower($person2_name)
MATCH (p1)-[:RELATES_TO]-(mutual:Entity)-[:RELATES_TO]-(p2)
WHERE mutual.entity_type = 'person'
RETURN mutual {
  .canonical_name,
  .attributes
} as mutual_connection
"""

# =============================================================================
# Entity History Queries
# =============================================================================

ENTITY_HISTORY_QUERY = """
// Get complete history of an entity with all episodes and relationships over time
// Parameters: $entity_id (string), $user_id (string)
MATCH (e:Entity {id: $entity_id, user_id: $user_id})
OPTIONAL MATCH (e)-[:PARTICIPATED_IN]->(ep:Episode)
WITH e, ep
ORDER BY ep.timestamp ASC
WITH e, collect(ep {.*}) as episodes
OPTIONAL MATCH (e)-[r:RELATES_TO]->(other:Entity)
WITH e, episodes, collect({
  entity: other {.canonical_name, .entity_type, .id},
  relationship_type: r.relationship_type,
  valid_from: r.valid_from,
  valid_until: r.valid_until,
  confidence: r.confidence
}) as relationships
OPTIONAL MATCH (e)-[:HAS_ATTRIBUTE_CHANGE]->(change:AttributeChange)
WITH e, episodes, relationships, collect(change {.*}) as attribute_changes
RETURN {
  entity: e {.*},
  timeline: episodes,
  relationships: relationships,
  attribute_history: attribute_changes
} as entity_history
"""

RELATIONSHIP_TIMELINE_QUERY = """
// Get the timeline of a specific relationship between two entities
// Parameters: $from_id (string), $to_id (string), $user_id (string)
MATCH (from:Entity {id: $from_id, user_id: $user_id})
MATCH (to:Entity {id: $to_id, user_id: $user_id})
OPTIONAL MATCH (from)-[r:RELATES_TO]->(to)
OPTIONAL MATCH (from)-[:PARTICIPATED_IN]->(ep:Episode)<-[:PARTICIPATED_IN]-(to)
WITH from, to, r, ep
ORDER BY ep.timestamp ASC
WITH from, to, r, collect(ep {.*}) as shared_episodes
RETURN {
  from: from {.canonical_name, .entity_type},
  to: to {.canonical_name, .entity_type},
  relationship: r {.relationship_type, .valid_from, .valid_until, .strength, .confidence},
  shared_episodes: shared_episodes,
  first_interaction: head(shared_episodes).timestamp,
  last_interaction: last(shared_episodes).timestamp,
  interaction_count: size(shared_episodes)
} as relationship_timeline
"""

# =============================================================================
# Episode Queries
# =============================================================================

RECENT_EPISODES_QUERY = """
// Get recent episodes with participants
// Parameters: $user_id (string), $limit (int)
MATCH (ep:Episode {user_id: $user_id})
OPTIONAL MATCH (e:Entity)-[:PARTICIPATED_IN]->(ep)
WITH ep, collect(e {.canonical_name, .entity_type, .id}) as participants
ORDER BY ep.timestamp DESC
LIMIT $limit
RETURN ep {
  .*,
  participants: participants
} as episode
"""

EPISODES_WITH_ENTITY_QUERY = """
// Get episodes where a specific entity participated
// Parameters: $entity_id (string), $user_id (string), $limit (int)
MATCH (e:Entity {id: $entity_id, user_id: $user_id})-[:PARTICIPATED_IN]->(ep:Episode)
OPTIONAL MATCH (other:Entity)-[:PARTICIPATED_IN]->(ep)
WHERE other.id <> $entity_id
WITH ep, collect(other {.canonical_name, .entity_type}) as other_participants
ORDER BY ep.timestamp DESC
LIMIT $limit
RETURN ep {
  .*,
  other_participants: other_participants
} as episode
"""

# =============================================================================
# Search and Discovery Queries
# =============================================================================

SEARCH_ENTITIES_QUERY = """
// Full-text search across entities
// Parameters: $query (string), $user_id (string), $entity_types (list), $limit (int)
MATCH (e:Entity {user_id: $user_id})
WHERE (size($entity_types) = 0 OR e.entity_type IN $entity_types) AND
      (toLower(e.canonical_name) CONTAINS toLower($query) OR
       toLower(e.attributes) CONTAINS toLower($query))
OPTIONAL MATCH (e)-[:PARTICIPATED_IN]->(ep:Episode)
WITH e, count(ep) as episode_count
ORDER BY episode_count DESC
LIMIT $limit
RETURN e {
  .*,
  episode_count: episode_count
} as entity
"""

SIMILAR_ENTITIES_QUERY = """
// Find entities similar to a given entity based on shared connections
// Parameters: $entity_id (string), $user_id (string), $limit (int)
MATCH (e:Entity {id: $entity_id, user_id: $user_id})
MATCH (e)-[:RELATES_TO]-(shared)-[:RELATES_TO]-(similar:Entity)
WHERE similar.id <> e.id AND similar.entity_type = e.entity_type
WITH similar, count(shared) as shared_connections, collect(shared.canonical_name) as via
ORDER BY shared_connections DESC
LIMIT $limit
RETURN {
  entity: similar {.canonical_name, .entity_type, .id},
  shared_connection_count: shared_connections,
  connected_via: via
} as similar_entity
"""

# =============================================================================
# Graph Statistics Queries
# =============================================================================

USER_GRAPH_STATS_QUERY = """
// Get statistics about a user's knowledge graph
// Parameters: $user_id (string)
MATCH (e:Entity {user_id: $user_id})
WITH count(e) as entity_count, collect(e.entity_type) as types
UNWIND types as type
WITH entity_count, type, count(*) as type_count
WITH entity_count, collect({type: type, count: type_count}) as entity_breakdown
MATCH (ep:Episode {user_id: $user_id})
WITH entity_count, entity_breakdown, count(ep) as episode_count
MATCH (:Entity {user_id: $user_id})-[r:RELATES_TO]->()
WITH entity_count, entity_breakdown, episode_count, count(r) as relationship_count
RETURN {
  total_entities: entity_count,
  entity_breakdown: entity_breakdown,
  total_episodes: episode_count,
  total_relationships: relationship_count
} as stats
"""

# =============================================================================
# Maintenance Queries
# =============================================================================

ORPHAN_ENTITIES_QUERY = """
// Find entities with no relationships or episodes
// Parameters: $user_id (string)
MATCH (e:Entity {user_id: $user_id})
WHERE NOT (e)-[:RELATES_TO]-() AND NOT (e)-[:PARTICIPATED_IN]->()
RETURN e {.*} as orphan_entity
"""

DUPLICATE_CANDIDATES_QUERY = """
// Find potential duplicate entities based on similar names
// Parameters: $user_id (string), $similarity_threshold (float)
MATCH (e1:Entity {user_id: $user_id})
MATCH (e2:Entity {user_id: $user_id})
WHERE e1.id < e2.id AND
      e1.entity_type = e2.entity_type AND
      apoc.text.jaroWinklerDistance(toLower(e1.canonical_name), toLower(e2.canonical_name)) >= $similarity_threshold
RETURN {
  entity1: e1 {.canonical_name, .id},
  entity2: e2 {.canonical_name, .id},
  similarity: apoc.text.jaroWinklerDistance(toLower(e1.canonical_name), toLower(e2.canonical_name))
} as duplicate_candidate
ORDER BY duplicate_candidate.similarity DESC
"""

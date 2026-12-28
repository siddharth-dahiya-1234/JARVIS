# JARVIS long-term memory

## Scope and safety model

Memory is local-first and user-managed. A memory is not created from a conversation merely because the assistant saw it. Ingestion requires an authenticated request with an explicit `approved: true` flag. The conversation ingestion path reads the selected conversation from SQLite; file and integration ingestion accepts bounded content supplied by an approved caller and records its source identity in provenance. Native file and connected-app adapters must call this same approval-gated boundary when those systems are implemented.

Sensitive memories are excluded from automatic relevant-memory retrieval. Project-scoped retrieval can see global memories plus the selected project, but a request without a project ID sees only global memories. Manual memory inspection/export remains available to the authenticated local user.

## Record model

Migration 3 adds the following fields to `memories`:

- `memory_type`: fact, preference, goal, decision, relationship, project, event or procedure.
- `project_id`: optional project boundary.
- `provenance_json`: source type/ID, approval evidence and caller-supplied references.
- `confidence`: existing bounded 0..1 confidence.
- `sensitivity`: normal, private or sensitive.
- `expires_at`: optional UTC-compatible timestamp; expired records are purged on startup and excluded from retrieval.
- `status` and `supersedes_id`: active/superseded correction history.

The `memory_relations` table stores typed, provenance-bearing links. Superseding a fact marks the previous record as superseded and records a `supersedes` relation; the older record remains exportable until explicitly deleted. Similar same-category memories are returned as conflict candidates and require an explicit correction/supersession decision. The system does not silently overwrite facts.

## Retrieval and indexes

FTS5 remains the exact-term retrieval path. `memory_vectors` is a rebuildable, normalized 256-dimensional local feature-hash vector index, and retrieval combines vector cosine similarity with FTS rank. It requires no network or embedding API key. This encoder captures token and adjacent-token overlap; it is **not** a transformer embedding model and does not provide robust synonym/meaning-level semantic understanding. A production semantic-embedding provider and relevance benchmark remain release work.

`POST /api/v1/memory/index/rebuild` reconstructs both FTS5 and vector indexes from active source records. Deleting a memory removes its FTS entry; vector and relationship rows are removed through foreign-key cascades. Deleting a source conversation also removes memories ingested from that conversation and their derived indexes. `DELETE /api/v1/memory/source/{source_type}/{source_id}` removes derived memories for an identified source.

## User controls and API

All endpoints require the local session:

- `POST /api/v1/memory`: create a typed memory; similar candidates produce HTTP 409 until the caller explicitly supersedes or keeps the candidate.
- `GET /api/v1/memory`: inspect active memories, optionally by project; `include_history=true` includes superseded records.
- `POST /api/v1/memory/search`: FTS5 search.
- `POST /api/v1/memory/ingest`: explicit approval-gated conversation/file/integration ingestion.
- `POST /api/v1/memory/{id}/relations` and `GET .../relations`: inspect/create typed relationships.
- `PUT /api/v1/memory/{id}`: correct content and metadata.
- `GET /api/v1/memory/export`: export all records, including expired/superseded history, provenance and relations as JSON.
- `POST /api/v1/memory/index/rebuild`: rebuild derived indexes.
- `DELETE /api/v1/memory/{id}`, `DELETE /api/v1/memory` and `DELETE /api/v1/memory/source/{type}/{id}`: delete one, all/project-scoped, or source-derived memory records.

The desktop Memory Manager displays type, source, confidence, sensitivity, project and expiry metadata, and offers JSON export and delete-all controls in addition to create/search/edit/delete.

## Verification

Database tests cover migration versioning, metadata persistence, vector + FTS retrieval, index rebuild, relations, supersession, export, project scoping, sensitive-memory exclusion, and source-derived deletion. API tests cover explicit ingestion approval, export, index rebuild and project-scoped deletion. These tests must pass on the exact PR head; manual Windows desktop acceptance and a measured semantic relevance benchmark are still required.

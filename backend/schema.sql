-- SQLite MVP schema. Types are chosen to port to PostgreSQL with minor edits.
CREATE TABLE publications (
  id TEXT PRIMARY KEY, doi TEXT, title TEXT NOT NULL, published TEXT, type TEXT, field TEXT, venue TEXT,
  open_access INTEGER, flag_retracted_openalex INTEGER, is_seed INTEGER NOT NULL DEFAULT 0);
CREATE INDEX idx_pub_doi ON publications(doi);
CREATE INDEX idx_pub_published ON publications(published);
CREATE TABLE publication_identifiers (
  publication_id TEXT NOT NULL, scheme TEXT NOT NULL, value TEXT NOT NULL, PRIMARY KEY (scheme, value, publication_id));
-- Append-only: a new observation adds rows with a later observed_at; earlier rows are never overwritten.
CREATE TABLE status_events (
  id INTEGER PRIMARY KEY, publication_id TEXT NOT NULL, type TEXT NOT NULL, event_date TEXT,
  notice_doi TEXT, reasons TEXT, source TEXT NOT NULL, observed_at TEXT NOT NULL);
CREATE INDEX idx_events_pub ON status_events(publication_id, event_date);
CREATE TABLE citation_edges (  -- citing_id cites cited_id
  citing_id TEXT NOT NULL, cited_id TEXT NOT NULL, source TEXT NOT NULL, retrieved TEXT NOT NULL,
  PRIMARY KEY (citing_id, cited_id));
CREATE INDEX idx_edges_cited ON citation_edges(cited_id);
CREATE TABLE citation_contexts (
  citing_id TEXT, cited_id TEXT, ordinal INTEGER, sentence TEXT, section TEXT, labels TEXT, method TEXT,
  evidence_class TEXT, pmcid TEXT, license TEXT, retrieved TEXT, PRIMARY KEY (citing_id, cited_id, ordinal));
CREATE TABLE evidence_records (
  id INTEGER PRIMARY KEY, publication_id TEXT, source TEXT, detail TEXT, retrieved TEXT);
CREATE TABLE rw_records (
  doi TEXT PRIMARY KEY, title TEXT, title_key TEXT, status TEXT, event_date TEXT, notice_doi TEXT);
CREATE INDEX idx_rw_title ON rw_records(title_key);
CREATE TABLE model_predictions (
  id INTEGER PRIMARY KEY, publication_id TEXT, model TEXT, model_version TEXT, cutoff TEXT, horizon TEXT,
  prediction REAL, lower REAL, upper REAL, created TEXT);
CREATE TABLE user_collections (id INTEGER PRIMARY KEY, name TEXT NOT NULL, payload TEXT NOT NULL, updated TEXT NOT NULL);
CREATE TABLE research_experiments (id TEXT PRIMARY KEY, config TEXT NOT NULL, results TEXT, created TEXT NOT NULL);

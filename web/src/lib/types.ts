export type Relation = "pre" | "post" | "ambiguous" | "undated";
export type Flag = "self" | "notice" | "future_dated" | "duplicate_version" | null;

export interface Metrics {
  counted: number; pre: number; post: number; ambiguous: number; undated: number;
  excluded: Record<string, number>; post_share: number | null; exposure_years: number | null;
  post_rate: number | null; pre_rate: number | null; days_to_first_post: number | null;
  recent_rate: number | null; windows: Record<string, number | null>;
  contexts: { articles: number; post_articles: number; post_ack_any: number; post_ack_in_text: number; ack_rate: number | null };
  second_hop: null | { parents_expanded: number; parents_total: number; count: number; cap: number; cross_field: number };
}

export interface Summary {
  id: string; doi: string; title: string; authors: string[]; n_authors: number; journal: string; publisher: string;
  published: string | null; retraction: string | null; status: string; domain: string | null; field: string | null;
  showcase: boolean; oa: boolean; type: string[]; reasons: string[]; metrics: Metrics;
  yearly: Record<string, Record<Relation, number>>;
}

export interface StatusEvent { type: string; date: string | null; notice_doi: string | null; reasons: string[]; source: string; }

/** [id, doi, title, date, type, field, venue, retracted, flag, relation, [status, date] | null] */
export type NodeRow = [string, string | null, string, string | null, string | null, string | null, string | null, number, Flag, Relation, [string, string | null] | null];

export interface Passage { sentence: string; before: string; after: string; section: string | null; labels: string[]; matched: Record<string, string>; method: string; }
export interface Context { citing_id: string; pmcid: string; license: string; retrieved: string; matched_by: string; reference_entry_notes_retraction: boolean; passages: Passage[]; }

export interface Paper extends Summary {
  observed: string; pmid: string | null; events: StatusEvent[]; source_notes: string[];
  europepmc: { pmid?: string; pmcid?: string; retracted_publication_type?: boolean } | null;
  reported_total: number; n_direct: number; columns: string[]; nodes: NodeRow[]; second: NodeRow[];
  /** [citing index, cited index]; index 0 is the retracted paper, then nodes, then second. */
  edges: [number, number][]; contexts: Context[]; live?: boolean;
}

export interface FlatContext extends Context { seed: string; citing: string; doi: string | null; title: string; date: string | null; relation: Relation; entry_notes_retraction: boolean; }

export interface RwIndex { statuses: string[]; retrieved: string; records: [string, string, number, string | null, string | null, string, string][]; }

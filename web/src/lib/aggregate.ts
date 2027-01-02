export interface Est { median: number | null; ci95: [number, number] | null; n: number; }
export interface Group { n: number; with_post: number; post_share: Est; post_rate: Est; five_year: Est; ack: { acknowledged: number; articles: number; rate: number | null }; }
export interface Aggregate {
  observed: string; groups: Record<string, Group>;
  first_post_km: { t: number; survival: number; at_risk: number }[];
  relative_years: { offset: number; mean: number; ci95: [number, number] | null; n: number }[];
  matched: { n: number; median_case_post: number; median_control_post: number; median_case_pre: number; median_control_pre: number; geometric_mean_ratio: number; ratio_ci95: [number, number]; wilcoxon_p: number; rank_biserial: number; caliper: number; retrieved: string;
    pairs: { control_id: string; control_doi: string; control_title: string; event_date: string; case_pre: number; control_pre: number; case_post: number; control_post: number; doi: string }[];
    by_domain: { domain: string; n: number; ratio: number; ci95: [number, number] | null; p: number; p_holm: number }[];
    count_regression: { model: string; formula: string; rate_ratio_retracted: number; ci95: [number, number]; p: number; n_rows: number } };
}

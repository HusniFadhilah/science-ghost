import { m } from "./i18n";

export const LABELS: Record<string, string> = {
  supportive: m("Supportive citation"), method: m("Methodological citation"), background: m("Background citation"), neutral: m("Neutral citation"),
  critical: m("Critical citation"), retraction_ack: m("Explicit retraction acknowledgment"), unclear: m("Context unclear"),
};
export const REL: Record<string, string> = { pre: m("Before notice"), post: m("After notice"), ambiguous: m("Date ambiguous"), undated: m("Undated") };

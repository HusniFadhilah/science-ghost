import { m } from "./i18n";
import type { Method } from "./match";

export const METHOD: Record<Method, string> = {
  exact_doi: m("Exact DOI"), notice_doi: m("DOI belongs to a notice, not the publication"), title_year_author: m("Exact title, year and first author"),
  exact_title: m("Exact title only (confirm)"), approximate: m("Approximate title (confirm)"), model: m("Likely match by the reference model (confirm)"), none: m("No match"),
};
export const ADVICE: Record<string, string> = {
  retracted: m("Do not rely on its findings as support. Citing it can be appropriate when discussing the retraction, its history or research integrity, with the retraction stated. Review manually."),
  retracted_republished: m("A republished version may exist. Check which version you mean and cite that one, noting the history."),
  partially_retracted: m("Read the notice to see which parts are withdrawn and whether your use depends on them."),
  expression_of_concern: m("The work is not retracted. Read the concern notice and decide whether your use needs a caveat."),
  corrected: m("Usually still citable. Check the correction and use the corrected values."),
  reinstated: m("The work was reinstated. Check the history before citing."),
  withdrawn: m("Read the withdrawal notice before relying on this work."),
  removed: m("The work was removed. Read the notice before relying on it."),
  unknown: m("Sources give an unclear status. Check the publisher page."),
};
export const NO_NOTICE = m("No notice for this work in the Retraction Watch snapshot. That does not certify the work.");

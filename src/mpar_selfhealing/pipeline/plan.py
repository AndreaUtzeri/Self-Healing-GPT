import re
import logging
from typing import Dict, List, Optional, Tuple
from difflib import SequenceMatcher

logger = logging.getLogger(__name__)


class CitationPlanSimple:
    def __init__(
        self,
        verifier,
        title_threshold: float = 0.97,
        author_ratio_threshold: float = 0.97,
        et_al_ratio_threshold: float = 0.6,
        truncated_title_ratio: float = 0.65,
        min_truncated_length: int = 15,
    ):
        self.verifier = verifier
        self.title_threshold = title_threshold
        self.author_ratio_threshold = author_ratio_threshold
        self.et_al_ratio_threshold = et_al_ratio_threshold
        self.truncated_title_ratio = truncated_title_ratio
        self.min_truncated_length = min_truncated_length

    # --------------------------
    # Normalization
    # --------------------------
    def _normalize_text(self, text: str) -> str:
        text = text.lower()
        text = re.sub(r"[^\w\s]", "", text, flags=re.UNICODE)
        text = re.sub(r"\s+", " ", text).strip()
        return text

    def _extract_last_names(self, authors: List[str]) -> List[str]:
        last_names = []
        for a in authors:
            tokens = self._normalize_text(a).split()
            if tokens:
                last_names.append(tokens[-1])
        return last_names

    # --------------------------
    # Asymmetric author matching
    # --------------------------
    def _compare_authors(
        self, authors_ref: List[str], authors_meta: List[str]
    ) -> bool:
        if not authors_ref or not authors_meta:
            return False

        ref_last = self._extract_last_names(authors_ref)
        meta_last = self._extract_last_names(authors_meta)

        if not ref_last or not meta_last:
            return False

        ref_set = set(ref_last)
        meta_set = set(meta_last)
        matches = len(ref_set & meta_set)

        # et al. case
        if len(ref_set) <= len(meta_set) * self.et_al_ratio_threshold:
            result = matches == len(ref_set)
            logger.info(
                "    Author check (et al. mode) | ref=%s | meta=%s | matches=%d | result=%s",
                ref_set, meta_set, matches, result
            )
            return result

        # symmetric case
        ratio = matches / max(len(ref_set), len(meta_set))
        result = ratio >= self.author_ratio_threshold
        logger.info(
            "    Author check (symmetric mode) | ref=%s | meta=%s | matches=%d | ratio=%.2f | result=%s",
            ref_set, meta_set, matches, ratio, result
        )
        return result

    # --------------------------
    # Title matching
    # --------------------------
    def _compare_title(
        self, title_ref: Optional[str], title_meta: Optional[str]
    ) -> bool:
        if not title_ref or not title_meta:
            return False

        t_ref = self._normalize_text(title_ref)
        t_meta = self._normalize_text(title_meta)

        # truncated case
        if len(t_ref) < len(t_meta) * self.truncated_title_ratio:
            result = t_meta.startswith(t_ref) and len(t_ref) >= self.min_truncated_length
            logger.info(
                "    Title check (truncated mode) | ref=%r | meta=%r | result=%s",
                t_ref[:60], t_meta[:60], result
            )
            return result

        ratio = SequenceMatcher(None, t_ref, t_meta).ratio()
        result = ratio >= self.title_threshold
        logger.info(
            "    Title check (full mode) | ratio=%.4f | threshold=%.2f | result=%s | ref=%r | meta=%r",
            ratio, self.title_threshold, result, t_ref[:60], t_meta[:60]
        )
        return result

    # --------------------------
    # Verification
    # --------------------------
    def verify_reference(self, ref: Dict) -> Dict:
        parsed = ref.get("parsed", {})

        doi     = parsed.get("doi")
        authors = parsed.get("authors")
        year    = parsed.get("year")
        title   = parsed.get("title")

        logger.info(
            "  Verifying | doi=%s | authors=%s | year=%s | title=%s",
            doi, authors, year, title
        )

        if not doi:
            logger.info("  → status=insufficient_metadata (no DOI present)")
            return {
                "status": "insufficient_metadata",
                "reason": "Missing DOI → cannot safely verify",
                "crossref_matches": []
            }

        logger.info("  Calling Crossref for DOI: %s", doi)
        valid, crossref_meta = self.verifier.verify_doi(doi)

        logger.info(
            "  Crossref result | valid=%s | crossref_title=%s | crossref_year=%s | crossref_authors=%s",
            valid,
            crossref_meta.get("title")   if crossref_meta else None,
            crossref_meta.get("year")    if crossref_meta else None,
            crossref_meta.get("authors") if crossref_meta else None,
        )

        if not valid:
            logger.info("  → status=invalid_doi (DOI not found in Crossref)")
            return {
                "status": "invalid_doi",
                "reason": "DOI not found in Crossref",
                "crossref_metadata": None
            }

        checks: List[Tuple[str, bool]] = []

        if authors:
            author_match = self._compare_authors(authors, crossref_meta.get("authors", []))
            checks.append(("authors", author_match))

        if year:
            year_match = year == crossref_meta.get("year")
            logger.info(
                "    Year check | ref=%s | crossref=%s | result=%s",
                year, crossref_meta.get("year"), year_match
            )
            checks.append(("year", year_match))

        if title:
            title_match = self._compare_title(title, crossref_meta.get("title"))
            checks.append(("title", title_match))

        if not checks:
            logger.info("  → status=doi_only_verified (DOI valid, no metadata to cross-check)")
            return {
                "status": "doi_only_verified",
                "reason": "DOI valid but no metadata to cross-check",
                "crossref_metadata": crossref_meta
            }

        check_dict = dict(checks)
        contradictions = [name for name, ok in checks if not ok]

        logger.info(
            "  Check summary | fields=%s | contradictions=%s",
            check_dict, contradictions
        )

        if contradictions:
            logger.info("  → status=metadata_mismatch | contradicted_fields=%s", contradictions)
            return {
                "status": "metadata_mismatch",
                "contradicted_fields": contradictions,
                "author_match": check_dict.get("authors"),
                "year_match": check_dict.get("year"),
                "title_match": check_dict.get("title"),
                "crossref_metadata": crossref_meta
            }

        logger.info("  → status=verified | checked_fields=%s", list(check_dict.keys()))
        return {
            "status": "verified",
            "checked_fields": list(check_dict.keys()),
            "author_match": check_dict.get("authors"),
            "year_match": check_dict.get("year"),
            "title_match": check_dict.get("title"),
            "crossref_metadata": crossref_meta
        }

    # --------------------------
    # Main
    # --------------------------
    def run(self, monitor_output: List[Dict]) -> Dict:
        logger.info("PLAN started | total refs to verify: %d", len(monitor_output))
        results = {}

        for ref in monitor_output:
            ref_id = ref.get("id", "unknown")
            logger.info(
                "--- PLAN processing ref_id=%s | detected_form=%r",
                ref_id, ref.get("detected_form")
            )
            verification = self.verify_reference(ref)

            results[ref_id] = {
                "detected_form": ref.get("detected_form"),
                "parsed": ref.get("parsed"),
                "location": ref.get("location"),
                "verification": verification
            }

        status_summary = {k: v["verification"]["status"] for k, v in results.items()}
        logger.info("PLAN completed | status summary: %s", status_summary)

        return results
import re
import logging
from typing import Dict, Any, List, Tuple

logger = logging.getLogger(__name__)


class CitationAct:
    """
    Corrects, normalizes, or removes citations
    based on the PLAN results.
    """

    def __init__(self):
        pass

    # --------------------------------------------------------------
    # 1. Reconstruct correct citation
    # --------------------------------------------------------------
    def _format_correct_reference(self, metadata: Dict[str, Any], doi: str) -> str:
        authors = metadata.get("authors", [])
        year    = metadata.get("year", "n.d.")
        title   = metadata.get("title", "Unknown title")
        venue   = metadata.get("venue", "Unknown venue")

        if len(authors) == 0:
            author_str = ""
        elif len(authors) == 1:
            author_str = authors[0]
        else:
            author_str = f"{authors[0]} et al."

        return f"{author_str} ({year}). {title}. {venue}. https://doi.org/{doi}"

    # --------------------------------------------------------------
    # 2. Build replacement
    # --------------------------------------------------------------
    def _build_replacement(self, ref_data: Dict[str, Any]) -> str:
        detected     = ref_data["detected_form"]
        parsed       = ref_data["parsed"]
        verification = ref_data["verification"]
        status       = verification["status"]

        if status == "verified":
            doi           = parsed.get("doi")
            crossref_meta = verification.get("crossref_metadata", {})
            replacement   = self._format_correct_reference(crossref_meta, doi)
            logger.info(
                "    _build_replacement | status=verified | doi=%s → %r",
                doi, replacement[:80]
            )
            return replacement

        if status == "invalid_doi":
            logger.info(
                "    _build_replacement | status=invalid_doi | detected=%r → [[OMIT_INVALID_DOI]]",
                detected
            )
            return "[[OMIT_INVALID_DOI]]"

        if status == "insufficient_metadata":
            replacement = f"{detected} [UNVERIFIABLE]"
            logger.info(
                "    _build_replacement | status=insufficient_metadata | detected=%r → %r",
                detected, replacement
            )
            return replacement

        if status == "metadata_mismatch":
            replacement = f"{detected} [CONTRADICTION]"
            logger.info(
                "    _build_replacement | status=metadata_mismatch | detected=%r → %r",
                detected, replacement
            )
            return replacement

        if status == "doi_only_verified":
            replacement = f"{detected} [DOI_VERIFIED_ONLY]"
            logger.info(
                "    _build_replacement | status=doi_only_verified | detected=%r → %r",
                detected, replacement
            )
            return replacement

        # Fallback
        logger.warning(
            "    _build_replacement | unknown status=%r | falling back to original detected=%r",
            status, detected
        )
        return detected

    # --------------------------------------------------------------
    # 3. Apply transformations (SAFE, offset-based)
    # --------------------------------------------------------------
    def apply(self, text: str, plan_output: Dict[str, Dict]) -> str:
        """
        Applies transformations using exact character offsets.
        """
        logger.info("ACT started | refs to process: %d", len(plan_output))

        replacements: List[Tuple[int, int, str]] = []

        for ref_id, ref_data in plan_output.items():
            location = ref_data.get("location")

            if not location:
                logger.warning("ACT | ref_id=%s has no location info, skipping", ref_id)
                continue

            start = location.get("start")
            end   = location.get("end")

            if start is None or end is None:
                logger.warning(
                    "ACT | ref_id=%s has incomplete location (start=%s, end=%s), skipping",
                    ref_id, start, end
                )
                continue

            logger.info(
                "ACT | ref_id=%s | status=%s | location=[%d:%d]",
                ref_id,
                ref_data["verification"]["status"],
                start,
                end,
            )
            replacement = self._build_replacement(ref_data)
            replacements.append((start, end, replacement))

        # apply from end to start to preserve offsets
        replacements.sort(key=lambda x: x[0], reverse=True)

        logger.info("ACT applying %d replacement(s) (end-to-start order)", len(replacements))

        adapted = text
        for start, end, replacement in replacements:
            original_fragment = adapted[start:end]
            adapted = adapted[:start] + replacement + adapted[end:]
            logger.info(
                "ACT replaced [%d:%d] %r → %r",
                start, end,
                original_fragment[:60],
                replacement[:60],
            )

        logger.info("ACT completed")
        return adapted
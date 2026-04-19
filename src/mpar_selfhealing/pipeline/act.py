import re
from typing import Dict, Any, List, Tuple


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
        year = metadata.get("year", "n.d.")
        title = metadata.get("title", "Unknown title")
        venue = metadata.get("venue", "Unknown venue")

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
        detected = ref_data["detected_form"]
        parsed = ref_data["parsed"]
        verification = ref_data["verification"]
        status = verification["status"]

        if status == "verified":
            doi = parsed.get("doi")
            crossref_meta = verification.get("crossref_metadata", {})
            return self._format_correct_reference(crossref_meta, doi)

        if status == "invalid_doi":
            return "[[OMIT_INVALID_DOI]]"

        if status == "insufficient_metadata":
            return f"{detected} [UNVERIFIABLE]"

        if status == "metadata_mismatch":
            return f"{detected} [CONTRADICTION]"

        if status == "doi_only_verified":
            return f"{detected} [DOI_VERIFIED_ONLY]"

        return detected  # fallback to original if unknown status

    # --------------------------------------------------------------
    # 3. Apply transformations (SAFE, offset-based)
    # --------------------------------------------------------------
    def apply(self, text: str, plan_output: Dict[str, Dict]) -> str:
        """
        Applies transformations using exact character offsets.
        """

        replacements: List[Tuple[int, int, str]] = []

        for ref_id, ref_data in plan_output.items():
            location = ref_data.get("location")
            if not location:
                continue  # skip if no position info

            start = location.get("start")
            end = location.get("end")

            if start is None or end is None:
                continue

            replacement = self._build_replacement(ref_data)

            replacements.append((start, end, replacement))

        # IMPORTANT: apply from end to start
        replacements.sort(key=lambda x: x[0], reverse=True)

        adapted = text

        for start, end, replacement in replacements:
            adapted = adapted[:start] + replacement + adapted[end:]

        return adapted
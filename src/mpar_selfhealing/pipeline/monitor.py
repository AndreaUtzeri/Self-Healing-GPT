import logging
from typing import List, Dict

logger = logging.getLogger(__name__)


class CitationMonitorLLM:
    def __init__(self, client):
        self.client = client

        self.schema = {
            "name": "citation_extraction",
            "schema": {
                "type": "object",
                "properties": {
                    "citations": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "id": {"type": "string"},
                                "detected_form": {"type": "string"},
                                "location": {
                                    "type": "object",
                                    "properties": {
                                        "start": {"type": "integer"},
                                        "end": {"type": "integer"}
                                    },
                                    "required": ["start", "end"]
                                },
                                "parsed": {
                                    "type": "object",
                                    "properties": {
                                        "doi": {"type": ["string", "null"]},
                                        "authors": {
                                            "type": ["array", "null"],
                                            "items": {"type": "string"}
                                        },
                                        "title": {"type": ["string", "null"]},
                                        "year": {"type": ["integer", "null"]},
                                        "venue": {"type": ["string", "null"]}
                                    }
                                },
                                "context": {"type": "string"}
                            },
                            "required": [
                                "id",
                                "detected_form",
                                "location",
                                "parsed",
                                "context"
                            ]
                        }
                    }
                },
                "required": ["citations"]
            }
        }

    def extract_references(self, text: str) -> List[Dict]:
        logger.info("MONITOR started | text_length=%d chars", len(text))

        if not text or not text.strip():
            logger.info("MONITOR skipped: empty text")
            return []

        system_prompt = (
            "You are a strict citation monitoring agent. "
            "You MUST output only valid JSON and must NOT infer information. "
        )

        extraction_spec = """
            You are a citation monitoring agent.

            TASK:
            Detect *all* bibliographic references in the text, even if incomplete, ambiguous,
            partially incorrect, or not formally structured.

            You must detect references expressed as:
            - DOIs (e.g., https://doi.org/10.1038/nphys1170)
            - Plain DOI mentions (e.g., DOI: 10.1000/xyz123)
            - Numeric citations ([1], [12], etc.)
            - Author–year citations (e.g., Smith et al. 2020)
            - Titles presented as citations
            - Any text fragment that *resembles* a citation, even if malformed or partial

            IMPORTANT RULES:
            AUTHOR EXTRACTION RULES:
            - Extract authors ONLY if their surnames explicitly appear in the text.
            - If a citation is in the form "Lastname et al.", extract only the explicit surname (e.g., ["LeCun"]).
            - If a citation is in the form "Lastname & Lastname", extract both surnames (e.g., ["Ioffe", "Szegedy"]).
            - Do NOT invent or guess missing authors.
            - Do NOT expand "et al." into full author lists.

            GENERAL RULES:
            - Do NOT infer metadata that is not explicitly present.
            - Extract only what explicitly appears in the text.
            - If a field is not explicitly stated, set it to null.
            - Do NOT rewrite or "clean up" the reference text.

            OUTPUT FORMAT (MANDATORY):

            A single JSON array of objects:

            [
            {
                "id": "ref_01",
                "detected_form": "string",
                "location": { "start": int, "end": int },
                "parsed": {
                    "doi": string | null,
                    "authors": [string] | null,
                    "title": string | null,
                    "year": int | null,
                    "venue": string | null
                },
                "context": "string"
            }
            ]

            RESTRICTIONS:
            - Your final answer MUST start with '[' and end with ']'.
            - No explanations, no markdown, no text outside the JSON array.
            - If you include text outside the JSON, the system will fail.
        """

        prefix = f"{extraction_spec}\n\nTEXT TO ANALYZE:\n"
        prompt = prefix + text

        logger.info("MONITOR calling LLM for citation extraction")
        result = self.client.generate_structured(
            system=system_prompt,
            user=prompt,
            schema=self.schema
        )

        citations = result["data"].get("citations", [])
        logger.info("MONITOR extracted %d citation(s) from LLM response", len(citations))

        offset = len(prefix)
        for c in citations:
            if "location" in c:
                c["location"]["start"] -= offset
                c["location"]["end"] -= offset

            logger.info(
                "  Citation | id=%s | detected_form=%r | doi=%s | authors=%s | year=%s | title=%s",
                c.get("id"),
                c.get("detected_form"),
                c.get("parsed", {}).get("doi"),
                c.get("parsed", {}).get("authors"),
                c.get("parsed", {}).get("year"),
                c.get("parsed", {}).get("title"),
            )

        logger.info("MONITOR completed")
        return citations
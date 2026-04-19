import re
import logging
from typing import List, Tuple


logger = logging.getLogger(__name__)


class CitationRefiner:
    def __init__(self, client):
        self.client = client

    # --------------------------------------------------------------
    # Utility: detect placeholders
    # --------------------------------------------------------------
    def _contains_placeholder(self, sentence: str) -> bool:
        return any(tag in sentence for tag in [
            "[[OMIT",
            "[UNVERIFIABLE]",
            "[CONTRADICTION]",
            "[DOI_VERIFIED_ONLY]"
        ])

    # --------------------------------------------------------------
    # Safe sentence split
    # --------------------------------------------------------------
    def _split_sentences(self, text: str) -> List[str]:
        return re.split(r'(?<=[.!?])\s+', text)

    # --------------------------------------------------------------
    # Batch refinement
    # --------------------------------------------------------------
    def refine_text(self, text: str) -> Tuple[str, dict]:
        logger.debug("Starting refinement process")

        sentences = self._split_sentences(text)

        # Keep order (NO set)
        sentences_to_refine = [
            s for s in sentences if self._contains_placeholder(s)
        ]

        if not sentences_to_refine:
            logger.debug("No sentences to refine")
            return text, {}

        content = (
            "You are an assistant that corrects grammar and syntax of academic texts. "
            "Remove any placeholder tokens such as [[OMIT_INVALID_DOI]], [UNVERIFIABLE], "
            "[CONTRADICTION], or [DOI_VERIFIED_ONLY], and rewrite the sentences in a fluent way. "
            "Return the corrected sentences in the SAME ORDER, separated ONLY by '---'. "
            "Do not add any extra text."
        )

        joined = "\n---\n".join(sentences_to_refine)
        prompt = f"Here are the sentences to correct:\n\n{joined}"

        response = self.client.generate_text(content, prompt)
        output_text = response["text"]

        refined_sentences = [s.strip() for s in output_text.split('---') if s.strip()]

        # Strict validation (conservative)
        if len(refined_sentences) != len(sentences_to_refine):
            logger.warning("Mismatch in refined sentences count → skipping refinement")
            return text, response

        # Replace sequentially (controlled)
        final_text = text
        for original, refined in zip(sentences_to_refine, refined_sentences):
            final_text = final_text.replace(original, refined, 1)

        return final_text, response

    # --------------------------------------------------------------
    # Full text refinement (fallback)
    # --------------------------------------------------------------
    def refine_full_text(self, text: str) -> Tuple[str, dict]:

        content = (
            "You are an assistant that corrects grammar and syntax of academic texts. "
            "Remove any placeholder tokens such as [[OMIT_INVALID_DOI]], [UNVERIFIABLE], "
            "[CONTRADICTION], or [DOI_VERIFIED_ONLY]. "
            "Do not change the meaning of the text."
        )

        prompt = f"Rewrite the following text:\n\n{text}"

        response = self.client.generate_text(content, prompt)
        logger.debug("Full text refinement completed")

        return response["text"], response
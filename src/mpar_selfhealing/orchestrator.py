import time
import logging
from typing import Dict, Any, List, Optional

from mpar_selfhealing.pipeline.monitor import CitationMonitorLLM
from mpar_selfhealing.pipeline.plan import CitationPlanSimple
from mpar_selfhealing.pipeline.act import CitationAct
from mpar_selfhealing.clients.crossref_client import CitationVerifier
from mpar_selfhealing.pipeline.review import CitationRefiner
from mpar_selfhealing.clients.openai_client import OpenAIClient


logger = logging.getLogger(__name__)


class SelfHealingLayerV2:
    """
    Complete pipeline:
    MONITOR → PLAN → ACT → (optional) REVIEW
    """

    def __init__(
        self,
        model: str = "gpt-4o-mini",
        enable_refinement: bool = True,
    ):
        self.client = OpenAIClient(model=model)

        self.monitor = CitationMonitorLLM(self.client)
        self.verifier = CitationVerifier()
        self.plan = CitationPlanSimple(self.verifier)
        self.act = CitationAct()
        self.refiner = CitationRefiner(self.client)

        self.enable_refinement = enable_refinement

    def process_text(self, text: str) -> Dict[str, Any]:
        start_total = time.time()

        # --------------------------
        # 1. MONITOR
        # --------------------------
        start = time.time()
        try:
            monitor_output: List[Dict] = self.monitor.extract_references(text)
        except Exception as e:
            logger.exception("MONITOR stage failed")
            return {"error": "monitor_failed", "details": str(e)}

        monitor_time = time.time() - start

        # --------------------------
        # 2. PLAN
        # --------------------------
        start = time.time()
        try:
            plan_output: Dict[str, Dict] = self.plan.run(monitor_output)
        except Exception as e:
            logger.exception("PLAN stage failed")
            return {"error": "plan_failed", "details": str(e)}

        plan_time = time.time() - start

        # --------------------------
        # 3. ACT
        # --------------------------
        start = time.time()
        try:
            adapted_text = self.act.apply(text, plan_output)
        except Exception as e:
            logger.exception("ACT stage failed")
            return {"error": "act_failed", "details": str(e)}

        act_time = time.time() - start

        # --------------------------
        # 4. REVIEW (optional)
        # --------------------------
        refined_text: Optional[str] = None
        review_stats: Optional[Dict] = None

        if self.enable_refinement:
            start = time.time()
            try:
                refined_text, review_stats = self.refiner.refine_text(adapted_text)
            except Exception as e:
                logger.exception("REVIEW stage failed")
                refined_text = adapted_text
                review_stats = {"error": str(e)}

            review_time = time.time() - start
        else:
            refined_text = adapted_text
            review_stats = {}
            review_time = 0.0

        total_time = time.time() - start_total

        # --------------------------
        # OUTPUT
        # --------------------------
        return {
            "original_text": text,
            "monitor_output": monitor_output,
            "plan_output": plan_output,
            "adapted_text": adapted_text,
            "refined_text": refined_text,
            "metrics": {
                "monitor_time": monitor_time,
                "plan_time": plan_time,
                "act_time": act_time,
                "review_time": review_time,
                "total_time": total_time,
                "num_references": len(monitor_output),
            },
            "review_stats": review_stats,
        }
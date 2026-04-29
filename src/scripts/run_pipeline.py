import logging
import os
from mpar_selfhealing.orchestrator import SelfHealingLayerV2

def setup_logging():
    
    base_dir = os.path.dirname(os.path.abspath(__file__))
    log_dir  = os.path.join(base_dir, "logs")
    os.makedirs(log_dir, exist_ok=True)
    log_path = os.path.join(log_dir, "pipeline.log")

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        handlers=[
            logging.FileHandler(log_path, encoding="utf-8"),
            logging.StreamHandler()
        ],
        force=True
    )

    
    print(f"[LOG] Logging su file: {log_path}")

def main():
    setup_logging()
    logger = logging.getLogger(__name__)
    logger.info("MAIN started")

    pipeline = SelfHealingLayerV2(
        model="gpt-4o-mini",
        enable_refinement=True
    )

    text = """
    Recent studies (Smith et al. 2020) show improvements in NLP systems.
    Another work DOI: 10.1038/nphys1170 confirms this trend.
    """

    result = pipeline.process_text(text)

    print("\n================ PIPELINE OUTPUT ================\n")
    print("ORIGINAL TEXT:\n", result["original_text"])
    print("\nADAPTED TEXT:\n", result["adapted_text"])
    print("\nREFINED TEXT:\n", result["refined_text"])
    print("\nMETRICS:\n", result["metrics"])

    logger.info("MAIN completed")

if __name__ == "__main__":
    main()
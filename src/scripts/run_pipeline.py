from mpar_selfhealing.orchestrator import SelfHealingLayerV2


def main():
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


if __name__ == "__main__":
    main()
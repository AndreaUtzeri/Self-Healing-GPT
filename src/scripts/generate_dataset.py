import argparse
import json
import os
import sys

# Add the src directory to the python path so imports work correctly when run from CLI
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from mpar_selfhealing.benchmark.data_test_generator import CrossrefDatasetGenerator, DatasetCorruptor

def main():
    parser = argparse.ArgumentParser(description="Generate Ground Truth and Corrupted Datasets.")
    parser.add_argument("--input", required=True, help="Path to a .txt file containing DOIs (one per line).")
    parser.add_argument("--email", required=True, help="Email address required for polite Crossref API access.")
    parser.add_argument("--out_dir", default=".", help="Directory to save the JSON files.")
    
    args = parser.parse_args()

    # 1. Read DOIs from text file
    if not os.path.exists(args.input):
        print(f"Error: Input file '{args.input}' not found.")
        return

    with open(args.input, 'r') as f:
        review_dois = [line.strip() for line in f if line.strip()]

    print(f"Loaded {len(review_dois)} parent DOIs from {args.input}.")

    # 2. Generate Ground Truth Dataset
    scraper = CrossrefDatasetGenerator(email=args.email)
    all_ground_truth = []
    current_id = 1

    for paper_doi in review_dois:
        extracted_refs = scraper.scrape_review_paper(paper_doi, start_id=current_id)
        all_ground_truth.extend(extracted_refs)
        current_id += len(extracted_refs)

    # 3. Corrupt Dataset
    print("\nApplying error injections to generate altered dataset (70% altered, 30% pristine)...")
    corruptor = DatasetCorruptor(pristine_ratio=0.30)
    altered_dataset = corruptor.corrupt_dataset(all_ground_truth)

    # 4. Save Outputs
    os.makedirs(args.out_dir, exist_ok=True)
    
    gt_path = os.path.join(args.out_dir, "ground_truth_references.json")
    altered_path = os.path.join(args.out_dir, "altered_references.json")

    with open(gt_path, "w", encoding="utf-8") as f:
        json.dump({"true_references": all_ground_truth}, f, indent=2, ensure_ascii=False)

    with open(altered_path, "w", encoding="utf-8") as f:
        json.dump({"altered_references": altered_dataset}, f, indent=2, ensure_ascii=False)

    print(f"\nDone!")
    print(f" - Ground truth saved to: {gt_path} ({len(all_ground_truth)} references)")
    print(f" - Altered dataset saved to: {altered_path} ({len(altered_dataset)} references)")

if __name__ == "__main__":
    main()
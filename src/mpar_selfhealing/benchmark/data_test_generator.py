import requests
import time
import random
import copy
from typing import Dict, List, Optional

class CrossrefDatasetGenerator:
    def __init__(self, email: str):
        self.headers = {"User-Agent": f"SelfHealingDatasetGenerator (mailto:{email})"}
        self.base_url = "https://api.crossref.org/works/"

    def _extract_authors(self, message: Dict) -> List[str]:
        authors = message.get("author", [])
        return [a["family"] for a in authors if "family" in a][:5]

    def _extract_year(self, message: Dict) -> Optional[int]:
        for f in ["published-print", "published-online", "issued"]:
            parts = message.get(f, {}).get("date-parts", [[]])
            if parts and len(parts[0]) > 0:
                return parts[0][0]
        return None

    def _map_to_broad_category(self, subjects: List[str], venue: str) -> str:
        categories = {
            "Computer Science": ["computer", "artificial intelligence", "software", "information systems", "data", "computation", "algorithm", "machine learning"],
            "Medicine & Health": ["medicine", "health", "clinical", "nursing", "medical", "disease", "cardiology", "jama", "lancet", "oncology"],
            "Physics": ["physics", "astronomy", "optics", "acoustics", "quantum", "physical"],
            "Mathematics": ["mathematics", "algebra", "geometry", "statistics", "probability", "math"],
            "Biology": ["biology", "genetics", "neuroscience", "ecology", "botany", "zoology", "bio"],
            "Chemistry & Materials": ["chemistry", "materials", "polymer", "chemical", "chem"],
            "Economics & Business": ["economics", "finance", "business", "management", "accounting", "econ"],
            "Engineering": ["engineering", "mechanics", "manufacturing", "aerospace", "ieee"],
            "Humanities & Social Sciences": ["history", "philosophy", "sociology", "psychology", "literature", "art"]
        }

        search_pool = " ".join(subjects).lower()
        if venue:
            search_pool += " " + venue.lower()

        if not search_pool.strip():
            return "Unknown"

        for broad_area, keywords in categories.items():
            if any(kw in search_pool for kw in keywords):
                return broad_area

        return "Unknown / Multidisciplinary"

    def fetch_pristine_metadata(self, doi: str, ref_id: str) -> Optional[Dict]:
        url = self.base_url + doi
        try:
            response = requests.get(url, headers=self.headers, timeout=5)
            if response.status_code == 200:
                message = response.json()["message"]
                
                title = message.get("title", [None])[0]
                authors = self._extract_authors(message)
                year = self._extract_year(message)
                venue = message.get("container-title", [None])[0]
                venue_str = venue or ""
                
                raw_subjects = message.get("subject", [])
                area_of_expertise = self._map_to_broad_category(raw_subjects, venue_str)
                
                item_type = message.get("type", "unknown")
                is_preprint = (item_type == "posted-content")

                if title and authors and year:
                    return {
                        "id": ref_id,
                        "authors": authors,
                        "year": year,
                        "doi": message.get("DOI"),
                        "title": title,
                        "venue": venue or "Unknown Venue",
                        "area_of_expertise": area_of_expertise,
                        "type": item_type,
                        "is_preprint": is_preprint
                    }
            return None
        except Exception as e:
            print(f"  [!] Failed to fetch metadata for {doi}: {e}")
            return None

    def scrape_review_paper(self, review_doi: str, start_id: int = 1) -> List[Dict]:
        print(f"\nFetching reference list for parent paper: {review_doi}...")
        url = self.base_url + review_doi
        
        try:
            response = requests.get(url, headers=self.headers, timeout=10)
            if response.status_code != 200:
                print(f"Error fetching parent paper. Status code: {response.status_code}")
                return []

            data = response.json()
            references = data["message"].get("reference", [])
            print(f"Found {len(references)} total references in the paper.")

            ref_dois = [ref["DOI"] for ref in references if "DOI" in ref]
            print(f"Found {len(ref_dois)} references with explicit DOIs.")

            ground_truth_list = []
            current_id = start_id

            print("Fetching pristine metadata for each reference...")
            for i, doi in enumerate(ref_dois):
                time.sleep(0.1) 
                
                ref_id = f"GT{current_id:03d}"  
                pristine_data = self.fetch_pristine_metadata(doi, ref_id)
                
                if pristine_data:
                    ground_truth_list.append(pristine_data)
                    current_id += 1
                
                if (i + 1) % 10 == 0:
                    print(f"  Processed {i + 1}/{len(ref_dois)}...")

            return ground_truth_list

        except Exception as e:
            print(f"Error scraping review paper: {e}")
            return []

class DatasetCorruptor:
    def __init__(self, pristine_ratio=0.30):
        self.pristine_ratio = pristine_ratio
        self.error_types = [
            "Non-existent DOI",
            "Incorrect DOI Metadata",
            "Fabricated or Underspecified Citation"
        ]

    def corrupt_dataset(self, ground_truth: List[Dict]) -> List[Dict]:
        altered_dataset = []
        for item in ground_truth:
            # Create a deep copy so we don't modify the ground truth in memory
            new_item = copy.deepcopy(item)
            
            # Determine if this row stays pristine (approx 30%)
            if random.random() < self.pristine_ratio:
                new_item["is_altered"] = False
                new_item["alteration_type"] = "None"
            else:
                new_item["is_altered"] = True
                error_choice = random.choice(self.error_types)
                new_item["alteration_type"] = error_choice
                
                # Apply specific corruption logic
                if error_choice == "Non-existent DOI":
                    # Keep metadata, mangle the DOI suffix to ensure it doesn't exist
                    if new_item.get("doi"):
                        parts = new_item["doi"].split('/')
                        if len(parts) > 1:
                            fake_suffix = f"fake.{random.randint(10000, 99999)}.{parts[-1][:4]}"
                            new_item["doi"] = f"{parts[0]}/{fake_suffix}"
                        else:
                            new_item["doi"] = f"10.9999/fabricated.doi.{random.randint(1000, 9999)}"
                
                elif error_choice == "Incorrect DOI Metadata":
                    # Keep real DOI, hallucinate the text details
                    new_item["title"] = "A Study on " + "".join(random.choices("abcdefghijklmnopqrstuvwxyz", k=10)) + " Dynamics"
                    new_item["authors"] = ["Fabricated, A.", "Hallucination, B."]
                    new_item["venue"] = "Journal of Fictional Research"
                    new_item["year"] = random.randint(2000, 2024)
                
                elif error_choice == "Fabricated or Underspecified Citation":
                    # Remove strict identifiers, simulate a lazy "Author (Year)" reference
                    new_item["doi"] = None
                    new_item["title"] = None
                    new_item["venue"] = None
                    # Keep only one author to make it heavily underspecified
                    if new_item.get("authors"):
                        new_item["authors"] = [new_item["authors"][0]]
                    
            altered_dataset.append(new_item)
            
        return altered_dataset
import sys, json, requests

def search_papers(query, limit=5):
    url = f"https://api.openalex.org/works?search={requests.utils.quote(query)}&per_page={limit}"
    headers = {"User-Agent": "PacesResearchBrowser/1.0 (mailto:researcher@university.edu)"}
    
    try:
        r = requests.get(url, headers=headers, timeout=10)
        if r.status_code != 200:
            print(f"Error {r.status_code}: {r.text}")
            return []
        
        data = r.json()
        results = data.get("results", [])
        parsed = []
        for p in results:
            title = p.get("title", "Untitled")
            year = p.get("publication_year", "N/A")
            doi = p.get("doi", "N/A")
            citations = p.get("cited_by_count", 0)
            
            # Authors
            authors = [a.get("author", {}).get("display_name", "") for a in p.get("authorships", [])]
            author_str = ", ".join(authors[:3]) + (" et al." if len(authors) > 3 else "")
            
            # Venue
            source = p.get("primary_location", {}).get("source", {})
            venue = source.get("display_name", "N/A") if source else "N/A"
            
            # Abstract
            abstract_dict = p.get("abstract_inverted_index")
            abstract = ""
            if abstract_dict:
                # Reconstruct abstract from inverted index
                word_positions = []
                for word, positions in abstract_dict.items():
                    for pos in positions:
                        word_positions.append((pos, word))
                word_positions.sort()
                abstract = " ".join([w for _, w in word_positions])
                
            parsed.append({
                "title": title,
                "year": year,
                "authors": author_str,
                "venue": venue,
                "citations": citations,
                "doi": doi,
                "abstract": abstract[:400] + "..." if len(abstract) > 400 else abstract
            })
        return parsed
    except Exception as e:
        print(f"Exception: {e}")
        return []

if __name__ == "__main__":
    q = " ".join(sys.argv[1:]) if len(sys.argv) > 1 else "sub-byte quantization risc-v edge"
    print(f"Searching OpenAlex for: '{q}'...\n")
    papers = search_papers(q, limit=5)
    for i, p in enumerate(papers, 1):
        print(f"[{i}] {p['title']} ({p['year']})")
        print(f"    Authors:   {p['authors']}")
        print(f"    Venue:     {p['venue']} | Citations: {p['citations']}")
        print(f"    DOI:       {p['doi']}")
        print(f"    Summary:   {p['abstract']}\n")

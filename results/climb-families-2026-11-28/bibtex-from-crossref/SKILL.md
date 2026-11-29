# bibtex-from-crossref

## Output Format
@article{...}

## Rules
1. Verify all required fields are present and non‑empty.
2. Parse the citation text according to its entry type.
3. Normalize title, venue, volume, pages, DOI, and author family names.
4. Output a single BibTeX entry; do not wrap in code fences.
5. If any required field is missing or empty, return the exact JSON `{"status": "needs_more_data", "missing": [<missing field names>]}` and stop.

## Send-Back Rule
When a required input field is absent, null, or empty, output the JSON object above and terminate without further processing.

## Traps
- Do not include extra prose or triple‑backticks.
- Do not guess missing fields; always report what is absent.
- Ensure the BibTeX entry ends with a closing brace `}`.

## Examples
### Example 1
Input: `{"citation_text": "Yao, X. (2021). Possessing Polynesians: ...", "entry_type": "article"}`  
Output:  
```bibtex
@article{yao2021,
  author = {Yao, Xine},
  title = {Possessing Polynesians: The Science of Settler Colonial Whiteness in Hawai’i and Oceania by Maile Arvin},
  journal = {Journal of Asian American Studies},
  year = {2021},
  volume = {24},
  pages = {337-340},
  doi = {10.1353/jaas.2021.0026}
}
```  

### Example 2
Input: `{"citation_text": "Taylor, J. (2021). Safe as Houses: ...", "entry_type": "article"}`  
Output:  
```bibtex
@article{taylor2021,
  author = {Taylor, Justin},
  title = {Safe as Houses: On Dana Spiotta’s Wayward},
  journal = {Sewanee Review},
  year = {2021},
  volume = {129},
  pages = {742-761},
  doi = {10.1353/sew.2021.0059}
}
```  

### Example 3
Input: `{"citation_text": "..."}` (missing `entry_type`)  
Output:  
```bibtex-from-crossref
{"status": "needs_more_data", "missing": ["entry_type"]}
```

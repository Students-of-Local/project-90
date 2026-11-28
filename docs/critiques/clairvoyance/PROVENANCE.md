# Provenance: Clairvoyance Artisan Cards Exhibit & O*NET 31.0 Mapping

## Citation

Clairvoyance Artisan Cards exhibit by hatcher, clairvoyanceai.com, from a critic's examples.

## Exhibit Source

- **Exhibit URL:** https://www.clairvoyanceai.com/gallery/exhibit/clairvoyance-artisan-cards
- **How obtained:** Public marketplace listing endpoint returned the exhibit bundle URL; extracted via `curl` and `jq` (read-only).
- **Retrieved:** 2026-11-28 ~8:55 AM ET (13:55 UTC)
- **Exhibit bundle JSON SHA-256:** `a6f7e9f2d9122b891f1e23f9ebca7e6731851c8c87c750a8cdd26f57f2768610` (equals the marketplace listing's `content_hash`)
- **Independent export verification:** Donovan Baney's independent export matches byte-for-byte after canonical JSON serialization over fields `num,name,fit,domain,risk,human,similar,outcomes,desc` with sorted keys (SHA-256 `5b7c81d6f487fe37673c1499a315b413bd56287622dd1ca85848f8182b4f34ef`).
- **Context post:** X post `2126673559972114936` (`@technomantics`, 2026-11-28 13:44:23 UTC / 8:44:23 AM ET), replying to Donovan Baney's question on what to test. The exhibit page states "Created by hatcher"; no further authorship claim is made here.

## Copyright & Committed Fields

The exhibit carries the notice:

> Copyright & Trademark Stardock Corporation/Clairvoyance.

To respect copyright, `docs/critiques/clairvoyance/cards.json` commits **only** the minimal factual fields needed for taxonomy and benchmark-scope analysis: `num`, `name`, `fit`, `domain`, `risk`, and `outcomes` (200 role cards, 600 short outcome phrases). Prose descriptions (`desc`), `human`, and `similar` fields are **not** committed.

## Label Ground-Truth Disclaimer

The exhibit's `fit` field (`automate`: 12, `assist`: 113, `both`: 75) and `risk` field are the **exhibit author's own labels** and are **not** treated as ground truth for Project 90's classification or falsification criteria. They are retained solely for cross-tabulation.

## Derived Taxonomy & O*NET 31.0 Reference Data

- **Project 90 DWA taxonomy (`taxonomy-kinds.tsv`):** Donovan Baney's derived 686 DWA-level taxonomy kinds (`kind_id`, `checker_plausible`, `frame_status`) from the Project 90 occupational job taxonomy.
- **O*NET 31.0 Database:** Downloaded directly from https://www.onetcenter.org/dl_files/database/db_31_0_text.zip on 2026-11-28 (HTTP 200, 13,183,034 bytes, SHA-256 `6883548adf5fde64cf6f801b35d15519c9225f2732c3cab0e281c652d16b23a9`). Used read-only in `/tmp` to perform a **lexical mapping** (not a validated crosswalk) from card role names to O*NET-SOC occupations and their `Tasks to DWAs` links.
- **Project 90 Standards Families (read-only reference):** Read via `git show` from branch `p90/standards-families-2026-11-28` (`registry/families.json`, commit `8b1dff81289e287dd1019096f2c305684e50aebc`) without modifying any file owned by that branch.

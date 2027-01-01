# Changelog

All notable changes to this project are documented here.

---

## [1.0] — 2026-05-05

### Added
- Full HTML audit across 67 criteria (SEO, Open Graph, Twitter Card, JSON-LD, accessibility)
- EN/FR language version analysis via GSC language mappings
- Optional online link verification (DNS + HEAD HTTP) with `--online`
- Detection of parasitic OverBlog tags ({% title %}, {{ Post.Body %}}, etc.)
- Detection of invalid OverBlog categories (expected /search/ format)
- Internal link analysis: GSC 404s, non-indexed, duplicates, trailing slash
- External link analysis: dead links with suggested replacements
- Verification of 9 SafeITExperts social platforms
- Broken anchor detection (missing id in DOM)
- Optional GSC and index file support

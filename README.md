# audit-code-html

![Platform](https://img.shields.io/badge/platform-openSUSE%20Tumbleweed-73BA25)
![Python](https://img.shields.io/badge/python-3.8%2B-blue)
![License](https://img.shields.io/badge/license-MIT-green)
![Criteria](https://img.shields.io/badge/audit-67%20criteria-orange)

Full HTML audit tool for blog articles — 67 criteria covering SEO, accessibility, social networks, links, and language versions.

Designed for the **SafeITExperts** blog (OverBlog), adapted for articles without `<html>/<head>/<body>` structure.

---

## What the tool checks

| Domain | Criteria |
|--------|----------|
| HTML structure | DOCTYPE, heading hierarchy, OverBlog parasitic tags |
| SEO | title, meta description, canonical, hreflang, robots |
| Open Graph | og:title, og:description, og:url, og:image, og:locale |
| Twitter Card | twitter:card, twitter:site, twitter:image, twitter:image:alt |
| JSON-LD | TechArticle, BreadcrumbList |
| Images | alt, loading=lazy, fetchpriority, figure/figcaption, dimensions |
| Accessibility | aria-label, aria-expanded, aria-hidden, aria-live |
| Internal links | 404 (GSC), non-indexed, duplicates, trailing slash |
| External links | dead links, suggested replacement |
| Social networks | presence of 9 SafeITExperts platforms |
| EN/FR versions | hreflang consistency vs GSC language mappings |

---

## Requirements

```bash
pip install requests beautifulsoup4 lxml
```

| Component | Version |
|-----------|---------|
| Python | 3.8+ |
| requests | any |
| beautifulsoup4 | any |
| lxml | any |

---

## Usage

```bash
python3 audit_html.py article.html [gsc.md] [index.md] [--online] [--delay D]
```

### Arguments

| Argument | Description | Default |
|----------|-------------|---------|
| `article.html` | HTML file to audit (required) | — |
| `gsc.md` | GSC file (broken links + EN/FR mappings) | `~/Downloads/workspace/google_search_console_issues.md` |
| `index.md` | List of Google-indexed pages | `~/Downloads/workspace/google_indexed_pages.md` |
| `--online` | Check all links via DNS + HEAD HTTP | disabled |
| `--delay D` | Delay in seconds between online requests | `1.0` |

### Examples

```bash
# Local audit only
python3 audit_html.py /home/crisis/blog/article.html

# With custom GSC file
python3 audit_html.py article.html gsc.md index.md

# Online link verification (2s delay)
python3 audit_html.py article.html --online --delay 2
```

---

## Optional input files

### GSC file (`gsc.md`)
Markdown exported from Google Search Console containing:
- Section `## 🔴 Broken internal links` — table `Dead link | Fix`
- Section `## 🟡 Dead external links` — table `Dead link | Replacement`
- Section `## Clear matches` / `## Probable matches` — EN/FR language mappings

### Index file (`index.md`)
List of Google-indexed URLs — any `https://safeitexperts.com/...` URL found in the file is considered indexed.

---

## Output

The terminal report lists:
- Result of all 67 criteria (✅ / ❌)
- EN/FR language version consistency (hreflang)
- Link statistics (internal, external, anchors, duplicates)
- Social networks present / missing
- Non-indexed internal links (gap analysis)
- Invalid OverBlog categories
- Broken anchors

---

## License

MIT License — see [LICENSE](LICENSE) for details.

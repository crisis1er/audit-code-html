# audit-code-html

![Platform](https://img.shields.io/badge/platform-openSUSE%20Tumbleweed-73BA25)
![Python](https://img.shields.io/badge/python-3.8%2B-blue)
![License](https://img.shields.io/badge/license-MIT-green)
![Criteria](https://img.shields.io/badge/audit-67%20critères-orange)

Outil d'audit HTML complet pour articles de blog — 67 critères SEO, accessibilité, réseaux sociaux, liens et versions linguistiques.

Conçu pour le blog **SafeITExperts** (OverBlog), adapté aux articles sans structure `<html>/<head>/<body>`.

---

## Ce que l'outil vérifie

| Domaine | Critères |
|---------|----------|
| Structure HTML | DOCTYPE, hiérarchie titres, balises parasites OverBlog |
| SEO | title, meta description, canonical, hreflang, robots |
| Open Graph | og:title, og:description, og:url, og:image, og:locale |
| Twitter Card | twitter:card, twitter:site, twitter:image, twitter:image:alt |
| JSON-LD | TechArticle, BreadcrumbList |
| Images | alt, loading=lazy, fetchpriority, figure/figcaption, dimensions |
| Accessibilité | aria-label, aria-expanded, aria-hidden, aria-live |
| Liens internes | 404 (GSC), non indexés, doublons, trailing slash |
| Liens externes | liens morts, remplacement suggéré |
| Réseaux sociaux | présence des 9 plateformes SafeITExperts |
| Versions EN/FR | cohérence hreflang vs correspondances GSC |

---

## Prérequis

```bash
pip install requests beautifulsoup4 lxml
```

| Composant | Version |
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

| Argument | Description | Défaut |
|----------|-------------|--------|
| `article.html` | Fichier HTML à auditer (obligatoire) | — |
| `gsc.md` | Fichier GSC (liens cassés + correspondances EN/FR) | `~/Téléchargements/espace_travail/probleme_google_search_console.md` |
| `index.md` | Liste des pages indexées par Google | `~/Téléchargements/espace_travail/pages_indexes_google.md` |
| `--online` | Vérifie tous les liens via DNS + HEAD HTTP | désactivé |
| `--delay D` | Délai en secondes entre requêtes en ligne | `1.0` |

### Exemples

```bash
# Audit local uniquement
python3 audit_html.py /home/crisis/blog/article.html

# Avec fichier GSC personnalisé
python3 audit_html.py article.html gsc.md index.md

# Vérification en ligne de tous les liens (délai 2s)
python3 audit_html.py article.html --online --delay 2
```

---

## Fichiers d'entrée optionnels

### Fichier GSC (`gsc.md`)
Markdown exporté depuis Google Search Console contenant :
- Section `## 🔴 Liens internes cassés` — tableau `Lien mort | Correction`
- Section `## 🟡 Liens externes morts` — tableau `Lien mort | Remplacement`
- Section `## Correspondances claires` / `## Correspondances probables` — correspondances EN/FR

### Fichier indexation (`index.md`)
Liste des URLs indexées par Google — toute URL `https://safeitexperts.com/...` présente dans le fichier est considérée indexée.

---

## Sortie

Le rapport terminal liste :
- Résultat des 67 critères (✅ / ❌)
- Versions linguistiques EN/FR (cohérence hreflang)
- Statistiques des liens (internes, externes, ancres, doublons)
- Réseaux sociaux présents / absents
- Liens non indexés (gap analysis)
- Catégories OverBlog invalides
- Ancres cassées

---

## Licence

MIT License — voir [LICENSE](LICENSE) pour les détails.

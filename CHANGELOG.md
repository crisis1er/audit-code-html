# Changelog

All notable changes to this project are documented here.

---

## [1.0] — 2026-05-05

### Added
- Audit HTML complet sur 67 critères (SEO, Open Graph, Twitter Card, JSON-LD, accessibilité)
- Analyse des versions linguistiques EN/FR via correspondances GSC
- Vérification en ligne optionnelle (DNS + HEAD HTTP) avec `--online`
- Détection des balises OverBlog parasites ({% title %}, {{ Post.Body }}, etc.)
- Détection des catégories OverBlog invalides (format /search/ attendu)
- Analyse des liens internes : 404 GSC, non indexés, doublons, trailing slash
- Analyse des liens externes : liens morts avec suggestion de remplacement
- Vérification des 9 plateformes sociales SafeITExperts
- Détection des ancres cassées (id manquant dans le DOM)
- Support des fichiers GSC et indexation en entrée optionnelle

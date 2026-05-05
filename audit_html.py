#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Audit HTML complet selon la checklist SafeITExperts (67 critères)
+ Analyse des versions linguistiques EN/FR
+ Vérification en ligne : résolution DNS puis HEAD HTTP(S) pour tous les liens (option --online)
+ Détection des balises OverBlog parasites et validation des métadonnées SEO dans le contenu
+ Section réseaux sociaux et contacts
+ Détection des ancres cassées, trailing slashes, doublons internes
+ Adaptation : l'article est supposé SANS les balises <html>, <head>, <body>

Auteur : SafeITExperts – 2026
Usage : python3 audit_html.py article.html [gsc.md] [index.md] [--online] [--delay D]
"""

import sys, os, re, json, argparse, socket, time
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set, Union
from urllib.parse import urljoin, urlparse, urldefrag, unquote

import requests
from bs4 import BeautifulSoup
from requests.exceptions import RequestException

# ----------------------------------------------------------------------
# Constantes
# ----------------------------------------------------------------------
USER_AGENT = 'SafeITExperts-Audit/3.0 (compatible; +https://safeitexperts.com)'
BASE_DOMAIN = "safeitexperts.com"

SOCIAL_PLATFORMS: Dict[str, Dict] = {
    'Email':         {'pattern': 'mailto:safeitexperts@safeitexperts.com', 'type': 'mailto'},
    'Blog':          {'pattern': 'safeitexperts.com', 'type': 'domain', 'home_only': True},
    'Facebook':      {'pattern': 'facebook.com/safeitexperts', 'type': 'domain'},
    'X (Twitter)':   {'pattern': 'twitter.com/crisisdav', 'type': 'domain'},
    'Bluesky':       {'pattern': 'bsky.app/profile/crisis23.bsky.social', 'type': 'domain'},
    'Mastodon':      {'pattern': 'infosec.exchange/@safeitexperts', 'type': 'domain'},
    'LinkedIn':      {'pattern': 'linkedin.com/in/marc-negre-32723820', 'type': 'domain'},
    'Reddit':        {'pattern': 'reddit.com/user/SafeITExperts', 'type': 'domain'},
    'GitHub':        {'pattern': 'github.com/crisis1er', 'type': 'domain'},
}

OVERBLOG_SYSTEM_PATHS = {
    '/archive/', '/page/', '/top/', '/rss/', '/system/',
    '/tag/', '/preview/', '/-', '/', ''
}

@dataclass
class AuditResults:
    checklist: List[Dict] = field(default_factory=list)
    language_versions: Dict = field(default_factory=dict)
    gap_analysis: List[Dict] = field(default_factory=list)
    non_indexed_links: List[Dict] = field(default_factory=list)
    category_issues: List[Dict] = field(default_factory=list)
    fragment_issues: List[Dict] = field(default_factory=list)
    overblog_placeholders: List[str] = field(default_factory=list)
    social_links: Dict[str, Dict] = field(default_factory=dict)
    json_ld: Dict = field(default_factory=dict)
    eeat: Dict = field(default_factory=dict)
    link_stats: Dict = field(default_factory=dict)
    all_anchors: List[str] = field(default_factory=list)
    all_internal_links: List[Dict] = field(default_factory=list)
    all_external_links: List[Dict] = field(default_factory=list)
    special_links: List[Dict] = field(default_factory=list)


class SafeITExpertsAuditor:
    def __init__(self, html_path: str, gsc_path: str, index_path: str,
                 online: bool = False, delay: float = 1.0):
        self.html_path = html_path
        self.gsc_path = gsc_path
        self.index_path = index_path
        self.online = online
        self.delay = delay
        self.session = requests.Session()
        self.session.headers.update({'User-Agent': USER_AGENT})
        self.html_content = ""
        self.soup = None
        self.gsc_broken: Dict[str, str] = {}
        self.external_broken: Dict[str, str] = {}
        self.indexed_urls: Set[str] = set()
        self.lang_map: Dict[str, Dict] = {}
        self.results = AuditResults()

    @staticmethod
    def normalize_url(url: str) -> str:
        if not url:
            return ""
        url = url.strip()
        url = re.sub(r'ht\s*tps?', 'https', url, flags=re.IGNORECASE)
        url = re.sub(r'sa\s*feitexperts', 'safeitexperts', url, flags=re.IGNORECASE)
        url = url.replace("\n", "").replace("\r", "")
        if url.startswith("//"):
            url = "https:" + url
        elif url.startswith("/"):
            url = f"https://{BASE_DOMAIN}{url}"
        elif not url.startswith(("http://", "https://", "mailto:", "tel:")):
            if BASE_DOMAIN in url:
                url = f"https://{url}"
            else:
                url = f"https://{BASE_DOMAIN}/{url}"
        parsed = urlparse(url)
        if parsed.path.endswith('/') and len(parsed.path) > 1:
            url = url.rstrip('/')
        return url.lower()

    # ------------------------------------------------------------------
    # Chargement des fichiers
    # ------------------------------------------------------------------
    def load_files(self):
        try:
            with open(self.html_path, 'r', encoding='utf-8') as f:
                raw = f.read()
        except Exception as e:
            print(f"❌ Erreur lecture HTML: {e}")
            sys.exit(1)

        if '<body' not in raw or '</body>' not in raw:
            raw = '<html><head></head><body>' + raw + '</body></html>'
        self.html_content = raw

        try:
            self.soup = BeautifulSoup(self.html_content, 'lxml')
        except Exception:
            self.soup = BeautifulSoup(self.html_content, 'html.parser')

        if not self.soup.find('html'):
            print("❌ Le DOM est vide, le parser n'a pas fonctionné.")
            sys.exit(1)

        self._parse_gsc()
        self._parse_index()

    def _parse_gsc(self):
        if not os.path.exists(self.gsc_path):
            print(f"⚠️ Fichier GSC non trouvé: {self.gsc_path}")
            return
        try:
            with open(self.gsc_path, 'r', encoding='utf-8') as f:
                content = f.read()
        except Exception as e:
            print(f"⚠️ Erreur lecture GSC: {e}")
            return

        def extract_url_from_cell(cell: str) -> str:
            if '`' in cell:
                m = re.search(r'`([^`]+)`', cell)
                return m.group(1) if m else cell
            if '](' in cell:
                m = re.search(r'\]\((https?://[^\)]+)\)', cell)
                return m.group(1) if m else cell
            return cell.strip()

        internal_start = '## 🔴 Liens internes cassés'
        if internal_start in content:
            part = content.split(internal_start)[1]
            for end_marker in ['## 🟡 Liens externes morts', '## 🔧 Actions prioritaires', '---']:
                if end_marker in part:
                    part = part.split(end_marker)[0]
                    break
            for line in part.strip().split('\n'):
                if not line.startswith('|') or '---' in line or 'Lien mort' in line:
                    continue
                cells = [c.strip() for c in line.split('|')[1:-1]]
                if len(cells) < 2:
                    continue
                dead = extract_url_from_cell(cells[0])
                fixed = extract_url_from_cell(cells[1])
                if dead and fixed:
                    nd = self.normalize_url(dead)
                    nf = self.normalize_url(fixed)
                    if BASE_DOMAIN in nd and BASE_DOMAIN in nf:
                        self.gsc_broken[nd] = nf

        external_start = '## 🟡 Liens externes morts'
        if external_start in content:
            part = content.split(external_start)[1]
            next_section = re.search(r'\n## ', part)
            if next_section:
                part = part[:next_section.start()]
            for line in part.strip().split('\n'):
                if not line.startswith('|') or '---' in line or 'Lien mort' in line:
                    continue
                cells = [c.strip() for c in line.split('|')[1:-1]]
                if len(cells) < 2:
                    continue
                dead = extract_url_from_cell(cells[0])
                repl = extract_url_from_cell(cells[1])
                if dead and repl:
                    self.external_broken[dead] = repl

        for section_name, confidence in [("Correspondances claires", "certain"),
                                         ("Correspondances probables", "probable")]:
            start_marker = f"## {section_name}"
            if start_marker in content:
                section = content.split(start_marker)[1]
                end_match = re.search(r'\n## ', section)
                if end_match:
                    section = section[:end_match.start()]
                for line in section.strip().split('\n'):
                    if not line.startswith('|') or '---' in line:
                        continue
                    cells = [c.strip() for c in line.split('|')[1:-1]]
                    if len(cells) < 2:
                        continue
                    en_url = extract_url_from_cell(cells[0])
                    fr_url = extract_url_from_cell(cells[1]) if len(cells) > 1 else ""
                    if en_url and fr_url:
                        norm_en = self.normalize_url(en_url)
                        norm_fr = self.normalize_url(fr_url)
                        if BASE_DOMAIN in norm_en or BASE_DOMAIN in norm_fr:
                            key = norm_fr if BASE_DOMAIN in norm_fr else norm_en
                            entry = {'en': norm_en, 'fr': norm_fr, 'confidence': confidence}
                            self.lang_map[key] = entry
                            if norm_en != key:
                                self.lang_map[norm_en] = entry

        print(f"✅ GSC chargé : {len(self.gsc_broken)} liens internes cassés, "
              f"{len(self.external_broken)} liens externes à remplacer, "
              f"{len(self.lang_map)} correspondances EN/FR trouvées")

    def _parse_index(self):
        if not os.path.exists(self.index_path):
            print(f"⚠️ Fichier Indexation non trouvé: {self.index_path}")
            return
        try:
            with open(self.index_path, 'r', encoding='utf-8') as f:
                content = f.read()
            urls = re.findall(r'(https?://[^\s|`\]\)]+)', content)
            for u in urls:
                norm = self.normalize_url(u)
                if norm and BASE_DOMAIN in norm:
                    self.indexed_urls.add(norm)
            print(f"✅ Index chargé : {len(self.indexed_urls)} pages indexées")
        except Exception as e:
            print(f"⚠️ Erreur lecture Index: {e}")

    # ------------------------------------------------------------------
    # Vérification en ligne
    # ------------------------------------------------------------------
    def _check_url_online(self, url: str) -> Union[int, str]:
        if url.startswith(('mailto:', 'tel:', 'javascript:')):
            return 'SKIPPED'
        hostname = urlparse(url).hostname
        if not hostname:
            return 'INVALID_URL'
        try:
            socket.getaddrinfo(hostname, None)
        except socket.gaierror:
            return 'DNS_FAILED'
        except Exception:
            return 'DNS_ERROR'
        try:
            r = self.session.head(url, timeout=10, allow_redirects=True)
            return r.status_code
        except requests.exceptions.Timeout:
            return 'TIMEOUT'
        except requests.exceptions.ConnectionError:
            return 'CONNECTION_REFUSED'
        except RequestException:
            return 'REQUEST_ERROR'

    # ------------------------------------------------------------------
    # Méthode principale
    # ------------------------------------------------------------------
    def analyze(self):
        self.load_files()
        print(f"🚀 Démarrage de l'audit : {os.path.basename(self.html_path)}")
        if self.online:
            print(f"🌐 Vérification en ligne activée : tous les liens seront testés (délai {self.delay}s).")
        self._run_all_checks()
        self._analyze_language_versions()
        self._print_report()

    def _run_all_checks(self):
        self._check_overblog_placeholders()
        self._check_seo_metadata_present()
        self._check_doctype()
        self._check_html_lang()
        self._check_charset()
        self._check_viewport()
        self._check_heading_hierarchy()
        self._check_toc_headings()
        self._check_body_tags()
        self._check_footer_nesting()
        self._check_accented_chars()
        self._check_target_blank_rel()
        self._check_internal_links_format()
        self._check_images_loading_attrs()
        self._check_title()
        self._check_meta_description()
        self._check_meta_author()
        self._check_meta_robots()
        self._check_obsolete_meta()
        self._check_canonical()
        self._check_hreflang()
        self._check_https_urls()
        self._check_og_basics()
        self._check_og_title_description_url()
        self._check_og_image()
        self._check_article_dates()
        self._check_article_author()
        self._check_article_section()
        self._check_article_tags()
        self._check_twitter_card()
        self._check_twitter_site_creator()
        self._check_twitter_title()
        self._check_twitter_image()
        self._check_twitter_image_alt()
        self._check_fediverse_creator()
        self._check_jsonld()
        self._check_placeholders()
        self._check_special_chars()
        self._check_blog_name()
        self._check_overblog_categories()
        self._check_images_alt()
        self._check_images_loading()
        self._check_images_fetchpriority()
        self._check_images_figure()
        self._check_images_dimensions()
        self._check_author_bio()
        self._check_toc_aria()
        self._check_copy_buttons_aria()
        self._check_aria_live()
        self._check_fragments()
        self._check_links_and_gap()

    def _add_check(self, cid: int, desc: str, ok: bool):
        self.results.checklist.append({'id': cid, 'desc': desc, 'ok': ok})

    # ------------------------------------------------------------------
    # Détection OverBlog
    # ------------------------------------------------------------------
    def _check_overblog_placeholders(self):
        raw = self.html_content
        found = []
        patterns = {
            '{% title %}': 'Placeholder OverBlog title détecté',
            '{% meta %}': 'Placeholder OverBlog meta détecté',
            '{% analytics %}': 'Placeholder OverBlog analytics détecté',
            '{{ Post.Body }}': 'Placeholder OverBlog Post.Body détecté',
        }
        for placeholder, msg in patterns.items():
            if placeholder in raw:
                found.append(msg)
        if re.search(r'<!DOCTYPE\s+html', raw, re.IGNORECASE):
            found.append('DOCTYPE html détecté dans le contenu (doublon probable)')
        if '<html' in raw or '</html>' in raw:
            found.append('Balise <html> détectée dans le contenu (doublon probable)')
        if '<head>' in raw or '</head>' in raw:
            found.append('Balise <head> détectée dans le contenu (doublon probable)')
        if '<body' in raw or '</body>' in raw:
            found.append('Balise <body> détectée dans le contenu (doublon probable)')
        self.results.overblog_placeholders = found
        self._add_check(0, f'Balises OverBlog parasites ({len(found)})', len(found) == 0)

    def _check_seo_metadata_present(self):
        meta_checks = {
            'title': self.soup.find('title') is not None,
            'meta description': self.soup.find('meta', attrs={'name': 'description'}) is not None,
            'og:title': self.soup.find('meta', property='og:title') is not None,
            'twitter:card': self.soup.find('meta', attrs={'name': 'twitter:card'}) is not None,
            'json-ld': len(self.soup.find_all('script', type='application/ld+json')) > 0,
        }
        missing = [k for k, v in meta_checks.items() if not v]
        self._add_check(0, f'Métadonnées SEO manquantes dans le contenu ({", ".join(missing) if missing else "OK"})',
                        len(missing) == 0)

    # ------------------------------------------------------------------
    # Vérifications adaptées
    # ------------------------------------------------------------------
    def _check_doctype(self): self._add_check(1, 'DOCTYPE HTML5 (non applicable dans le contenu)', True)
    def _check_html_lang(self): self._add_check(2, 'Langue sur <html> (gérée par le template)', True)
    def _check_charset(self): self._add_check(3, 'Encodage UTF-8 (géré par le template)', True)
    def _check_body_tags(self): self._add_check(7, 'Balises <body> explicites (absentes volontairement)', True)

    # ------------------------------------------------------------------
    # Vérifications standard (résumé de toutes les méthodes)
    # ------------------------------------------------------------------
    def _check_viewport(self):
        vp = self.soup.find('meta', attrs={'name': 'viewport'})
        ok = vp and 'width=device-width' in vp.get('content', '') and 'initial-scale=1' in vp.get('content', '')
        self._add_check(4, "Viewport correct", ok)

    def _check_heading_hierarchy(self):
        headings = self.soup.find_all(['h1','h2','h3','h4','h5','h6'])
        if not headings:
            self._add_check(5, "Hiérarchie des titres (aucun titre)", False)
            return
        levels = [int(tag.name[1]) for tag in headings]
        for i in range(1, len(levels)):
            if levels[i] - levels[i-1] > 1:
                self._add_check(5, f"Hiérarchie des titres (saut: h{levels[i-1]} -> h{levels[i]})", False)
                return
        self._add_check(5, "Hiérarchie des titres respectée", True)

    def _check_toc_headings(self):
        toc = self.soup.find(class_='toc-panel') or self.soup.find('nav', class_='toc')
        ok = not (toc and toc.find(['h1','h2','h3']))
        self._add_check(6, "Pas de balise <hx> dans le sommaire", ok)

    def _check_footer_nesting(self):
        nested = any(f.find('footer') for f in self.soup.find_all('footer'))
        self._add_check(8, "Pas de <footer> imbriqué", not nested)

    def _check_accented_chars(self):
        has_accents = bool(re.search(r'[éèêëàâîïôûùç]', self.html_content))
        self._add_check(9, "Caractères accentués (en entités HTML si nécessaire)", not has_accents)

    def _check_target_blank_rel(self):
        for a in self.soup.find_all('a', target='_blank'):
            href = a.get('href', '')
            if href.startswith(('mailto:', 'tel:')):
                continue
            rel = a.get('rel', [])
            if isinstance(rel, str):
                rel = [rel]
            if 'noopener' not in rel or 'noreferrer' not in rel:
                self._add_check(10, "Liens externes target=_blank sans rel=noopener noreferrer", False)
                return
        self._add_check(10, "Liens externes target=_blank sécurisés", True)

    def _check_internal_links_format(self):
        internal_search = [a['href'] for a in self.soup.find_all('a', href=True)
                           if a['href'].startswith('https://safeitexperts.com/search/')]
        self._add_check(11, f"Liens internes format /search/ ({len(internal_search)} trouvés)", True)

    def _check_images_loading_attrs(self):
        imgs = self.soup.find_all('img')
        missing = [img.get('src','') for img in imgs if not img.get('loading') or not img.get('decoding')]
        self._add_check(12, f"loading=lazy et decoding=async sur images ({len(missing)} manquants)", len(missing)==0)

    def _check_title(self):
        title = self.soup.title
        if not title:
            self._add_check(13, "Titre absent", False)
            return
        length = len(title.get_text(strip=True))
        ok = 50 <= length <= 70
        self._add_check(13, f"Titre ({length} car.)", ok)

    def _check_meta_description(self):
        meta = self.soup.find('meta', attrs={'name': 'description'})
        if not meta:
            self._add_check(14, "Meta description absente", False)
            return
        length = len(meta.get('content', ''))
        ok = 140 <= length <= 170
        self._add_check(14, f"Meta description ({length} car.)", ok)

    def _check_meta_author(self):
        meta = self.soup.find('meta', attrs={'name': 'author'})
        ok = meta and ('Marc' in meta.get('content','') or 'SafeITExperts' in meta.get('content',''))
        self._add_check(15, "Meta author", ok)

    def _check_meta_robots(self):
        meta = self.soup.find('meta', attrs={'name': 'robots'})
        ok = meta and 'index,follow' in meta.get('content','')
        self._add_check(16, "Meta robots", ok)

    def _check_obsolete_meta(self):
        obsolete = [m for m in self.soup.find_all('meta')
                    if m.get('name') in ['language','revisit-after','keywords']]
        self._add_check(17, f"Meta obsolètes supprimées ({len(obsolete)} trouvées)", len(obsolete)==0)

    def _check_canonical(self):
        link = self.soup.find('link', rel='canonical')
        ok = link and link.get('href','').startswith('https://safeitexperts.com')
        self._add_check(18, "Canonical absolu safeitexperts.com", ok)

    def _check_hreflang(self):
        alt = self.soup.find_all('link', rel='alternate')
        langs = {l.get('hreflang') for l in alt if l.get('hreflang')}
        ok_en = 'en' in langs or 'en-US' in langs
        self._add_check(19, f"hreflang en présent ({langs})", ok_en)
        ok_fr = 'fr' in langs or 'fr-FR' in langs
        self._add_check(20, f"hreflang fr présent ({langs})", ok_fr)

    def _check_https_urls(self):
        urls = re.findall(r'https?://[^\s"\']+', str(self.soup))
        non_https = [u for u in urls if u.startswith('http://')]
        self._add_check(21, f"URLs en https ({len(non_https)} en http://)", len(non_https)==0)

    def _check_og_basics(self):
        for prop, valids in [('og:locale', ['en_US','fr_FR']), ('og:site_name', ['SafeITExperts']), ('og:type', ['article'])]:
            tag = self.soup.find('meta', property=prop)
            ok = tag and tag.get('content') in valids
            self._add_check(22, f"OG {prop}={tag.get('content') if tag else 'MANQUANT'}", ok)

    def _check_og_title_description_url(self):
        og_title = self.soup.find('meta', property='og:title')
        title = self.soup.title
        self._add_check(25, "og:title identique au <title>",
                        og_title and title and og_title['content'] == title.get_text(strip=True))
        og_desc = self.soup.find('meta', property='og:description')
        meta_desc = self.soup.find('meta', attrs={'name': 'description'})
        self._add_check(26, "og:description identique à meta description",
                        og_desc and meta_desc and og_desc['content'] == meta_desc.get('content',''))
        og_url = self.soup.find('meta', property='og:url')
        canonical = self.soup.find('link', rel='canonical')
        self._add_check(27, "og:url identique au canonique",
                        og_url and canonical and og_url['content'] == canonical.get('href',''))

    def _check_og_image(self):
        tag = self.soup.find('meta', property='og:image')
        self._add_check(28, "Image OG présente", tag is not None)

    def _check_article_dates(self):
        pub = self.soup.find('meta', property='article:published_time')
        mod = self.soup.find('meta', property='article:modified_time')
        self._add_check(29, "Dates ISO 8601 (published/modified)", pub is not None and mod is not None)

    def _check_article_author(self):
        tag = self.soup.find('meta', property='article:author')
        self._add_check(30, "article:author", tag is not None)

    def _check_article_section(self):
        tag = self.soup.find('meta', property='article:section')
        if not tag:
            self._add_check(31, "article:section absent", False)
            return
        content = tag['content']
        ok = content == content.lower().replace(' ','-')
        self._add_check(31, f"article:section format valide ({content})", ok)

    def _check_article_tags(self):
        tags = self.soup.find_all('meta', property='article:tag')
        invalid = [t for t in tags if ' ' in t.get('content','')]
        self._add_check(32, f"Tags sans espaces ({len(invalid)} invalides)", len(invalid)==0)

    def _check_twitter_card(self):
        tag = self.soup.find('meta', attrs={'name': 'twitter:card'})
        ok = tag and 'summary_large_image' in tag.get('content','')
        self._add_check(33, "twitter:card summary_large_image", ok)

    def _check_twitter_site_creator(self):
        site = self.soup.find('meta', attrs={'name': 'twitter:site'})
        creator = self.soup.find('meta', attrs={'name': 'twitter:creator'})
        ok = (site and creator and
              '@crisisdav' in site.get('content','') and
              '@crisisdav' in creator.get('content',''))
        self._add_check(34, "twitter:site/creator @crisisdav", ok)

    def _check_twitter_title(self):
        tag = self.soup.find('meta', attrs={'name': 'twitter:title'})
        ok = tag and len(tag.get('content','')) <= 70
        self._add_check(35, "twitter:title cohérent", ok)

    def _check_twitter_image(self):
        tag = self.soup.find('meta', attrs={'name': 'twitter:image'})
        self._add_check(36, "twitter:image présente", tag is not None)

    def _check_twitter_image_alt(self):
        tag = self.soup.find('meta', attrs={'name': 'twitter:image:alt'})
        self._add_check(37, "twitter:image:alt présent", tag is not None)

    def _check_fediverse_creator(self):
        tag = self.soup.find('meta', attrs={'name': 'fediverse:creator'})
        ok = tag and '@safeitexperts@infosec.exchange' in tag.get('content','')
        self._add_check(38, "Mastodon fediverse:creator", ok)

    def _check_jsonld(self):
        scripts = self.soup.find_all('script', type='application/ld+json')
        has_tech = has_bread = False
        for s in scripts:
            try:
                data = json.loads(s.string)
                if isinstance(data, dict):
                    if data.get('@type') == 'TechArticle': has_tech = True
                    if data.get('@type') == 'BreadcrumbList': has_bread = True
                elif isinstance(data, list):
                    for item in data:
                        if isinstance(item, dict):
                            if item.get('@type') == 'TechArticle': has_tech = True
                            if item.get('@type') == 'BreadcrumbList': has_bread = True
            except:
                pass
        self._add_check(39, "JSON-LD TechArticle", has_tech)
        self._add_check(40, "JSON-LD BreadcrumbList", has_bread)
        self.results.json_ld = {'count': len(scripts), 'has_tech': has_tech, 'has_bread': has_bread}

    def _check_placeholders(self):
        has_ph = any(x in self.html_content for x in ['TITRE_ARTICLE', 'DATE_PUBLICATION'])
        self._add_check(44, "Pas de placeholder", not has_ph)

    def _check_special_chars(self):
        has_non_ascii = bool(re.search(r'[^\x00-\x7F]', self.html_content))
        self._add_check(46, "Caractères spéciaux échappés", not has_non_ascii)

    def _check_blog_name(self):
        text = self.soup.get_text()
        ok = 'SafeITExperts' in text
        self._add_check(48, "Nom du blog SafeITExperts", ok)

    def _check_overblog_categories(self):
        links = self.soup.find_all('a', href=True)
        issues = []
        for tag in links:
            href = tag.get('href', '').strip()
            if not href or href.startswith(('#', 'mailto:', 'tel:')):
                continue
            if 'safeitexperts.com' not in href and not href.startswith('/'):
                continue
            parsed = urlparse(href)
            path = unquote(parsed.path).lower()
            if path in ('/', ''):
                continue
            if '/search/' in path:
                continue
            if any(path.startswith(p) for p in OVERBLOG_SYSTEM_PATHS):
                continue
            if path.endswith('.html'):
                continue
            issues.append({'url': href, 'suggestion': f"https://safeitexperts.com/search/{path.strip('/').replace(' ','%20')}/"})
        self.results.category_issues = issues
        self._add_check(49, f"Catégories OverBlog format /search/ ({len(issues)} erreurs)", len(issues)==0)

    def _check_images_alt(self):
        imgs = self.soup.find_all('img')
        missing = [img.get('src','') for img in imgs if not img.get('alt')]
        self._add_check(50, f"Alt sur toutes les images ({len(missing)} manquants)", len(missing)==0)

    def _check_images_loading(self):
        imgs = self.soup.find_all('img')
        missing = [img.get('src','') for img in imgs if not img.get('loading')]
        self._add_check(51, f"loading=lazy sur toutes les images ({len(missing)} manquants)", len(missing)==0)

    def _check_images_fetchpriority(self):
        imgs = self.soup.find_all('img')
        lcp = imgs[0] if imgs else None
        ok = lcp and lcp.get('fetchpriority') == 'high'
        self._add_check(52, "fetchpriority=high sur image LCP", ok)

    def _check_images_figure(self):
        figures = self.soup.find_all('figure')
        if not figures:
            self._add_check(53, "<figure> avec <figcaption> (aucune figure)", False)
        else:
            ok = all(fig.find('figcaption') for fig in figures)
            self._add_check(53, "<figcaption> dans chaque <figure>", ok)

    def _check_images_dimensions(self):
        imgs = self.soup.find_all('img')
        missing = [img.get('src','') for img in imgs if not (img.get('width') and img.get('height'))]
        self._add_check(55, f"Dimensions width/height explicites ({len(missing)} manquants)", len(missing)==0)

    def _check_author_bio(self):
        bio = (self.soup.find(class_=lambda c: c and 'author' in c and 'bio' in c) or
               self.soup.find(id='author-bio'))
        self._add_check(56, "Section auteur / EEAT présente", bio is not None)
        self.results.eeat = {'has_author_bio': bio is not None}

    def _check_toc_aria(self):
        btn = self.soup.find(id='tocButton') or self.soup.find(class_='toc-button')
        self._add_check(61, "aria-label sur bouton TOC", btn and btn.get('aria-label') is not None)
        self._add_check(62, "aria-expanded sur bouton TOC", btn and btn.get('aria-expanded') is not None)
        panel = self.soup.find(id='tocPanel') or self.soup.find(class_='toc-panel')
        self._add_check(63, "role=navigation sur panneau TOC", panel and panel.get('role') == 'navigation')
        self._add_check(64, "aria-hidden sur panneau TOC", panel and panel.get('aria-hidden') is not None)

    def _check_copy_buttons_aria(self):
        btns = self.soup.find_all('button', class_=['w-copy','art-copy','copy-btn'])
        if not btns:
            self._add_check(66, "Boutons copie avec aria-label (aucun bouton trouvé)", True)
            return
        ok = all(b.get('aria-label') for b in btns)
        self._add_check(66, f"aria-label sur boutons copie ({len(btns)} boutons)", ok)

    def _check_aria_live(self):
        live = self.soup.find(attrs={'aria-live': 'polite'})
        self._add_check(67, "Région aria-live=polite pour feedback copie", live is not None)

    # ------------------------------------------------------------------
    # Fragments
    # ------------------------------------------------------------------
    def _check_fragments(self):
        issues = []
        for tag in self.soup.find_all('a', href=True):
            href = tag['href'].strip()
            if not href.startswith('#'):
                if '#' not in href:
                    continue
                base, fragment = urldefrag(href)
            else:
                fragment = href[1:]
            if not fragment:
                continue
            exists = (self.soup.find(id=fragment) or
                      self.soup.find('a', attrs={'name': fragment}) or
                      re.search(r'<[^>]+\s+id\s*=\s*["\']?' + re.escape(fragment) + r'["\']?[\s>]',
                                self.html_content, re.IGNORECASE))
            if not exists:
                issues.append({'url': href, 'target': fragment})
        self.results.fragment_issues = issues

    # ------------------------------------------------------------------
    # Analyse des liens (avec réseaux sociaux, doublons, trailing slash)
    # ------------------------------------------------------------------
    def _is_social_link(self, raw_href: str) -> Optional[str]:
        norm = self.normalize_url(raw_href)
        for platform, info in SOCIAL_PLATFORMS.items():
            if info['type'] == 'mailto':
                if raw_href.startswith(info['pattern']):
                    return platform
            elif info['type'] == 'domain':
                if info.get('home_only'):
                    if norm == 'https://safeitexperts.com':
                        return platform
                else:
                    if info['pattern'] in norm:
                        return platform
        return None

    def _check_links_and_gap(self):
        self.results.all_anchors = []
        self.results.all_internal_links = []
        self.results.all_external_links = []
        self.results.non_indexed_links = []
        self.results.social_links = {}
        self.results.special_links = []

        total_links = 0
        internal_total = 0
        internal_indexed = 0
        internal_broken = 0
        internal_non_indexed = 0
        external_total = 0
        external_broken = 0
        anchors_ignored = 0
        social_found = set()

        for tag in self.soup.find_all('a', href=True):
            raw_href = tag.get('href', '').strip()
            if not raw_href:
                continue
            total_links += 1

            # Réseau social ?
            social_platform = self._is_social_link(raw_href)
            if social_platform:
                self.results.social_links[social_platform] = {'url': raw_href, 'status': 'present'}
                social_found.add(social_platform)
                continue

            # Ancres pures
            if raw_href.startswith('#'):
                anchors_ignored += 1
                self.results.all_anchors.append(raw_href)
                continue

            # Protocoles spéciaux (hors réseaux sociaux déjà traités)
            if raw_href.startswith(('mailto:', 'tel:')):
                self.results.special_links.append({'url': raw_href, 'type': raw_href.split(':')[0]})
                continue

            href = self.normalize_url(raw_href)
            is_internal = BASE_DOMAIN in href

            if not is_internal:
                external_total += 1
                ext_info = {'url': href, 'raw': raw_href, 'status': 'OK'}
                if href in self.external_broken:
                    ext_info['status'] = 'BROKEN_EXTERNAL'
                    ext_info['suggestion'] = self.external_broken[href]
                    external_broken += 1
                elif self.online:
                    if self.delay:
                        time.sleep(self.delay)
                    code = self._check_url_online(href)
                    ext_info['online_status'] = code
                    if code == 404:
                        ext_info['status'] = 'BROKEN_ONLINE'
                        external_broken += 1
                self.results.all_external_links.append(ext_info)
                continue

            # Interne
            internal_total += 1
            link_info = {'url': href, 'raw': raw_href, 'status': 'UNKNOWN'}

            if href in self.gsc_broken:
                link_info['status'] = 'BROKEN_404'
                link_info['correction'] = self.gsc_broken[href]
                internal_broken += 1
            elif href in self.indexed_urls:
                link_info['status'] = 'INDEXED'
                internal_indexed += 1
            else:
                internal_non_indexed += 1
                if self.online:
                    if self.delay:
                        time.sleep(self.delay)
                    code = self._check_url_online(href)
                    link_info['online_status'] = code
                    if code == 404:
                        # Vérifier trailing slash
                        if href.endswith('/') and len(href) > len(f'https://{BASE_DOMAIN}/'):
                            alt_href = href.rstrip('/')
                            alt_code = self._check_url_online(alt_href)
                            if alt_code == 200:
                                link_info['status'] = 'BROKEN_TRAILING_SLASH'
                                link_info['correction'] = alt_href
                                internal_broken += 1
                                internal_non_indexed -= 1
                                self.results.all_internal_links.append(link_info)
                                continue
                        link_info['status'] = 'BROKEN_404_ONLINE'
                        internal_broken += 1
                        internal_non_indexed -= 1
                    elif code == 'DNS_FAILED':
                        link_info['status'] = 'DNS_FAILED'
                    else:
                        link_info['status'] = f'VALID_ONLINE ({code})' if isinstance(code, int) else 'VALID_ONLINE'
                else:
                    link_info['status'] = 'VALID_NOT_INDEXED'

                if link_info['status'] not in ('BROKEN_404_ONLINE', 'BROKEN_404'):
                    self.results.non_indexed_links.append(link_info)
                if not self.online:
                    self.results.gap_analysis.append(link_info)

            self.results.all_internal_links.append(link_info)

        # Plateformes sociales absentes
        for platform in SOCIAL_PLATFORMS:
            if platform not in social_found:
                self.results.social_links[platform] = {'url': None, 'status': 'absent'}

        # Doublons internes
        url_counts = {}
        for link in self.results.all_internal_links:
            url_counts[link['url']] = url_counts.get(link['url'], 0) + 1
        duplicates = {url: cnt for url, cnt in url_counts.items() if cnt > 1}

        self.results.link_stats = {
            'total': total_links,
            'internal_total': internal_total,
            'internal_indexed': internal_indexed,
            'internal_broken': internal_broken,
            'internal_non_indexed': internal_non_indexed,
            'external_total': external_total,
            'external_broken': external_broken,
            'anchors': anchors_ignored,
            'social_count': len(social_found),
            'special_count': len(self.results.special_links),
            'duplicates': duplicates,
        }

    # ------------------------------------------------------------------
    # Versions linguistiques
    # ------------------------------------------------------------------
    def _analyze_language_versions(self):
        result = {
            'page_lang': None,
            'canonical_url': None,
            'expected_alternate': {},
            'actual_alternate': {},
            'issues': []
        }
        html_tag = self.soup.find('html')
        if html_tag:
            lang = html_tag.get('lang', '').lower()
            if 'fr' in lang:
                result['page_lang'] = 'fr'
            elif 'en' in lang:
                result['page_lang'] = 'en'

        canonical = self.soup.find('link', rel='canonical')
        if canonical:
            result['canonical_url'] = self.normalize_url(canonical.get('href', ''))

        alternates = self.soup.find_all('link', rel='alternate', hreflang=True)
        for alt in alternates:
            hreflang = alt.get('hreflang', '').strip()
            url = self.normalize_url(alt.get('href', ''))
            result['actual_alternate'][hreflang] = url

        canonical_key = result['canonical_url']
        lang_entry = self.lang_map.get(canonical_key)
        if lang_entry:
            if result['page_lang'] == 'fr' and lang_entry.get('en'):
                result['expected_alternate']['en'] = lang_entry['en']
            elif result['page_lang'] == 'en' and lang_entry.get('fr'):
                result['expected_alternate']['fr'] = lang_entry['fr']

            for lang, expected_url in result['expected_alternate'].items():
                actual = result['actual_alternate'].get(lang)
                if not actual:
                    result['issues'].append(f"❌ Balise hreflang '{lang}' manquante dans la page.")
                elif actual != expected_url:
                    result['issues'].append(f"❌ hreflang '{lang}' pointe vers {actual} au lieu de {expected_url}")
            for lang in result['actual_alternate']:
                if lang not in result['expected_alternate']:
                    result['issues'].append(f"⚠️ Balise hreflang '{lang}' inattendue (aucune correspondance GSC)")
        else:
            if result['page_lang']:
                other_lang = 'en' if result['page_lang'] == 'fr' else 'fr'
                if other_lang in result['actual_alternate']:
                    result['issues'].append(
                        f"⚠️ Une version {other_lang} est déclarée dans la page, "
                        "mais aucune correspondance GSC n'a été trouvée pour l'URL canonique.")
                else:
                    result['issues'].append("ℹ️ Aucune correspondance EN/FR trouvée dans le fichier GSC pour cette page.")

        self.results.language_versions = result

    # ------------------------------------------------------------------
    # Rapport
    # ------------------------------------------------------------------
    def _print_report(self):
        print("\n" + "=" * 60)
        print("📊 RAPPORT D'AUDIT SAFEITEXPERTS (67 critères)")
        print("=" * 60)

        ok = sum(1 for c in self.results.checklist if c['ok'])
        total = len(self.results.checklist)
        print(f"\n✅ Checklist : {ok}/{total} critères validés")
        for c in self.results.checklist:
            icon = "✅" if c['ok'] else "❌"
            print(f"   {icon} #{c['id']:02d}: {c['desc']}")

        if self.results.overblog_placeholders:
            print("\n🚨 BALISES OVERBLOG PARASITES DÉTECTÉES :")
            for issue in self.results.overblog_placeholders:
                print(f"   ❌ {issue}")

        lv = self.results.language_versions
        if lv:
            print("\n🌍 VERSIONS LINGUISTIQUES")
            print(f"   Langue de la page : {lv.get('page_lang', 'inconnue')}")
            print(f"   Canonique : {lv.get('canonical_url', 'N/A')}")
            if lv.get('expected_alternate'):
                print("   Versions attendues (d'après GSC) :")
                for lang, url in lv['expected_alternate'].items():
                    print(f"      {lang}: {url}")
            if lv.get('actual_alternate'):
                print("   Hreflang dans la page :")
                for lang, url in lv['actual_alternate'].items():
                    print(f"      {lang}: {url}")
            if lv.get('issues'):
                for issue in lv['issues']:
                    print(f"   {issue}")
            else:
                print("   ✅ Hreflang cohérents.")

        stats = self.results.link_stats
        print(f"\n🔗 STATISTIQUES DES LIENS")
        print(f"   Total de liens dans la page : {stats.get('total', 0)}")
        print(f"   Liens internes : {stats.get('internal_total', 0)}")
        print(f"      • Indexés : {stats.get('internal_indexed', 0)}")
        print(f"      • 404 (cassés) : {stats.get('internal_broken', 0)}")
        print(f"      • Non indexés (gap) : {stats.get('internal_non_indexed', 0)}")
        print(f"   Liens externes : {stats.get('external_total', 0)}")
        print(f"      • Cassés (obsolètes) : {stats.get('external_broken', 0)}")
        print(f"   Protocoles spéciaux : {stats.get('special_count', 0)}")
        print(f"   Ancres ignorées : {stats.get('anchors', 0)}")
        if stats.get('duplicates'):
            print(f"\n🔁 DOUBLONS INTERNES")
            for url, cnt in stats['duplicates'].items():
                print(f"   ({cnt}x) {url}")

        if self.results.social_links:
            print(f"\n📱 RÉSEAUX SOCIAUX ET CONTACTS")
            for platform, info in SOCIAL_PLATFORMS.items():
                link = self.results.social_links.get(platform)
                if link and link['status'] == 'present':
                    print(f"   ✅ {platform} : {link['url']}")
                else:
                    print(f"   ❌ {platform} absent")

        if self.results.non_indexed_links:
            print(f"\n🔎 LIENS INTERNES NON INDEXÉS ({len(self.results.non_indexed_links)})")
            for link in self.results.non_indexed_links:
                extra = f" [{link['online_status']}]" if 'online_status' in link else ""
                print(f"   • {link['status']}{extra}: {link['url']}")

        if self.results.all_anchors:
            print(f"\n🎯 ANCRES IGNORÉES ({len(self.results.all_anchors)})")
            for a in self.results.all_anchors:
                print(f"   - {a}")

        if self.results.all_internal_links:
            print(f"\n🔗 LIENS INTERNES ({len(self.results.all_internal_links)})")
            for link in self.results.all_internal_links:
                status = link['status']
                if status in ('INDEXED', 'VALID_ONLINE') or (isinstance(status, str) and status.startswith('VALID_ONLINE')):
                    icon = "✅"
                elif status.startswith('BROKEN'):
                    icon = "❌"
                elif status == 'DNS_FAILED':
                    icon = "🔍❌"
                else:
                    icon = "⚠️"
                msg = f"   {icon} {status}: {link['url']}"
                if 'correction' in link:
                    msg += f" → Correction : {link['correction']}"
                print(msg)

        if self.results.all_external_links:
            print(f"\n🌐 LIENS EXTERNES ({len(self.results.all_external_links)})")
            for ext in self.results.all_external_links:
                status = ext.get('status', 'OK')
                if status in ('BROKEN_EXTERNAL', 'BROKEN_ONLINE'):
                    print(f"   ❌ {status}: {ext['url']}")
                    if 'suggestion' in ext:
                        print(f"      → Suggestion : {ext['suggestion']}")
                else:
                    extra = f" [{ext.get('online_status')}]" if 'online_status' in ext else ""
                    print(f"   - {ext['url']}{extra}")

        if self.results.category_issues:
            print(f"\n📁 CATÉGORIES OVERBLOG INVALIDES ({len(self.results.category_issues)})")
            for c in self.results.category_issues:
                print(f"   ❌ {c['url']} → {c['suggestion']}")

        if self.results.fragment_issues:
            print(f"\n#️⃣ ANCRES CASSÉES ({len(self.results.fragment_issues)})")
            for f in self.results.fragment_issues:
                print(f"   ⚠️ {f['url']} → id='{f['target']}' introuvable")

        print("\n" + "=" * 60)


# ======================================================================
# Point d'entrée
# ======================================================================
def main():
    parser = argparse.ArgumentParser(description="Audit SafeITExperts complet (67 critères + langues + en ligne)")
    parser.add_argument("html_file", help="Fichier HTML à auditer (contenu seul, sans structure)")
    parser.add_argument("gsc_file", nargs='?',
                        default=os.path.expanduser("~/Téléchargements/espace_travail/probleme_google_search_console.md"))
    parser.add_argument("index_file", nargs='?',
                        default=os.path.expanduser("~/Téléchargements/espace_travail/pages_indexes_google.md"))
    parser.add_argument("--online", action="store_true",
                        help="Vérifie tous les liens en ligne (HEAD HTTP + DNS)")
    parser.add_argument("--delay", type=float, default=1.0,
                        help="Délai en secondes entre chaque requête en ligne (défaut: 1.0)")
    args = parser.parse_args()

    if not os.path.exists(args.gsc_file):
        print(f"⚠️ Fichier GSC introuvable : {args.gsc_file} (l'audit continuera sans)")
    if not os.path.exists(args.index_file):
        print(f"⚠️ Fichier indexation introuvable : {args.index_file} (l'audit continuera sans)")

    auditor = SafeITExpertsAuditor(args.html_file, args.gsc_file, args.index_file,
                                   online=args.online, delay=args.delay)
    auditor.analyze()


if __name__ == '__main__':
    main()

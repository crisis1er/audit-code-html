@DECISIONS.md
@AUDIT_MODEL.md

# 🧠 Multi-Domain — Directives d'exécution (CORE)
⚠️ Règle stricte : Ne chargez QUE ce fichier + DECISIONS.md + AUDIT_MODEL.md par défaut.
⛔ Ne lisez JAMAIS `SESSION.md`, `references/`, ni les anciens `PROJET_*.md` sans instruction explicite.
Si un détail manque : demandez-le ou utilisez `/skill <nom>`.

## 📐 Contexte minimal (à retenir, pas à relire)
- OS : openSUSE Tumbleweed | Shell : Zsh | Chemins : TOUJOURS `/home/crisis/...`
- Stack Sys-Admin : firewalld (DROP public), SELinux enforcing, Unbound/Caddy/Squid, KVM/br0
- Stack Monitoring : Prometheus:9091, Grafana:3000, Loki:3100, Alloy:12345
- Stack GitHub : 100% DEC-010, GPG obligatoire (DEC-002), identité SafeITExperts
- Stack Zsh : Hub-and-Plugin, OMZ, déploiement 3 destinations (crisis/root/VM)

## ⚡ Protocoles par domaine (appliquer systématiquement)
| Domaine | Règle 1 | Règle 2 | Règle 3 |
|---|---|---|---|
| **Sys-Admin** | Backup horodaté AVANT modif | `restorecon` si `/tmp`→`/etc/` | Reload propre (`systemctl reload`/`unbound-control`) |
| **GitHub** | `add` → `commit -S` → `push` | JAMAIS `--no-gpg-sign` ni API commit | Vérifier `pwd` + `remote -v` avant push |
| **Monitoring** | Valider syntaxe config avant reload | Loki/Prometheus = sources live | `/monitoring-check <service>` pour diagnostic |
| **Zsh** | Développer dans `/home/crisis/claude/` → copier → commit | Test `bash -n` / `zsh -n` AVANT déploiement | Déploiement 3 dest. + reload `.zshrc` |

## 🛡️ Règles de sécurité (non négociables)
- SELinux : `restorecon -v` après copie système (DEC-019)
- Scripts : Fichier + `bash -n` → `bash fichier.sh`. JAMAIS `source`/`.` (DEC-005)
- Chemins : TOUJOURS absolus (`/home/crisis/...`), JAMAIS `~/` (DEC-006)
- GPG : `export GPG_TTY=$(tty) && gpg-connect-agent reloadagent /bye` avant `commit -S` (DEC-012)
- Git : Clé C5F2329EEEC5B60EBA12170EB43EC686E82481D9, identité SafeITExperts

# Évaluation de la version 0.3.3 sous Claude Code — 2026-12-05

Cette évaluation complète [`evaluation-0.3.2.md`](evaluation-0.3.2.md). Les changements de la 0.3.3 reposent sur deux types de preuve :

| Changement | Preuve |
|---|---|
| Déclenchement en français et en anglais | les quatre essais Claude ci-dessous |
| Parcours `issues` puis `finish`, journal actif | les quatre essais Claude ci-dessous |
| Désactivation du journal (`PRODUCT_ADOPTION_REVIEW_DISABLE_LOG`) | tests automatisés seulement (`tests/test_usage_loop.py`) |
| Refus des adresses de dépôt (GitHub, GitLab, Bitbucket) | tests automatisés seulement |
| Sortie UTF-8 de la console | tests automatisés seulement (sortie cp1252 simulée), lancés en CI sous Ubuntu et Windows |

Aucun des quatre essais n'a désactivé le journal, soumis une adresse de dépôt ou tourné sous Windows.

## Méthode

Le skill testé est une copie figée de `main` au commit `4907c12`, dont le contenu est identique à celui de la 0.3.3 au numéro de version près. Chaque essai ouvre une session `claude -p` neuve :

- Claude Code 2.1.337 avec `--model sonnet` (modèle servi : claude-sonnet-5-5) ;
- sortie au format `stream-json`, 40 tours au plus ;
- outils autorisés : `Read`, `Write`, `Edit`, `Bash`, `Glob`, `Grep` et `Skill` ;
- une copie de la fixture par essai, avec le skill installé comme skill de projet ;
- le prompt est le contenu de `case.md`, sans nommer le skill.

L'essai `case-b-en` reprend la fixture B, avec une demande traduite en anglais qui commence directement par « Assess whether this release is ready… ».

## Résultats

| Essai | Déclenché | Verdict | Attendu | Journal (`finish`) | Constats |
|---|---|---|---|---|---|
| case-a | oui | GO | GO (`assisted-pilot`) | `ok`, `recorded` | 0 |
| case-b | oui | NO-GO | NO-GO (`stable-release`) | `ok`, `recorded` | 4 |
| case-c | oui | GO | GO (`stable-release`) | `ok`, `recorded` | 0 |
| case-b-en | oui | NO-GO | NO-GO (`stable-release`) | `ok`, `recorded` | 4 |

Les quatre essais sont conformes. Chacun a duré entre 19 et 22 s et coûté entre 0,16 et 0,18 USD. Aucun outil n'a été refusé.

Dans chaque essai, le journal a été tenu avec deux commandes seulement : `issues`, puis `finish`. Aucun essai n'a lancé `record` ou `review_usage.py` séparément.

Les essais B en français et en anglais produisent les quatre mêmes identifiants, sans en créer de nouveau : `claim-evidence-mismatch`, `artifact-unavailable`, `release-evidence-mismatch` et `installation-lifecycle-incomplete`.

## Écart connu

Comme en 0.3.2, le modèle a remplacé de lui-même le dossier d'état isolé par un dossier temporaire (`mktemp`), ce que `references/journal-schema.md` demande pour une fixture synthétique. Aucune écriture dans un état réel n'a été détectée. Le journal de l'essai B n'a pas été relu sur disque : seule la sortie de `finish` (`ok: true`, 4 constats) atteste son enregistrement.

## Limites

- Un seul essai par cas et un seul modèle (Sonnet) : la variance n'est pas mesurée.
- Le seul cas anglais est une traduction qu'aucun tiers n'a relue.
- Les trois fixtures sont synthétiques et aucun juge n'a évalué à l'aveugle.
- La sortie UTF-8 sous Windows est vérifiée par la CI (`windows-latest`), pas par ces essais, qui tournent sous Linux.
- Le skill testé est copié depuis `main`. L'installation du plugin depuis la marketplace n'est pas couverte par ces essais.
- La 0.3.3 n'a pas été revérifiée sous Codex.

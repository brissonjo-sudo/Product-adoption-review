# Évaluation de la version 0.3.2 sous Claude Code — 2026-12-04

Complète [`evaluation-0.3.1.md`](evaluation-0.3.1.md). Elle répond à deux questions :
la 0.3.2 rend-elle toujours les verdicts attendus, et le skill se déclenche-t-il sur une
demande rédigée en anglais ?

## Méthode

Chaque essai est une session `claude -p` neuve. Les paramètres :

- Claude Code 2.1.337, `--model sonnet` (modèle servi : claude-sonnet-5-5) ;
- sortie `stream-json` ;
- au plus 40 tours ;
- outils autorisés : `Read,Write,Edit,Bash,Glob,Grep,Skill`.

Chaque essai tourne sur une copie de la fixture, où le skill est installé comme skill de projet (`.claude/skills/`). Le prompt est le contenu de `case.md`, sans citer le skill.

L'essai `case-b-en` reprend la fixture B avec une traduction anglaise de la demande. Les transcriptions ont été analysées par script pour relever :

- le déclenchement du skill ;
- le verdict ;
- les refus d'outils ;
- l'enregistrement du journal.

Le skill évalué est le contenu de la 0.3.2. Il inclut déjà le commit suivant, qui ajoute l'option de désactivation du journal ; cette option n'était pas activée pendant les essais.

## Résultats

| Essai | Déclenché | Verdict | Attendu | Journal | Constats |
|---|---|---|---|---|---|
| case-a | oui | GO | GO (`assisted-pilot`) | enregistré | 0 |
| case-b | oui | NO-GO | NO-GO (`stable-release`) | enregistré | 4 |
| case-c | oui | GO | GO (`stable-release`) | enregistré | 0 |
| case-b-en | oui | NO-GO | NO-GO (`stable-release`) | enregistré | 4 |

Les quatre essais sont conformes et aucun outil n'a été refusé. Chaque essai a duré entre 18 et 21 s et coûté environ 0,16 USD.

Les deux essais B portent les mêmes identifiants, en français comme en anglais :

- `claim-evidence-mismatch` ;
- `artifact-unavailable` ;
- `release-evidence-mismatch` ;
- `installation-lifecycle-incomplete`.

Le regroupement entre langues fonctionne donc comme prévu.

Par rapport à la 0.3.1 :

- le journal est enregistré dans 4 essais sur 4, contre 1 sur 1 après correction en 0.3.1 et 0 sur 9 avant ;
- le déclenchement en anglais, jamais mesuré jusqu'ici, fonctionne sur cet essai.

## Écart : isolation de l'état

Dans les quatre essais, le modèle a lui-même redéfini `PRODUCT_ADOPTION_REVIEW_STATE_DIR` vers un dossier temporaire (`mktemp -d`). Il remplaçait ainsi l'état isolé fourni par le protocole. C'est le comportement que `references/journal-schema.md` demande pour une fixture synthétique : le skill a reconnu les cas de test et n'a pas touché au compteur réel. Aucun `usage.jsonl` n'a été écrit hors de ces dossiers temporaires.

Pour l'essai B, le modèle a supprimé son dossier temporaire après coup. Son journal n'est donc connu que par la sortie de `record` (`ok: true`, 4 constats).

## Limites

- Un seul essai par cas, sur un seul modèle (Sonnet). Aucune mesure de variance.
- Un seul cas en anglais. La traduction n'a pas été relue par un tiers.
- Trois fixtures synthétiques, sans juge en aveugle.
- La 0.3.2 n'a pas été revérifiée sous Codex.

## Complément : description avec déclencheurs anglais (non publié)

Après l'ajout de déclencheurs anglais à la description, trois essais ont été relancés avec la même méthode. Cette fois, le prompt anglais commence directement par « Assess whether this release is ready… ».

| Essai | Déclenché | Verdict | Attendu | Journal (sortie de `record`) | Constats |
|---|---|---|---|---|---|
| case-a | oui | GO | GO | `ok: true` | 0 |
| case-c | oui | GO | GO | `ok: true` | 0 |
| case-b-en | oui | NO-GO | NO-GO | `ok: true` | 4 |

Aucune régression n'apparaît en français. Le déclenchement en anglais tient aussi sans titre devant la demande. Les limites restent les mêmes : un essai par cas et un seul modèle.

## Complément : commande `finish` (non publié)

Deux essais ont été relancés avec la même méthode, après le passage du SKILL à `usage_log.py finish --input … --remove-input`.

| Essai | Verdict | Commandes de journal | `ok` | Constats | Fichier d'entrée |
|---|---|---|---|---|---|
| case-a | GO | `issues`, puis `finish` | `true` | 0 | supprimé |
| case-b | NO-GO | `issues`, puis `finish` | `true` | 4 | supprimé |

Aucun appel séparé à `record` ou à `review_usage.py`, et aucun refus d'outil. Pour l'essai B, le modèle a tronqué lui-même la sortie de `finish` : `review` et `status` n'y sont pas mesurés, mais le journal relu sur disque contient bien l'usage et ses 4 constats.

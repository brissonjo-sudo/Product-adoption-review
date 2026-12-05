# Changelog

## [0.3.3] - 2026-12-05

- Journal local actif par défaut (section du SKILL renommée « Journal local (actif par
  défaut) »), désactivable par `PRODUCT_ADOPTION_REVIEW_DISABLE_LOG=1` : le contrat reste
  validé, rien n'est écrit (ni dossier d'état, ni identifiant), `status` signale
  `log_enabled`. La sortie de `record` contient désormais `recorded` et `log_enabled`.
- Prénom retiré des fichiers suivis (CHANGELOG, tests), conformément à l'étape 9.
- Description du skill : déclencheurs anglais explicites (revue de release, lancement,
  bêta, pilote, GO / NO-GO avant diffusion), testés par le contrat.
- Journal : une adresse `github.com`, `gitlab.com` ou `bitbucket.org` (hôte nu, `www.` ou
  `gist.`) suivie d'un chemin est refusée, y compris `github.com/features`, car elle nomme un compte ou un projet et annule le hachage de `project_root`.
  Revient sur la décision 0.2.0 qui acceptait toute URL publique sans paramètres ; les
  autres URL publiques restent acceptées.
- `.claude-plugin/marketplace.json` : installation sous Claude Code par
  `/plugin install … --marketplace`, validée par `claude plugin validate` ; la copie manuelle
  reste documentée pour Codex.
- `usage_log.py finish --input fichier.json --remove-input` : enregistrement, bilan
  éventuel et état en un seul appel, au lieu de trois appels et d'une suppression. Une
  erreur de bilan, de suppression ou de lecture de l'état n'annule pas l'enregistrement et
  n'invite pas à le relancer.
- CI : job `lint` avec ruff (règles E, F, W, I, B, UP, format) et mypy sur les scripts,
  vérifiés pour Linux et Windows ; configuration dans `pyproject.toml`, outils de
  développement seulement. `AGENTS.md` liste les contrôles à lancer avant une PR.
- Sortie JSON des scripts toujours en UTF-8 : sous Windows (cp1252), les accents de
  `issues`, `record` ou `finish` n'étaient pas lisibles en UTF-8 par un agent.

## [0.3.2] - 2026-12-04

- Revue du bilan 0011-0020 acceptée. Étape 9 : avant une diffusion publique, vérifier
  les fichiers suivis et l'historique publié, auteurs de commits compris (motif
  `personal-data-in-public-repo`, 3 projets en un mois).
- Vocabulaire partagé enrichi : `personal-data-in-public-repo`,
  `install-prerequisite-unverified`, `docs-out-of-sync`, `distribution-status-ambiguity`.
- Audit multi-angles du 2026-12-04 ([`docs/audit-2026-12-04.md`](docs/audit-2026-12-04.md)) :
  - filtre du journal : téléphones, IBAN, jetons Slack, JWT, clés Google et mots-clés
    français refusés ; utiliser `docs/` sans barre initiale pour un chemin relatif ;
  - verrou système pour la génération des bilans et la création atomique de l'identifiant
    d'installation ; écriture du rapport atomique ;
  - le bilan tolère les anciens événements incomplets, sans compter les projets inconnus.

## [0.3.1] - 2026-11-06

- Décisions `GO`, `GO conditionnel` et `NO-GO` définies dans la rubrique : toute action
  requise avant la diffusion rend la décision conditionnelle. Écart observé sous Claude,
  qui rendait GO là où Codex rendait GO conditionnel pour le même constat.
- Description du skill enrichie de déclencheurs explicites (évaluer une diffusion, une
  release, un lancement, verdict GO / NO-GO) : le skill ne s'activait pas dans un cas sur
  trois sous Claude.
- `usage_log.py record --input fichier.json` : voie recommandée pour journaliser. Sous
  Claude, la longue ligne de commande de `record` était refusée par le contrôle des
  commandes (0 enregistrement sur 9 essais). Le fichier refuse les champs inconnus.
- `review_usage.py` fonctionne en mode `python -I` : l'import de `usage_log` échouait,
  si bien que le bilan ne pouvait jamais être lancé par un agent qui isole Python.
- Évaluation sous Claude du cas A (pilote accompagné) : GO, là où Codex rendait GO
  conditionnel. Décision du mainteneur : GO est juste, l'étape 10 n'exige que des signaux
  observables, sans seuil chiffré. Aucune règle ajoutée.

## [0.3.0] - 2026-11-06

Corrections issues de la lecture des 14 usages réels du pilote.

**Migration (Windows, journal antérieur).** Copier le contenu de l'ancien dossier vers
`~/.local/share/product-adoption-review/`, fichier `install-id` compris pour conserver les
pseudonymes de projet. L'ancien dossier est l'un des deux suivants :

- `%LOCALAPPDATA%\Codex\product-adoption-review\` ;
- avec l'application Codex du Microsoft Store :
  `%LOCALAPPDATA%\Packages\OpenAI.Codex_<id>\LocalCache\Local\Codex\product-adoption-review\`.

Tant que la copie manque, `usage_log.py status` renvoie `legacy_state_dir` et le nombre
d'usages non migrés. Garder l'ancien dossier jusqu'à vérification des chiffres.

- **Emplacement d'état unique** `~/.local/share/product-adoption-review` (ou
  `$XDG_DATA_HOME`) sur tous les systèmes : l'application Codex du Microsoft Store
  virtualisait `%LOCALAPPDATA%`, rendant le journal introuvable et scindant le compteur.
  Le bilan est référencé en chemin relatif.
- Commande `usage_log.py issues` : vocabulaire partagé et identifiants du journal ;
  `record` signale un identifiant inédit. Un identifiant ne nomme jamais un projet.
- Seuils de promotion calculés sur tout l'historique, et non plus sur le seul lot.
- Décision humaine enregistrée par `review_usage.py --decide` ; `status` liste les bilans
  acceptés et non décidés.
- README : exemple de verdict ; CI sur Python 3.10 et 3.13.
- Premier bilan (0001-0010) accepté : ses cinq motifs récurrents confirment des étapes
  existantes, sans nouvelle règle ; identifiant `demo-missing` ajouté au vocabulaire.

## [0.2.0] - 2026-09-22

- Verdicts rattachés à un niveau de diffusion explicite.
- Preuves qualifiées par état et portée de version.
- Regroupement des constats par identifiant stable, avec compatibilité des anciens journaux.
- Candidats d'amélioration enrichis d'un changement minimal et d'un test de non-régression.
- Promotion immédiate d'un blocage limitée aux défauts reproductibles.
- Évaluation ciblée Sol/élevé sur trois fixtures synthétiques de diffusion contrastées.
- Contrat CLI du journal documenté après un défaut de sortie observé ; aucune inflation
  du compteur réel par les fixtures ni par les constats doublonnés d'un même audit.
- Journal : une écriture interrompue ne fait plus perdre l'événement suivant ni ne rend
  le journal illisible ; un verrou orphelin de plus de 60 s est levé.
- Filtre de sensibilité étendu aux clés `sk-`/`AKIA`, e-mails et chemins Unix, `~` et UNC ;
  les URL publiques sans paramètres sont acceptées.
- Le script refuse plus de quatre constats, l'ancien format à trois champs à l'écriture
  et un seuil non positif.
- Manifeste Claude aligné sur 0.2.0 ; CI sous Ubuntu et Windows, jeton en lecture seule.
- Installation documentée : emplacements, vérification, mise à jour, désinstallation.

## [0.1.0] - 2026-09-21

- Pilote privé : audit transverse, journal local assaini et bilan par lots de dix usages.

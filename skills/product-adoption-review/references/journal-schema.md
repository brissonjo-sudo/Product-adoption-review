# Contrat du journal local v2

Le script `usage_log.py record` construit l'événement JSON. Fournir uniquement ses
arguments ; ne pas inventer des champs tels que `artifact_type` ou `verdict`.
Le verdict et ses limites sont enregistrés dans `outcome` et `decision`.
Dans les champs texte, écrire les chemins relatifs sans barre initiale (par exemple
`docs/`). Le journal doit rester exempt de chemins absolus.

## Voie recommandée : fichier d'entrée

Écrire les arguments dans un fichier JSON temporaire, hors de tout dépôt Git, avec l'outil
d'écriture de l'agent, puis exécuter une commande courte :

```bash
python <dossier-du-skill>/scripts/usage_log.py finish --input <fichier.json> --remove-input
```

`finish` enchaîne `record --input`, la génération éventuelle du bilan
(`review_usage.py`) et `status`, puis supprime le fichier d'entrée si l'enregistrement a
réussi. La sortie contient `record`, `review` et `status`. Une erreur de bilan est rendue
dans `review.error` sans annuler l'enregistrement : relancer alors `review_usage.py` seul,
jamais `finish`, qui doublerait l'audit. `record --input` reste disponible seul.

Une longue ligne de commande pleine de guillemets peut être refusée par le contrôle des
commandes de l'agent ou par Windows. Le fichier reprend les noms d'arguments ci-dessous en
`snake_case` ; les arguments répétables deviennent des listes :

```json
{
  "project_root": ".",
  "artifact_kind": "document",
  "trigger": "remise pilote",
  "audience": "animateurs volontaires",
  "channel": "remise directe",
  "target_stage": "assisted-pilot",
  "finding": [],
  "improvement": [],
  "decision": ["GO pour le pilote accompagné"],
  "verification": ["fiche relue statiquement"],
  "outcome": "GO",
  "completed": true
}
```

Le script refuse tout champ inconnu et tout mélange de `--input` avec d'autres options.
Avec `record` seul, supprimer le fichier temporaire après un enregistrement réussi.

## Arguments

Arguments obligatoires : `--project-root` (haché, non conservé en clair),
`--artifact-kind` (`repository`, `plugin`, `application`, `document`, `release`, `other`),
`--trigger`, `--audience`, `--channel`, `--target-stage` et `--outcome`.
Ajouter `--completed` uniquement pour un audit terminé.

Arguments répétables :

- `--finding 'issue-id|categorie|severite|preuve|version|reproductible|resume'` ;
- `--improvement 'issue-id|changement-minimal|test'` ;
- `--decision 'decision assainie'` ;
- `--verification 'controle et limites'`.

Utiliser `true` ou `false` pour la reproductibilité. Le script refuse plus de quatre
`--finding` et l'ancien format à trois champs ; les anciens événements du journal restent
lus par le bilan. Chaque identifiant figure une seule fois par audit ; chaque constat
possède une proposition correspondante. Le script
conserve les propositions dans `improvements`, séparément de `findings`.
Un audit sans défaut comporte zéro `--finding` et zéro `--improvement`.

## Identifiants entre projets

Avant d'enregistrer, exécuter `usage_log.py issues`. La commande liste le vocabulaire
partagé (avec sa description) puis les identifiants déjà présents dans le journal, avec
leurs occurrences et leur nombre de projets. Réutiliser un identifiant existant dès que
le problème est de même nature, sans modifier les anciens événements. Un événement
sans identifiant de projet peut compter comme occurrence, jamais comme projet distinct.

Un identifiant nomme la **nature** du problème, applicable à n'importe quel projet. Il ne
contient jamais le nom d'un projet, d'un produit, d'un service ou d'une version. Exemple :
`installation-lifecycle-incomplete`, pas `plugin-x-install-missing`.

`record` renvoie `new_issue_ids` lorsqu'un identifiant est inédit. Ce n'est pas un refus :
un problème réellement nouveau mérite un nouvel identifiant. Ne pas fusionner des
problèmes distincts pour atteindre un seuil.

## Journal désactivé

La sortie de `record` reprend l'événement et ajoute `recorded` (`true` si l'événement est
écrit) et `log_enabled`. Avec `finish`, une clé `warning` signale un incident survenu après
l'enregistrement (suppression du fichier, lecture de l'état) : l'audit est enregistré, ne
pas relancer `finish`.

Avec `PRODUCT_ADOPTION_REVIEW_DISABLE_LOG=1` (ou `true`, `yes`, `oui`), `record` valide
les arguments et renvoie l'événement avec `"recorded": false` sans créer de fichier ;
`status` renvoie `"log_enabled": false` ; `review_usage.py` ne génère aucun bilan et
refuse `--decide`. Ne pas contourner ce choix de l'utilisateur.

## Validation isolée

Pour une fixture synthétique ou un test du schéma, définir
`PRODUCT_ADOPTION_REVIEW_STATE_DIR` vers un répertoire temporaire propre à ce test
avant d'exécuter les scripts. Vérifier que le compteur réel est inchangé après le test.
Une proposition JSON seule ne vaut pas un enregistrement validé.

## Mise à jour locale

Pour un même répertoire d'état, arrêter les anciens scripts avant de passer à la
nouvelle version afin de ne pas mélanger deux mécanismes de verrouillage.
Les journaux et l'identifiant restent compatibles. Le fichier `.journal.lock` est
persistant : sa présence ne signale pas une opération en cours. Ne pas le supprimer ;
le système libère le verrou quand le processus termine.

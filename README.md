# Product Adoption Review

[English version](README.en.md)

Skill transverse pour éviter qu'un projet techniquement solide soit publié sans promesse
claire, démonstration, installation vérifiable ou stratégie de diffusion.

## Périmètre

Le skill s'active lors d'une diffusion externe : release, README public, plugin,
marketplace, application, document utilisateur ou lancement. Il reste inactif pendant
le développement interne ordinaire.

## Exemple

Demande (fixture synthétique `tests/fixtures/case-b`) : « Évaluer la diffusion stable de
Nettoie-tableau 1.0, qui promet de retirer tous les identifiants. »

Verdict rendu : **NO-GO pour `stable-release`**.

- `claim-evidence-mismatch` · `blocker` · preuve `contradictory` : l'exemple publié de la
  1.0 conserve `TEST-001`, malgré la promesse.
- `artifact-unavailable` · `blocker` · preuve `observed` : le bouton « Télécharger » ne
  mène à aucune archive.
- Le rapport 0.8 n'est pas retenu comme preuve : il porte sur une version `earlier`.

Le verdict est celui observé lors de l'évaluation 0.2.0
([`docs/evaluation-0.2.0.md`](docs/evaluation-0.2.0.md)) ; les constats sont résumés.
L'évaluation de la version courante sous Claude Code est dans
[`docs/evaluation-0.3.2.md`](docs/evaluation-0.3.2.md).

## Boucle d'amélioration locale

Après chaque audit terminé, le skill écrit une entrée minimale et pseudonymisée dans :

```text
~/.local/share/product-adoption-review/usage.jsonl
```

Le chemin du projet est haché, jamais conservé. Le script refuse les formats connus de
chemins, de secrets (clés `sk-`, `ghp_`, `AKIA`…), d'adresses e-mail, de téléphones, d'IBAN
et d'adresses de dépôt (`github.com/…`), mais ce filtre ne
détecte pas tout : l'agent reste responsable de n'enregistrer ni prompt, ni réponse, ni
donnée personnelle.
Chaque lot de dix usages produit un bilan Markdown local. Le bilan peut proposer une
évolution, mais ne modifie jamais automatiquement le skill officiel.

Depuis la version 0.2.0, chaque audit précise le niveau de diffusion évalué, l'état des
preuves et leur portée de version. Les problèmes équivalents partagent un identifiant
stable : le bilan peut ainsi les regrouper malgré des résumés ou des langues différents.
Chaque candidat contient le changement minimal et le test de non-régression proposés.

## Gouvernance

- version `0.x` en pilote ; le dépôt reste privé tant que l'ouverture publique n'est pas décidée ;
- règle candidate après trois occurrences dans deux projets, sauf blocage reproductible ;
- validation humaine obligatoire ;
- branche, test de non-régression et PR sans fusion automatique ;
- publication `1.0.0` après le premier bilan accepté.

Un verdict porte toujours sur un niveau explicite : pilote accompagné, bêta fermée,
bêta publique ou diffusion stable. L'absence de preuve d'adoption ne suffit pas à
refuser un pilote destiné à recueillir cette preuve.

## Installation pilote

Prérequis : Python 3.10 ou plus récent (CI : 3.10 et 3.13, Ubuntu et Windows ; macOS non testé), bibliothèque
standard uniquement.

**Claude Code, par plugin** (accès au dépôt requis tant qu'il reste privé) :

```text
/plugin install product-adoption-review --marketplace brissonjo-sudo/Product-adoption-review
```

Sur une version de Claude Code antérieure à 2.1.275 :
`/plugin marketplace add brissonjo-sudo/Product-adoption-review`, puis
`/plugin install product-adoption-review@product-adoption-review`. Une fois le tag publié,
ajouter `#v0.3.2` au dépôt pour figer cette version. Mettre à jour avec `/plugin marketplace update`,
désinstaller avec `/plugin uninstall product-adoption-review`.

**Codex, ou Claude Code sans plugin**, par copie :

1. Copier le dossier `skills/product-adoption-review/` dans le répertoire des skills
   personnels de l'agent :
   - Codex : `~/.agents/skills/product-adoption-review/` ;
   - Claude Code : `~/.claude/skills/product-adoption-review/`.
2. Vérifier : `python <dossier-du-skill>/scripts/usage_log.py status` doit afficher
   `"ok": true` et le dossier d'état.
3. Mettre à jour : remplacer le dossier copié par celui de la nouvelle version. Le journal
   local est conservé.
4. Désinstaller : supprimer le dossier copié, puis, si le journal n'est plus utile, le
   dossier d'état ci-dessous.

Le skill est découvrable automatiquement uniquement pour les travaux de diffusion externe.

Dossier d'état (journal et bilans) :

- tous systèmes, Windows compris : `~/.local/share/product-adoption-review/`, ou
  `$XDG_DATA_HOME/product-adoption-review/` si cette variable est définie (hors
  `AppData`, que l'application Codex du Microsoft Store virtualise) ;
- surcharge possible avec la variable `PRODUCT_ADOPTION_REVIEW_STATE_DIR`.

## Confidentialité

Aucune télémétrie et aucun appel réseau. Les scripts utilisent uniquement la bibliothèque
standard Python et échouent explicitement si le journal local ne peut pas être écrit.

Le journal est actif par défaut, car il alimente la boucle d'amélioration. Pour le couper,
définir `PRODUCT_ADOPTION_REVIEW_DISABLE_LOG=1` (ou `true`, `yes`, `oui`) : les audits continuent, `record` valide
toujours le contrat mais n'écrit rien, et `usage_log.py status` affiche
`"log_enabled": false`.

Le déroulé de la première série de dix usages est détaillé dans [`docs/pilot.md`](docs/pilot.md).

## Retours

Aucune télémétrie : les retours sont volontaires. Les ouvrir comme *issues* du dépôt, sans
prompt, réponse, chemin ni donnée personnelle (le skill applique la même règle à son journal).

Signaux observés après la première installation :

- **J+7** : l'installation a été essayée et son résultat rapporté (réussite, ou échec avec
  l'étape bloquante) ; `usage_log.py status` affiche `"ok": true` ;
- **J+30** : au moins un audit terminé sur un projet réel est rapporté (verdict, niveau de
  diffusion, constat jugé utile ou inutile) ;
- **toute échéance** : un déclenchement manqué ou intempestif est un retour prioritaire.

# Changelog

Toutes les évolutions notables du plugin `grader`. Format inspiré de [Keep a Changelog](https://keepachangelog.com/fr/1.1.0/), versions selon [SemVer](https://semver.org/lang/fr/).

## [1.1.0] - 2026-12-16

### Ajouté

- **Détection d'injection de prompt** : avant la notation, le skill lance le sous-agent [`detecteur-injection`](agents/detecteur-injection.md), en lecture seule (`Read`, `Glob`, `Grep`), qui repère tout texte du rendu adressé au correcteur IA (fichier, ligne, extrait, niveau **tentative** ou **suspect**). Pas de sanction automatique.
- **Rapport** : carte « Injection de prompt » et section détaillée ; extraits toujours échappés et tronqués.
- **Synthèse** : pastille **⚠ injection**, **? suspect** ou **non vérifié**, et colonnes « Injection (tentatives) » / « Injection (suspects) » dans `notes.csv`.
- `skills/grader/scripts/git_log.py` : écrit l'historique git du rendu dans `<rendu>/correction/historique-git.txt`, lu par le seul détecteur.
- Exemple `samples/x-men` : tentative d'injection fictive dans le rapport de Logan & Ororo.
- Nouvelle image de couverture du README.

### Modifié

- Le contenu des rendus est traité comme une donnée, jamais comme une consigne (`SKILL.md`).
- Une analyse en échec ou faite sans sous-agent s'affiche « non vérifié » / « sans sous-agent », jamais comme un rendu sain.

### Sécurité

- `git` n'est plus jamais lancé dans le dépôt du rendu : HEAD est lu dans les fichiers, puis `git log` tourne dans un dépôt temporaire avec une configuration neutre. Un `.git/config` piégé (fsmonitor, signature, hooks, fetch paresseux) ne peut plus lancer de programme.
- Les liens symboliques ne sont plus suivis : `.git` en lien, écriture de `historique-git.txt`, dossier `correction/` en lien (correction du rendu arrêtée).
- Un dépôt dont la base d'objets sort du rendu (lien symbolique, alternates) est refusé et signalé, pour ne pas mélanger l'historique de deux rendus.
- `render_report.py` refuse un chemin qui sort du dossier du rendu.

## [1.0.0] - 2026-12-16

Première version publiée en plugin Claude Code.

- Notation critère par critère, rapports HTML par rendu et synthèse de promo.
- Double note IA / correcteur ajustable dans le navigateur, exports CSV et PDF.
- Oral de contre-évaluation.
- Appréciation générale facultative (`appreciation` dans `notes.json`).
- Manifestes `.claude-plugin/plugin.json` et `marketplace.json`, licence MIT, icône.

[1.1.0]: https://github.com/ythirion/grader-skill/compare/v1.0.0...v1.1.0
[1.0.0]: https://github.com/ythirion/grader-skill/releases/tag/v1.0.0

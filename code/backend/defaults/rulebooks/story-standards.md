# Standards de story

*Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.*

Le nombre de critères, l'échelle de points, les tailles et les tailles à découper sont des réglages ; ce texte dit comment écrire une story que les squads peuvent démarrer.

## Format

- **Titre** : court, il nomme ce que l'utilisateur obtient (« Recevoir un rappel avant l'échéance »), pas la solution technique.
- **En tant que** : un rôle du contexte produit (product manager, dev lead, designer, agency owner), ou l'administrateur de l'espace quand la story touche aux réglages d'un compte.
- **Je veux** : le besoin, dans les mots de l'utilisateur.
- **Afin de** : le bénéfice ; relié à un objectif du trimestre quand c'est le cas.

## Critères d'acceptation

- Chaque critère suit Étant donné / Quand / Alors et décrit un seul comportement, observable par un testeur sans lire le code.
- Chaque critère se teste seul, sans dépendre d'un autre.
- On couvre le cas nominal, au moins un cas limite ou d'erreur, et les droits d'accès quand la story y touche.
- Aucun détail d'implémentation : ni table, ni API, ni bibliothèque, ni maquette imposée.
- Rien qui ne soit appuyé par l'élément, ses preuves ou une hypothèse écrite.

## Hypothèses et questions ouvertes

- **Hypothèse** : ce que l'on suppose vrai pour écrire la story (un volume, un appareil, un comportement actuel).
- **Question ouverte** : ce que Camille ou la squad doit trancher avant de commencer ; une question bloquante le dit.

## INVEST

- **Indépendante** : livrable sans attendre une autre story, ou la dépendance est nommée.
- **Négociable** : le besoin est fixé, la solution reste ouverte.
- **Utile** : un utilisateur ou un client y gagne quelque chose qu'il voit.
- **Estimable** : la squad peut l'estimer ; sinon, ce qui manque est une question ouverte.
- **Petite** : elle tient dans un sprint avec de la marge.
- **Testable** : chaque critère dit comment vérifier qu'il est rempli.

## Complexité

Les points sont relatifs : on compare la story aux histoires de référence ci-dessous, en disant pourquoi elle demande plus ou moins. Ce qui fait monter les points : plusieurs zones du produit touchées, un service externe, des données existantes à reprendre, le mobile en plus du web, une incertitude forte. Devant une forte incertitude, on choisit plus de points et on écrit la question ouverte, plutôt que de sous-estimer.

### Histoires de référence (livrées)

| Story | Points | Pourquoi |
| --- | --- | --- |
| Trier les colonnes du tableau par échéance | 1 | un seul écran, un comportement, rien de nouveau à stocker |
| Dupliquer un projet avec ses tâches | 3 | une zone du produit, quelques règles (ce qui est copié ou non), pas de service externe |
| Archiver un projet terminé et le restaurer | 5 | plusieurs écrans d'une zone, des droits à respecter, des données existantes à filtrer |
| Mentionner un membre dans un commentaire | 8 | deux zones (tâches et notifications), un nouvel événement, web et e-mail |
| Historique des modifications d'une tâche | 13 | plusieurs zones, un volume de données qui grandit, des droits fins ; il a fallu le découper |

## Découpage

- Chaque tranche apporte de la valeur seule et se teste seule : on découpe par étape du parcours, par règle métier, par type de données, par plateforme (le web d'abord, le mobile ensuite), ou le cas simple d'abord.
- On ne découpe jamais par couche technique (interface, serveur, base de données).
- Chaque tranche a un titre et une phrase qui dit ce qu'elle livre.

## Définition de prêt

Une story est prête quand ses critères sont complets, ses points estimés, ses questions bloquantes listées et ses dépendances nommées.

## Story de bug

- **En tant que** : le rôle touché par le bug ; **Je veux** : le comportement attendu ; **Afin de** : ce que le bug empêche aujourd'hui.
- Les critères décrivent le comportement attendu dans le cas qui échouait, et vérifient que le cas habituel fonctionne toujours.
- Les conditions du bug que les preuves ne donnent pas (navigateur, fuseau horaire, taille de fichier…) sont des hypothèses ou des questions ouvertes.

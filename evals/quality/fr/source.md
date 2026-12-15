# Sauvegardes et règle 3-2-1

La règle 3-2-1 conserve trois copies des données, sur deux types de support différents, avec une copie hors site.

Une sauvegarde incrémentale n'enregistre que ce qui a changé depuis la dernière sauvegarde, quel qu'en soit le type.

Une sauvegarde différentielle enregistre tout ce qui a changé depuis la dernière sauvegarde complète.

Pour restaurer des sauvegardes incrémentales, il faut la sauvegarde complète et tous les incréments suivants, dans l'ordre.

Un dossier synchronisé n'est pas une sauvegarde, car une suppression est répercutée sur tous les appareils.

On ne peut pas se fier à une sauvegarde qui n'a jamais été restaurée lors d'un test.

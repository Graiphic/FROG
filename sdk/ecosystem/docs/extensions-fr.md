# Extensions de fichiers FROG

Un auteur écrit ses programmes dans des fichiers `.frog`. Une bibliothèque
éditable les organise dans une `.frlib`. Un paquet `.frp` distribue une
version dont le manifeste décrit le contenu et les dépendances.

| Extension | Usage |
|---|---|
| `.frog` | Programme FROG, avec sa face avant et son diagramme dans Studio. |
| `.frprj` | Projet FROG et références à ses documents. `.gsproj` est une ancienne extension de projet. |
| `.frlib` | Bibliothèque éditable qui référence ses membres et définit leurs droits d’accès. Les sources référencées accompagnent le fichier. |
| `.frp` | Paquet installable portant une identité et une version. `.bfrog` est l’ancienne extension du même format d’archive. |
| `.fclass` | Définition d’une classe, y compris ses données privées et ses méthodes. |
| `.ftype` | Définition de type partagée entre documents. |
| `.wfrog` | Description d’un widget et des modes de représentation pris en charge. |
| `.pfrog` | Projet empaqueté à ouvrir en copie de travail. |
| `.efrog` | Exemple empaqueté à consulter ou à ouvrir en copie de travail. |
| `.bridgefrog` | Paquet de pont d’exécution, avec son protocole et ses capacités. |
| `.driverfrog` | Paquet de pilote dont l’installation implique le système d’exploitation. |

Par exemple, l’auteur édite `Calculs.frlib` avec ses membres `Somme.frog`
et `Produit.frog`. Le destinataire installe `Calculs-1.0.frp`. Pour un
paquet historique nommé `Calculs-1.0.bfrog`, le manifeste et les
empreintes continuent de définir l’identité du paquet. Une référence
`bfrog:///` conserve la version, le symbole et les empreintes exactes,
quel que soit le suffixe du fichier archivé.

[Contrats de distribution](architecture.md) ·
[Schéma de la bibliothèque éditable](../schemas/project-library.schema.json) ·
[Exemple de paquet source](source-document-libraries.md)

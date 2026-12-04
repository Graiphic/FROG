# Extensions de fichiers FROG

Le préfixe `fr` abrège **FROG**. Pour créer et publier une bibliothèque, on écrit ses programmes dans des fichiers `.frog`, on les organise dans une `.frlib`, puis on distribue une version dans un `.frp`.

| Extension | Signification et usage |
|---|---|
| `.frog` | Programme FROG. Studio ouvre sa face avant et son diagramme. |
| `.frprj` | Projet FROG. Il organise les documents du projet et leurs références. `.gsproj` est une ancienne extension de projet. |
| `.frlib` | FROG Library. La bibliothèque éditable référence ses membres et définit leurs droits d’accès. Les fichiers membres l’accompagnent. |
| `.frp` | FROG Package. Paquet versionné que le destinataire installe pour utiliser la bibliothèque. Son manifeste décrit le contenu, les contributions aux palettes et les dépendances. |
| `.fclass` | Définition d’une classe FROG. Elle décrit notamment ses données privées et ses méthodes. |
| `.ftype` | Définition de type partagée entre plusieurs documents. |
| `.wfrog` | Description d’un widget et des modes de représentation pris en charge. |
| `.pfrog` | Projet empaqueté pour le transport. Le destinataire en crée une copie de travail. |
| `.efrog` | Exemple empaqueté. Le destinataire peut le prévisualiser puis en créer une copie de travail. |
| `.bridgefrog` | Paquet de pont d’exécution. Son manifeste déclare le protocole et les capacités du pont. |
| `.driverfrog` | Paquet de pilote dont l’installation implique le système d’exploitation. |

Par exemple, l’auteur édite `Calculs.frlib` et ses membres `Somme.frog` et `Produit.frog`. Le destinataire installe `Calculs-1.0.frp`. Dans un appel enregistré, Studio identifie le membre installé par une référence `frp:///` qui fixe sa version, son origine et les empreintes du manifeste et du contrat. Le manifeste précise si son contenu est source, compilé ou mixte.

## Construire un paquet et reproduire un environnement

Une **recette de construction** appartient à l’auteur et décrit comment produire un paquet. Une **configuration de paquets** appartient au projet consommateur et fixe les versions nécessaires pour reproduire son environnement. Les noms `.frpb` (FROG Package Build) et `.frpc` (FROG Package Configuration) sont proposés pour d’éventuels documents dédiés. Leur prise en charge nécessitera une commande de création et de réouverture dans Studio.

Dans LabVIEW, le paquet que l’on distribue est un `.vip`. VIPM utilise `.vipb` pour les réglages de construction et `.vipc` pour la configuration. Un `.vipc` peut référencer les paquets ou en inclure une copie pour une installation hors ligne. [Réglages de construction et de configuration dans VIPM](https://support.vipm.io/hc/en-us/articles/214136163-Using-VI-Package-Builder-with-Source-Code-Control) · [Contenu d’une configuration VIPC](https://support.vipm.io/hc/en-us/articles/214135883-How-to-use-VI-Package-Configurations-VIPC)

Le profil du manifeste détermine comment traiter chaque archive. [Contrats de distribution](architecture.md) · [Bibliothèques de projet](editable-project-libraries.md)

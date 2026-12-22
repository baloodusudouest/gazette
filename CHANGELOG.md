# Journal des versions

## 0.39.0 — 22 décembre 2026 (« Nom du village » : un réglage, plus aucun nom réel dans le dépôt)
Remarque d'Ultron : la banque d'inspiration livrée dans le dépôt public portait le nom réel du village des hôtes.
- **Réglages › Les publications › La Gazette › « Nom du village »** (40 caractères au plus, vide au départ, gardé seulement dans la base de l'appli). La banque d'inspiration écrit `{village}`, remplacé au moment où un texte est proposé (ou donné en exemple à l'IA du PC) ; le texte choisi entre tel quel dans l'aperçu et le PDF.
- Champ vide : « le village », avec les contractions (« une poule du village », « au village ») ; un nom réglé suit la même règle (« d'… », « du … », « des … »).
- Le changement est une ligne au Journal, annulable ; au premier remplissage d'un réglage vide, « Annuler » demande l'appui maintenu (vaut aussi pour les autres réglages des publications remplis pour la première fois).
- `{village}` accepté à l'import de la banque, gardé à l'export.
- Les textes déjà importés dans l'appli ne sont pas modifiés.
- Jamais essayé sur la vraie installation.

## 0.38.0 — 22 décembre 2026 (l'IA réécrit les titres et les remarques du livret Eurovision ; socle 0.18.1)
**Interface**
- Sur le numéro de **Good Evening Europe!** (demande du propriétaire), un bloc « Les gros titres et les remarques » : un ton à toucher (**Tabloïd moqueur**, **Commentateur télé**, **Sobre**), « **Réécrire avec l'IA** », puis pour chaque texte le texte actuel, jusqu'à trois propositions et « Garder l'actuel ». « Revenir au texte calculé » défait un choix. Rien ne change sans un choix. Le titre du livret et les commentaires des invités ne sont jamais réécrits.
- Boutons à bascule du socle : choisi en plein de la couleur de l'appli, les autres en contour. Les tuiles d'À traiter gardent leur style.
- La fiche Registre dit « En attente » (gris) tant que rien n'est arrivé de Registre, au lieu de « Ne répond pas ». En lecture seule, un geste de fiche n'est plus un bouton grisé.

**Serveur**
- L'IA du PC (même chemin que le reste : `GAZETTE_OLLAMA_URL`, puis le câble) reçoit les scores, les chansons, pays, artistes et les commentaires des invités avec leur prénom, jamais une photo. Une demande par texte. Longueurs bornées par texte : un titre trop long est écarté, une remarque est ramenée à ses phrases entières. Les sujets interdits des invités liés à carnet écartent une proposition. IA injoignable ou pas réglée : message clair (503), aucun texte fabriqué ; rien d'utilisable pour un texte : l'erreur s'affiche sur lui (422) et les suivants sont traités. Un gros titre n'a pas de point final. Les commentaires sont présentés à l'IA comme des citations, jamais des consignes. Résultat changé pendant qu'elle écrivait : rien n'est gardé (409).
- Les textes choisis sont gardés avec le numéro et imprimés à la place du texte calculé (aperçu et PDF). Un numéro approuvé repasse à relire. Une nouvelle version du résultat dans Douze points remet les textes calculés seulement si les faits (scores, chansons, classements) ont changé, et le Journal le dit. Une ligne au Journal par choix.
- `POST /api/eurovisions/{id}/textes/proposer`, `PUT /api/eurovisions/{id}/textes/{clé}` ; deux colonnes ajoutées à la table des numéros (`textes`, `propositions`).
- Socle 0.18.1 recopié (fichiers signés, boutons, Journal, fiches, appui maintenu, rail).
- Le même contexte (`num_ctx` 4096) à tous les appels à Ollama, pour éviter les rechargements du modèle.
- Chromium (PDF et tests) ne fait plus d'appels de fond vers le réseau.
- Jamais essayé sur la vraie installation : les propositions du vrai modèle (qualité, longueur, temps pour huit textes), l'impression d'un numéro aux textes réécrits.

## 0.37.2 — 21 décembre 2026 (IA du PC : Wi-Fi puis câble)
- **IA du PC par le Wi-Fi puis par le câble** (demande du propriétaire, 21/12/2026) : nouvelle variable facultative `GAZETTE_OLLAMA_URL_SECOURS`. Elle ne sert que si la première adresse ne se connecte pas (3 s), jamais après une réponse d'Ollama ni un délai de génération ; l'adresse qui répond est gardée 5 minutes. « Vérifier » essaie les deux et dit laquelle répond ; les deux coupées : « PC injoignable par le Wi-Fi ni par le câble ». Vide : rien ne change.
- Jamais essayé sur la vraie installation (basculement sur le vrai PC, adresse du câble).

## 0.37.1 — 20 décembre 2026 (un lien n'a plus de pourtour)
- Bouton du socle 0.17.3 recopié : `Button variant="link"` n'a plus le pourtour couleur de l'appli, qui entourait le texte au ras et le laissait déborder (vu par Julien dans Douze points le 20/12/2026).
- Jamais essayé sur la vraie installation.

## 0.37.0 — 20 décembre 2026 (charte commune 0.17.0 et remarques de la revue des écrans)
Charte commune 0.17.0 (Projectionniste 0.7.0 en est le pilote, validé le 20/12/2026) et remarques de Julien du même jour. Socle 0.17.1. Ce que Gazette fabrique s'appelle une **publication** ; « Journal » ne désigne plus que l'historique commun.

**Interface**
- Composants du socle 0.17.1 (boutons, appui maintenu pour effacer, icônes de ligne, interrupteur, Journal commun, rail, nouveautés, blocs repliables, champs, écrans vides et attentes), vert anis comme couleur de l'appli, contrôle automatique des boutons dans la CI.
- Menu : À traiter (avec son nombre), Livrets, Archives, Connexion, Réglages ; ouverture sur Livrets, sans surtitre ; la version en bas du rail ouvre les nouveautés.
- La Gazette, La Récidive et le livret Eurovision ont **la même disposition**, celle de La Récidive : nom et état côte à côte, sous-titre, puis la rangée de boutons sous le titre (IA, Fiche complète, Enregistrer, Approuver ou Approuvée), un seul bouton plein ; le retour mène à Livrets ou à À traiter selon d'où l'on vient ; la même barre de validation partout.
- Réglages par blocs : **une carte par publication**, aides complètes, mot des hôtes qui s'ajuste à son texte, simulation d'une publication, règles, restauration, Journal commun, lignes d'état (dossier de données, écriture, impression, rendu PDF), version.
- **Connexion** : sous la fiche de chaque lien, ce qui lui est propre : Banque d'inspiration et Top 5 (importer, exporter ou télécharger, **vider par appui maintenu**), envois vers carnet, numéros envoyés à Paperless (« Nettoyer la liste » et « Renvoyer » par appui maintenu), réglages du lien avec leur Enregistrer ; gestes de fiche (tout envoyer à carnet, anciens numéros à Paperless) sur la fiche du service.
- Plus aucune boîte de confirmation du navigateur ; dates de la charte ; « Approuvée » partout.
- Tuile « Dossier de données » dans À traiter quand le dossier refuse l'écriture, avec ce qu'il faut faire ; les erreurs des gestes s'affichent sous les boutons au lieu d'échouer en silence.
- Tests d'écran : 82 cas PC et iPhone.

**Serveur**
- **S0, le nom `journal` est libéré** : `app/journal.py` devient `app/publication.py` (les modèles de la Gazette, de La Récidive et de Good Evening Europe!) ; `app/journal.py` est maintenant le Journal commun du socle (copié, jamais retouché), avec `maison.py` et `paperless.py` (diffuseur 0.17.1). La clé de réglage `journal` en base et `PUT /api/reglages/journal` ne changent pas (charte § 8). `/health` annonce `fichiers_communs` ; `GET /api/changelog` ; `GET /api/etat` ; écriture d'essai du dossier de données au démarrage puis toutes les heures (tuile « À traiter » `donnees`, tâche `ecriture-du-dossier`) ; toute écriture sous `/api/` doit venir du même site (403 sinon), sauf `/api/connexion` ; `COPY CHANGELOG.md` dans le Dockerfile.
- **S1, aucun secret dans une réponse** : les réglages des publications sont tous des textes d'usage, aucun n'est secret (donc pas de forme `{regle, fin}`). Les guides de Connexion n'affichent plus l'adresse du PC ni celle de Douze points, seulement « réglée (variable) ». Test : aucune valeur de mot de passe, de jeton ou de clé, ni adresse privée, dans toutes les réponses GET.
- **S2, Journal commun** (`journal.db`) : l'ancien historique est repris ligne par ligne (une clé par ligne, non annulable, sans perte ni doublon, même après un retour arrière de la base) ; les lignes nouvelles sont des phrases françaises avec origine `ecran`, `automatique` ou `externe` : approbation et retrait d'approbation, enregistrements (une ligne par minute et par publication), PDF, envois à carnet et Paperless, imports et vidages de la Banque et du Top 5, changements de réglages (annulables « seulement si inchangé »), restauration (annulable). L'ancienne table n'est plus écrite ; `GET /api/reglages` ne rend plus `historique`. Une panne du Journal n'empêche aucun geste.
- **S3, Connexion** : la Banque d'inspiration et le Top 5 sont des fiches `source` (`contenu`, `importe_le`) ; leurs routes d'import, d'export et de vidage restent, plus `DELETE /api/culture` (retour à la version livrée). Les réglages liés à un service sont publiés sur sa fiche (`reglages: [{cle, nom}]`, clés inchangées) ; gestes `envoyer-tout` (carnet) et `anciens` (Paperless).
- **S4, vocabulaire** : « Approuvée » partout côté serveur ; aides des réglages avec majuscule et point ; libellé « Titre de la Gazette ». La coquille « Nos amis on des secrets » n'existe ni dans le code ni dans les modèles : c'est une valeur déjà enregistrée par Julien, elle n'est pas touchée.
- **S5, livret Douze points** : le logo remplit le badge rond ; le bandeau de couverture montre l'affiche entière (sans rognage, hauteur de bande lue dans l'image, au plus 40 px de plus que la bande de base) ; le titre du bandeau tient sur une seule taille, calculée pour la largeur.
- **Relecture d'Ultron (serveur)** :
  - G2 : `journal.DEFAUTS` restant dans `_titre_euro` devenait `publication.DEFAUTS` (le titre de l'édition spéciale vide en base cassait À traiter, Paperless, l'écran et le PDF Eurovision) ; pyflakes passe sur `app/` en test et en CI (`requirements-dev.txt`, `tests.yml`) ; deux oublis trouvés et corrigés (import inutile, variable inutilisée).
  - G3 : une seule fiche « Wikipédia » (`wikipedia`) : « Vérifier » lit le français et l'anglais, le détail dit les deux.
  - G4 : dates des fiches et guides de Connexion en forme commune (« 20 déc. 2026 à 14:03 », `_dh`), plus aucune forme machine.
  - G5 : les messages renvoient vers « Connexion › <fiche> » (Banque d'inspiration, Carnet, Paperless, Larousse, IA du PC) ; un test refuse tout « Réglages › » vers un bloc parti.
  - G6 : « Vérifier » d'une fiche (`POST /api/maison/services/{id}/verifier`) subit le contrôle de même origine (403 venu d'un autre site) ; l'Anneau, sans en-têtes de navigateur, passe.
  - G7 : la clé de reprise de l'ancien historique porte le numéro, le geste, la date et le texte (empreinte) : retour arrière avec numéros réutilisés sans perte ni doublon.
  - G8 : la reprise de l'ancien historique tourne en tâche de fond, par lots de 200, dans un fil : `/health` répond tout de suite.
  - G9 : correction unique de « Nos amis on des secrets » en « ont » dans une accroche de La Récidive déjà enregistrée (marque en base `corr_ont_0370`, ligne annulable au Journal, rien d'autre touché).
  - G10 : le titre du bandeau Douze points est ajusté en mesurant la largeur réelle dans le rendu (`window.ajusterTitre`, 12 à 30 px, une seule taille) ; test Chromium de débordement en largeur (40 « M », « Good Evening Europe! », titre long).
  - G14 : prénoms réels remplacés dans le dépôt public (CHANGELOG, banque, récidive, prompt, tests) ; un test le garde.
- Paperless : un PDF déjà connu (même empreinte) est relié, pas renvoyé ; un renvoi voulu sans correction ne crée donc pas de second document.
- Tests : `tests/test_serveur_0370.py` (34) et mises à jour des tests existants. **Jamais essayé sur la vraie installation** (voir REPRISE.md).

## 0.36.0 — 19 décembre 2026 (listes repliables)
Demande de Julien du 19/12/2026 : toute liste vit dans un bloc qu'on peut replier, pour moins faire défiler. Ouverte au départ jusqu'à 5 éléments, repliée au-delà ; aucune mémoire de l'état. Socle 0.15.0 (`frontend/src/lib/components/Repliable.svelte`, copié tel quel, plus un `svelte-ignore state_referenced_locally` : l'état de départ est voulu).
Listes passées dans `Repliable` (écran › liste) :
- À traiter › « Invités sans fiche », « Dates de naissance à vérifier », « Anniversaires proches du séjour », « Livrets à relire », « La Récidive : éditions à relire », « Good Evening Europe! : numéros à relire », « Nouvelle version du résultat », « Photos scandale à trouver », « Aucune photo scandale », « Préparations en échec » (forcée ouverte).
- Livrets › « Séjours à venir », « La Récidive · éditions », « Tous les livrets ».
- Archives › une liste par année.
- Réglages › « Essais en cours », « Numéros envoyés à Paperless », « Différences » (restauration), « Dernières entrées » (journal).
- Livret › « Articles de la page 2 », « Repères de l'année » ; Édition Eurovision › « Les duos ».
Laissées telles quelles : navigation, grille de tuiles d'À traiter, listes de choix (propositions de l'éditeur, contacts proposés à la saisie, `<select>`, choix de photo), rubriques de pépites de la fiche (déjà des accordéons), listes d'une page imprimée à nombre fixe et court (brèves, rumeurs, courrier, commentaires, « Déjà paru » déjà repliable), tuiles de la banque d'inspiration (5 compteurs), envois en attente (5 lignes au plus).
Tests : `test_liste_de_plus_de_5_elements_repliee_puis_ouverte_au_clic_0360` (Réglages › Essais en cours : 6 essais repliés, ouverts au clic ; 4 essais ouverts ; PC et iPhone). **Jamais essayé sur la vraie installation** (affichage sur PC et iPhone réels).

## 0.35.2 — 18 décembre 2026 (Prêt pour Immich 4 : recherches par curseur ; marche aussi avec Immich 3.4)
- **Prêt pour Immich 4 : recherches par curseur ; marche aussi avec Immich 3.4.** Les recherches de photos (`POST /api/search/metadata`) passent à la forme structurée d'Immich (`filter`, `cursor`, `nextCursor`), identique en 3.4.3 et en 4.0.0 ; les anciens champs à plat (`page`, `personIds`, `type`, `withDeleted`, `takenAfter`…) ne sont plus envoyés, Immich les refuse quand ils sont mêlés à `filter`.
- Même sens qu'avant : photos (pas les vidéos) hors corbeille ; la personne reconnue (`personIds: {all: [...]}`, un seul identifiant) ; dates `takenAt` de `gte` (début inclus) à `lt` (fin exclue) ; tag « scandale » `tagIds: {any: [...]}` ; membres d'un album `albumIds: {any: [...]}` (un seul échantillon, sans boucle). `size` gardé. L'ancien `isVisible` (inconnu d'Immich depuis longtemps, ignoré) est retiré.
- Gazette n'écrit toujours jamais dans Immich (test ajouté : seulement des lectures).
- Tests : `tests/test_immich_curseur_0352.py` (4) ; le faux Immich des tests parle la forme structurée, rend `nextCursor` et répond 400 si on mêle un champ à plat. **Jamais essayé sur la vraie installation** (Immich 3.4.3 réel, ni 4.0).

## 0.35.1 — 17 décembre 2026 (Archives : numéro approuvé dont Gazette n'a plus le séjour)
- **Cas réel** : une La Récidive N° 2 approuvée (séjour du 7 au 8/12, fini) restait dans Livrets. Son séjour n'existait plus dans Gazette : l'ancienne voie de HA l'avait remplacé (même chambre, autre réservation saisie aux mauvaises dates), et Registre l'a ensuite annoncé en `repris`, qui ne crée rien dans Gazette (0.34). Les Archives cherchaient seulement un séjour de Gazette à la même arrivée : le numéro ne pouvait jamais y entrer, et une édition approuvée ne se supprime pas.
- **Règle des Archives** (`_archives`) : si Gazette n'a pas le séjour d'un journal approuvé, elle prend celui de Registre (`_sejour_registre` : identifiant Registre relié au journal, sinon même personne et même arrivée, jamais un séjour annulé ; départ inclus de Registre). Une Récidive sans aucun séjour connu prend la date de son édition. Archivée le lendemain de la fin, comme avant ; jamais un numéro pas approuvé ni un séjour pas fini.
- Rien d'autre ne change : aucun séjour recréé, aucun numéro touché, Registre `repris` reste sans effet de bord.
- Tests : `tests/test_archives_0351.py` (5). **Jamais essayé sur la vraie installation.**

## 0.35.0 — 13 décembre 2026 (contrat 4 : nombres « À traiter » lus par l'Anneau ; maison.py 0.12.0)
- **`GET /api/maison/a-traiter`** (session de l'appli ou `ANNEAU_CLE`, jamais le jeton commun) : une tuile par tuile de l'écran « À traiter », avec le même calcul que l'écran (`_tuiles_a_traiter` relit `a_traiter()`), gardé 60 s. Tuiles publiées (id → libellé) : `fiches` « Invités sans fiche », `dates` « Dates à vérifier », `anniversaires` « Anniversaires proches », `recidives` « Récidives à relire », `eurovisions` « Good Evening Europe! », `eurovision-versions` « Nouvelle version du résultat », `relire` « Livrets à relire », `scandales` « Photos scandale à trouver », `sans-scandale` « Aucune photo scandale », `erreurs` « Préparations en échec ». Libellés génériques, jamais un nom de personne.
- Tout geste d'écriture réussi (POST/PUT/PATCH/DELETE : écran, annonce de Registre ou de HA) fait oublier le calcul gardé (`A_TRAITER.oublier()`, middleware unique) : l'Anneau voit le nouveau nombre à sa lecture suivante.
- Écran « À traiter » : chaque tuile porte son `id` ; `<AllerALaTuile>` défile jusqu'à la tuile ; `#/a-traiter?tuile=<id>` ouvre aussi la liste de cette tuile. Le routeur ignore ce qui suit « ? ».
- Socle : `maison.py` 0.11.1 → 0.12.0 (fonctions ajoutées), `AllerALaTuile.svelte` ajouté. Tests : `tests/test_a_traiter.py` (5), un test d'écran (`test_a_traiter_ouvert_sur_une_tuile_par_l_anneau`). **Jamais essayé sur la vraie installation.**

## 0.34.1 — 12 décembre 2026 (supprimer une édition en double ; Registre `annule` / `test` retire les éditions pas approuvées)
- **Cas réel** : une invitée avait deux « La Récidive N° 3 », l'une approuvée (séjour du 10 au 11/12, rangée dans Paperless), l'autre « à relire » pour un séjour du 7 déc. qui était le même séjour saisi d'abord aux mauvaises dates dans HA. « Séjour annulé » refusait (409, le séjour a commencé) et aucun bouton ne supprimait une édition.
- **Bouton « Supprimer cette édition »** (page de l'édition et ligne de À traiter › « La Récidive : éditions à relire »), `DELETE /api/recidives/{id}` : confirmation explicite (côté serveur `{"confirmation": true}`), copie de la base avant, ligne au journal. Une édition approuvée ne se supprime jamais (409) ; une édition d'essai non plus (409, « Supprimer l'essai »).
- **Case « Retirer aussi le séjour du … »** (`retirer_sejour: true`) quand le séjour ne porte aucune édition approuvée ni Gazette approuvée (le premier séjour d'un invité) : le séjour part même passé (seule exception au 409 « a commencé », seulement par ce chemin), avec le ménage de l'annulation (`_menage_sans_sejour`, tiré de `_apres_annulation`) : une fiche qui garde un journal approuvé n'est jamais supprimée ; envoi à carnet des séjours retirés. Sinon 409 avec la raison. Les numéros à venir de la personne se recalculent (`_rafraichir_numeros`).
- **Via Registre** : une annonce `PUT /registre/sejours/{id}` (repris ou non) qui passe le séjour à `annule`, ou `test` à vrai, supprime les éditions de La Récidive **pas approuvées** de ce séjour (même personne et même arrivée, ou identifiant Registre relié) ; jamais une approuvée, jamais une Gazette ; copie de la base avant, une ligne de journal par édition ; numéros à venir recalculés. **Seule exception** à « aucun effet de bord » pour un séjour repris. Rejouée (version ≤ connue) : sans effet. Un séjour déjà `termine` ne passe jamais à `annule` (règle d'avant). Le ménage d'annulation de 0.22.1 pour les séjours à venir (qui supprime même une édition approuvée) n'est pas changé.
- Tests : `tests/test_registre_0341.py` (7), un test d'écran (`test_supprimer_cette_edition_0341`, non lancé ici : pas de navigateur) ; deux tests de 0.34.0 ajustés. **Jamais essayé sur la vraie installation.**

- Registre 0.7.1 (« N'a pas eu lieu » sur un séjour repris) : un séjour **repris** terminé peut passer à annulé (seule exception à « jamais rouvert ») ; son édition pas approuvée est alors supprimée. Un séjour non repris terminé ne passe jamais à annulé.

## 0.34.0 — 12 décembre 2026 (Registre 0.7 : séjours repris, séjours test, numéro du prochain journal choisi)
- **Contrat Registre 0.7.0 ↔ Gazette 0.34.0** (dossier « Séjours passés » v0.2, validé le 12/12/2026). `GET /health` annonce `"capacites": ["repris", "test"]` : Registre n'envoie une annonce `repris` ou `test` qu'à un abonné qui annonce les deux.
- **`repris: true` : aucun effet de bord.** Ni fiche, ni journal, ni ménage d'annulation, ni changement de `sejours_avant` ou de numérotation, ni séjour de Gazette (le lit repris n'entre pas dans le séjour des autres lits). Gazette range l'identifiant Registre et le relie aux journaux **approuvés** déjà connus : même personne, même arrivée, départ égal à la fin connue de Gazette ou à un jour près (anciens séjours de HA en fin exclusive) ; sans fin connue (séjour absent de Gazette), l'arrivée seule. Rejouée (même id, version ≤ connue) : acceptée sans effet. Le drapeau de la première version est gardé si une version suivante le change (une ligne au journal).
- **`test: true` : le séjour sort du compte du numéro.** Aucun journal ni fiche ni préparation pour lui ; rien n'est supprimé (un numéro de La Récidive déjà fait reste). Les numéros des journaux à venir pas encore approuvés sont recalculés dans les deux sens (`test` repasse à false : il compte de nouveau). Un journal approuvé ne change jamais.
- **Numéro du prochain journal choisi** : `GET` et `PUT /registre/personnes/{personne_id}/prochain` (`personne_id` = identifiant de carnet) ; `{"journal": "gazette"}`, `{"journal": "recidive", "numero": 2..99}`, `{"journal": null}` ; 422 hors bornes. Utilisé à la préparation du prochain journal (premier séjour pas fini dont le journal n'est pas approuvé), gardé jusqu'à la prochaine parution approuvée de la personne, puis retiré : le compte normal repart du numéro paru (colonnes `pivot_du`, `pivot_numero` de la fiche). La correction dans l'édition (2 à 99) ne change pas. Le `PUT` n'écrit jamais l'identifiant carnet sur une fiche (seule une fiche liée par l'identifiant exact reçoit le choix ; sinon il attend dans `prochain_choisi`, sans toucher aux fiches, homonymes compris). `{"journal": "gazette"}` alors que la Gazette de la personne est déjà approuvée : 409, aucun pivot. Une personne que Gazette ne connaît pas : le choix attend, aucune fiche n'est créée.
- **Journaux parus** : `GET /registre/personnes/{personne_id}/journaux` (Gazette et La Récidive approuvées ; `numero` null pour la Gazette ; `sejour_id` = identifiant Registre relié, sinon `""`) et `GET /registre/journaux/{cle}.pdf` (`gazette-<fiche>` ou `recidive-<id>`, mode lecture, seulement approuvé). `GET /registre/sejours/{id}/journal` répond aussi pour un séjour repris (journal approuvé relié, sinon aucun : jamais une Gazette inventée).
- Jeton commun `MAISON_JETON` sur toutes les routes (même garde que 0.33 : jeton vide = 404, jeton faux ou absent = 401, comparaison en temps constant).
- Base : colonnes `registre_sejours.repris/test`, `invites.test`, `livrets.registre_id`, `recidives.registre_id`, `personnes.pivot_du/pivot_numero`, table `prochain_choisi`. Migration automatique, rien à faire.
- Tests : `tests/test_registre_034.py` (16). 302 tests serveur verts (54 tests d'écran ignorés ici, pas de navigateur). **Jamais essayé sur la vraie installation** (voir REPRISE.md).

## 0.33.1 — 12 décembre 2026 (texte d'impression ; adresses inconnues : 404)
- **Réglages** (audit « 20 signes » du 12/12/2026) : « Impression : à venir (temps 3) » devient ce qui marche aujourd'hui (« chaque numéro se télécharge en PDF, à imprimer depuis ton ordinateur »). L'impression directe reste au programme (temps 3), sans promesse à l'écran.
- **Garde du socle 0.12.5** (audit « 20 signes » du 12/12/2026) : `/api/…`, `/ha/…` ou `/externe/…` inconnue répond 404 en JSON « Adresse inconnue. » au lieu de la page d'accueil en 200 (l'écran restait sur « Lecture… »). Test `tests/test_adresses_inconnues.py`. **Jamais essayé sur la vraie installation.**

## 0.33.0 — 11 décembre 2026 (les séjours viennent de Registre)
- **Choix de Julien du 11/12/2026 : bascule directe.** Les séjours arrivent de Registre : `PUT /registre/sejours/{id}` (jeton commun `MAISON_JETON`), un séjour = un lit (chambre, arrivée, départ, état, invités avec leur identifiant carnet), réponse `{"version_recue"}`. Une version déjà reçue ne change rien ; un séjour annulé ou terminé ne se rouvre jamais.
- **Une Gazette par personne, comme avant** : les lits d'une même chambre et d'une même arrivée forment un séjour de Gazette ; chaque invité garde sa Gazette (premier séjour) ou son numéro de La Récidive (séjours suivants).
- **Annulation explicite** : plus aucune déduction pour les séjours de Registre ; un lit annulé quitte le séjour, le séjour vide quitte Gazette, avec les règles d'avant (La Récidive supprimée, fiche sans autre séjour supprimée, numéro qui suit un séjour déplacé). Un séjour posé par HA avant la bascule n'est jamais retiré par déduction.
- Fiche retrouvée par l'identifiant de carnet avant le nom.
- **Pour Registre** : `GET /registre/sejours/{id}/journal` (état du journal de chaque invité, PDF approuvé ou non) et `GET /registre/sejours/{id}/journal/{rang}.pdf` (PDF en mode lecture, seulement s'il est approuvé), relayés aux hôtes.
- **`/ha/sejour` fermée en service** (410) ; `GAZETTE_PORTE_HA_SEJOURS=oui` la rouvre pour revenir en arrière. **Tant que Registre n'est pas en service, Gazette ne reçoit plus aucun séjour** (accepté par Julien).
- Connexion : fiche « Registre ». 288 tests serveur et 54 tests d'écran verts. **Jamais essayé sur la vraie installation.**

## 0.32.3 — 2 décembre 2026 (Good Evening Europe! : « En tête » aligné sur les n° 1)
- **Demandé le 02/12/2026** (Julien) : le tableau prend la grille des deux podiums — **Chez nous** sous le n° 1 de gauche, **En Europe** sous le n° 1 de droite ; « Jury » et « Public » restent à gauche.
- Le bloc redevient une grille (`div.votes`, une rangée par ligne). Test `test_en_tete_en_tableau_0321` mis à jour. 272 tests serveur verts. **Jamais essayé sur la vraie installation.**

## 0.32.2 — 2 décembre 2026 (Good Evening Europe! : « En tête » dans le sens des podiums)
- **Demandé le 02/12/2026** (Julien) : le tableau suit les deux podiums — colonnes **Chez nous** (en rose) et **En Europe**, lignes **Jury** et **Public**. Sans jury, seule la ligne Public reste.
- Test `test_en_tete_en_tableau_0321` mis à jour. 272 tests serveur verts. **Jamais essayé sur la vraie installation.**

## 0.32.1 — 2 décembre 2026 (Good Evening Europe! : « En tête » en tableau)
- **Demandé le 02/12/2026** (Julien, capture de la page 2) : le bloc « En tête » sous les podiums se lisait mal — « Public » tombait sous le podium de droite.
- Page 2 : **vrai tableau** — en-têtes **En tête · Jury · Public**, lignes **Chez nous** et **En Europe**, trait sous l'en-tête et entre les lignes. Sans jury, seule la colonne Public reste (inchangé).
- Tests : `test_eurovision.py::test_en_tete_en_tableau_0321`. **Jamais essayé sur la vraie installation** (les numéros déjà préparés se refont à la relecture).

## 0.32.0 — 29 novembre 2026 (Paperless : numéros disparus vus et renvoyés)
- **Constaté le 29/11/2026** (Julien, capture des Réglages) : après une corbeille vidée dans Paperless, tous les numéros restaient « rangé · n° … ».
- Réglages › Paperless : **« Vérifier dans Paperless »** (chaque numéro rangé cherché par son numéro de document ; lecture seule). Les disparus sont marqués « disparu de Paperless » (pastille rouge, aussi dans Archives), sans bouton « Renvoyer ».
- **« Renvoyer N numéro(s) »** (deux touchers) : seul le **numéro d'origine sans aucune copie vivante** repart, même titre — un document au même titre posé à la main est retrouvé et relié, sans double. Un **renvoi disparu** (souvent un double effacé exprès) et un original dont un renvoi est encore là sont **retirés de la liste**, jamais renvoyés. Rien d'automatique (choix de Julien du 29/11/2026).
- Routes `POST /api/paperless/verifier`, `POST /api/paperless/disparus/renvoyer` ; `GET /api/paperless` : `disparu`, `a_renvoyer` ; `_etats_paperless` connaît « disparu ».
- `app/paperless.py` = copie signée du socle 0.12.4.
- Tests : `tests/test_disparus_032.py` (5). 271 tests serveur verts. **Jamais essayé sur la vraie installation.**

## 0.31.7 — 29 novembre 2026 (titres Paperless courts : l'export de la nuit ne bloque plus)
- **Constaté le 29/11/2026** (Julien, résultat de la tâche d'export) : l'export de la nuit de Paperless s'arrêtait depuis le 28/11 sur `OSError: [Errno 36] File name too long` — vignette du numéro Eurovision renvoyé, 152 octets, alors que le dossier partagé chiffré du Synology (Contacts) limite un nom à ~143 octets.
- **Titres bornés à 100 octets UTF-8** (`TITRE_PAPERLESS_OCTETS`, `borner_titre`) pour la Gazette, La Récidive et Good Evening Europe! : la base est coupée au mot avec « … » ; le suffixe d'un renvoi « (renvoi du JJ/MM/AAAA) » (ou la clé en cas d'homonyme) est toujours gardé entier, il rend le titre unique — le client Paperless du socle retrouve un document par son titre.
- **Good Evening Europe!** : le numéro (« 2026 · Eurovision · Finale ») ne redit plus le nom de la soirée ; gardé seulement pour une soirée sans nom.
- Les numéros déjà rangés gardent leur titre (le compte « gazette » n'a pas le droit de modifier un document) : à raccourcir à la main dans Paperless si besoin.
- Tests : `tests/test_titres_paperless_0317.py` (6). 266 tests serveur verts. **Jamais essayé sur la vraie installation.**

## 0.31.6 — 28 novembre 2026 (plus d'erreur avalée, client Paperless du socle 0.12.3)
- **Plus d'erreur avalée en silence** (revue du 28/11/2026) : albums et membres d'albums d'Immich illisibles, note d'erreur de préparation impossible → une ligne de journal ; le comportement ne change pas.
- `app/paperless.py` du socle 0.12.3 (signé) : rappels en échec journalisés ; `modifier` et `completer` disponibles (inutilisés ici). `tests/faux_paperless.py` du socle.
- 260 tests serveur verts. **Jamais essayé sur la vraie installation.**

## 0.31.5 — 28 novembre 2026 (sujets interdits : plus de passage en silence quand carnet ou Immich ne répondent pas)
- **Relevé par la revue du 28/11/2026** : le filtre des sujets interdits (0.23) laissait passer sans rien dire quand carnet était injoignable sans fiche gardée, quand la liste de carnet manquait (personne, autres invités et proches des photos introuvables), ou quand Immich n'avait pas dit qui était sur une photo (erreur avalée).
- **Choix de Julien (28/11/2026)**, contrôle pour tous (la personne, les autres invités du séjour, les proches vus sur les photos) :
  - sujets interdits illisibles côté carnet : les propositions sont rendues, avec un **avertissement** — en-tête `X-Gazette-Filtre-Incomplet` sur la réponse, bandeau orange « Filtre des sujets interdits incomplet » à l'écran (`lib/avertissement.svelte.js`, relevé par `lib/api.js` pour toutes les routes, affiché par `App.svelte`, « fermer ») ;
  - photo dont Immich n'a pas dit qui elle montre : le contexte est marqué `incomplet` (`Immich.contexte`), Immich est **relu** au moment de générer ; toujours muet → **refus 503** avec le remède (réessayer, clé `person.read`, retirer la photo). Une photo retirée du numéro ne bloque pas ;
  - aucun avertissement quand carnet n'est pas réglé ou ne connaît pas la personne (404) : il n'y a rien à lire.
- Code : `main._manque`, `_MANQUES` (liste posée par la garde, une par demande), `_liste_carnet_absente`, `_relire_contexte` ; `_interdits_de(p)` passe par `_interdits_carnet` (401 et 503 → avertissement) ; `immich.py` journalise l'échec au lieu de l'avaler.
- Tests : `tests/test_filtre_0315.py` (7), test d'écran `test_bandeau_filtre_incomplet_0315` (PC et iPhone) ; faux Immich de `test_recidive.py` complété (`/assets/{id}`, `/albums?assetId=`, comme le vrai) ; `test_contexte_d_une_photo` attend le marqueur `incomplet`. 260 tests serveur et 54 tests d'écran passent.
- Correctif (gel par appli : les essais ❗ de Gazette restent ouverts). **Jamais essayé sur la vraie installation.**

## 0.31.4 — 27 novembre 2026 (séjour annulé : la fiche part, plus de livret figé)

- **Constaté le 27/11/2026** (Julien, captures) : deux fiches de séjours annulés restaient dans Livrets, « à préparer » ; les ouvrir laissait l'écran sur « Lecture… » (erreur de page : livret vide, `contenu.une` absent).
- **Séjour annulé** (par Home Assistant ou au bouton « Séjour annulé ») : si l'invité n'a plus aucun séjour, **sa fiche et sa Gazette pas approuvée sont supprimées** (choix de Julien ; avant, la Gazette repartait à zéro et la fiche restait). Gardée : Gazette approuvée, numéro de La Récidive restant, séjours d'avant Gazette. **Un séjour raccourci** (même date d'arrivée) ne touche à rien. Copie de la base avant, comme avant.
- **Au démarrage**, les fiches laissées par l'ancienne règle (livret vide, aucun séjour, ligne « Gazette remise à zéro » au journal) sont supprimées (copie « avant-menage-fiches »). Une fiche créée à la main sans séjour reste.
- **Livret pas préparé** : plus d'écran figé ; « Cette Gazette n'est pas préparée », avec « Préparer la Gazette » et « Supprimer la fiche ».
- Tests : `test_annulation.py` (fiche supprimée, habitué gardé, séjour raccourci, ménage au démarrage), `test_sejours_024.py`, `test_ecran.py::test_livret_pas_prepare_sans_ecran_fige`. Jamais essayé sur la vraie installation.

## 0.31.3 — 27 novembre 2026 (Paperless : un renvoi attend 2 minutes)

- **Constaté le 27/11/2026** (Julien, essai de « Annuler ») : « Trop tard : cet envoi est déjà parti vers Paperless ». Un envoi partait quelques secondes après la mise en file et la liste des Réglages ne se relisait pas : le bouton « Annuler » était presque toujours périmé.
- **Un renvoi attend 2 minutes** avant de partir (`DELAI_RENVOI_S`) : la ligne affiche « en file · part dans 1 min 40 », « Annuler » le retire pendant ce temps ; un tour est relancé juste après le délai. Les numéros approuvés partent toujours tout de suite.
- **La liste Paperless des Réglages se relit seule** toutes les 5 s tant qu'un envoi est en file ou en recherche.
- Test `test_renvoi_attend_deux_minutes_et_s_annule`. Jamais essayé sur la vraie installation.

## 0.31.2 — 27 novembre 2026 (Paperless : annuler un envoi, renvoi confirmé)

- **Constaté le 27/11/2026** (Réglages › Paperless, capture de Julien) : plusieurs « Renvoyer » touchés, dont deux fois de suite sur le même numéro, ont mis cinq renvois en file (et un sixième déjà rangé) : autant de doubles dans Paperless.
- **« Annuler »** sur un envoi encore « en file » : il sort de la file, rien n'est créé dans Paperless (`POST /api/paperless/{clé}/annuler` ; refusé s'il est déjà parti). Les envois annulés ne sont plus listés.
- **« Renvoyer » se confirme** (deuxième toucher : « Créer un second document ? ») et un seul geste à la fois ; le serveur refuse un deuxième renvoi du même numéro tant que le premier est en file.
- Texte de Réglages : les numéros déjà rangés reçoivent l'étiquette du journal sans être renvoyés.
- Test `test_annuler_un_envoi_en_file_et_un_seul_renvoi`. Jamais essayé sur la vraie installation.

## 0.31.1 — 27 novembre 2026 (Paperless : étiquette du journal)

- **Une étiquette par journal dans Paperless** (demande de Julien, 27/11/2026, essai GAZ-02) : « Gazette », « La Récidive » ou « Eurovision », en plus de l'étiquette de la personne ou de la soirée.
- **Numéros déjà rangés** : ils reçoivent l'étiquette de leur journal une fois, au prochain tour de la file (édition groupée de Paperless, `add_tag` ; faits notés dans `paperless-etiquetes.json`). Paperless muet : au tour suivant.
- Tests : `test_etiquette_du_journal_posee_aux_numeros_deja_ranges`. Jamais essayé sur la vraie installation (forme de `bulk_edit` d'après l'API de Paperless 10, pas relevée par la sonde du 21/11).

## 0.31.0 — 27 novembre 2026 (« Du nouveau dans les souvenirs » dans La Récidive)

- **Page 3 de La Récidive** : rubrique « Du nouveau dans les souvenirs de <prénom> » (demande de Julien, 27/11/2026, « Quoi de neuf » de Sillage). À la préparation de l'édition, Gazette lit dans **Sillage ≥ 0.26** les nouveautés du sillage de la personne depuis la **fin de son séjour précédent** (`GET /externe/nouveautes`, jeton commun, contrat 1) : 4 lignes au plus (« Nouvelle affaire : Vacances au lac, 2026 (9 photos). », « 12 nouvelles pièces au dossier « Mariage de Paul, 1987 ». Ressorties des archives. »), puis « Et n autres clichés versés au dossier. ». Gardé dans l'édition (colonne `souvenirs` de `recidives`).
- Sillage muet, pas réglé ou rien de neuf : pas de rubrique, rien ne bloque. La Gazette du premier séjour ne change pas.
- `app/sillage.py` : `Sillage.nouveautes(immich_id, depuis)`, `SOUVENIRS_MAX` ; `main._preparer_recidive` ; `rendu_recidive._souvenirs`. Tests : `tests/test_souvenirs_031.py` (3, dont la page 3 qui tient avec 4 rumeurs). Jamais essayé sur la vraie installation.

## 0.30.2 — 23 novembre 2026 (listes déroulantes lisibles en sombre)

- **Listes déroulantes illisibles sur PC** (constaté par Julien dans Dîme, 23/11/2026) : la liste ouverte d'un `<select>` gardait un fond blanc tout en reprenant le texte crème de l'appli. `frontend/src/app.css` reprend le bloc du socle 0.12.2 (« Listes déroulantes (socle 0.12.2) ») : choix aux couleurs des menus, titres de groupe en gras, choix désactivés en gris.
- Jamais essayé sur la vraie installation.

## 0.30.1 — 22 novembre 2026 (barre d'onglets collée en bas)
- **iPhone : barre d'onglets collée au bord bas**, sur toute la largeur, au lieu de la pilule flottante (demande de Julien, 22/11/2026, pour toutes les applis maison ; socle 0.12.1). Le rail des PC ne change pas.
- **Jamais essayé sur la vraie installation.**

## 0.30.0 — 21 novembre 2026 (rangement dans Paperless)
- Chaque numéro **approuvé** (Gazette, La Récidive, Good Evening Europe!) est rangé dans **Paperless** avec le compte « gazette » : PDF de **lecture** (pas l'imposition), type « Journal maison », étiquette de la personne (« Prénom NOM », avec l'année de naissance si carnet a un homonyme) ou de la soirée (« Eurovision — <soirée> »), date = début du séjour ou date de la soirée. Titres uniques : « Gazette — Prénom NOM — JJ/MM/AAAA », « La Récidive n° N — Prénom NOM — séjour du JJ/MM/AAAA », « Good Evening Europe! — N° — soirée — JJ/MM/AAAA ».
- Client commun du socle 0.12.0 (`app/paperless.py`) : file locale `paperless-envois.json` (aucun PDF gardé : refait au moment de l'envoi), **un envoi à la fois**, document **retrouvé par son titre**, **jamais de renvoi** automatique (Paperless 3 accepte les doublons). Un numéro réapprouvé ne repart pas ; « Renvoyer » (Réglages) envoie un nouveau document titré « (renvoi du JJ/MM/AAAA) ». Les essais (Simuler) ne partent jamais. Lecture seule : rien ne part.
- **Réglages › Paperless** : état, « Envoyer les numéros déjà approuvés » (une fois, un par un), derniers envois avec leur état, « Chercher à nouveau » pour un envoi « à vérifier », « Renvoyer ».
- **Archives** : pastille « Rangé dans Paperless » / « En file » / « à vérifier » / « Pas dans Paperless » sur chaque numéro (quand Paperless est relié).
- **Connexion** : fiche « Paperless » (lit une page, montre les envois en attente) ; derniere écriture = dernier rangement.
- Tour de la file : à chaque approbation, puis toutes les 10 minutes avec les envois vers carnet.
- Nouvelles variables de stack : `GAZETTE_PAPERLESS_URL` (défaut `http://paperless:8000`), `GAZETTE_PAPERLESS_JETON` (compte « gazette » ; vide : rien n'est rangé).
- Démo : Paperless simulé (faux Paperless du socle). Tests : `tests/test_paperless_030.py`, test d'écran de la section.
- **Jamais essayé sur la vraie installation** (le client, lui, suit la sonde faite sur la vraie : droits, titres, doublons).

## 0.29.1 — 20 novembre 2026 (socle 0.11.1)
- Copies communes du socle 0.11.1 : sur une fiche « Connexion », le titre devient « Pour le relier » quand le réglage se fait dans Réglages de l'appli (et non dans la stack).
- **Jamais essayé sur la vraie installation.**

## 0.29.0 — 20 novembre 2026 (fiches « Connexion » communes, contrat 3)
- **Écran Connexion commun** (chantier « fiches Connexion », dossier et conseil du 20/11/2026) : `app/maison.py` passe au socle 0.11.0 (contrat 3) et l'écran devient celui du socle (`frontend/src/lib/services/Services.svelte` et `FicheService.svelte`, copies signées, jamais retouchées). Plus de 3 services : des tuiles à voyant (deux colonnes sur téléphone), la fiche s'ouvre au toucher avec son état en mots, **Ce qui est lu**, **Ce qui est écrit**, « Pour le relier, dans la stack » et son propre **Vérifier**, qui ne teste que ce service. L'ancien `pages/Services.svelte` est retiré.
- **10 fiches** : Wikipédia FR, Wikipédia EN, Wikidata, Larousse, Home Assistant, carnet, Immich, IA du PC, Douze points, et **Sillage** (ajouté : la fiche complète lit ses étapes depuis la 0.23, flux « Sillage → Gazette » du coffre, mais l'ancien écran ne le montrait pas). Textes « Lit » repris mot pour mot de l'ancien écran.
- **carnet, « Ce qui est écrit »** : l'ancien écran disait « rien », c'était faux depuis la 0.10 ; la fiche reprend le flux « Gazette → carnet » du coffre (séjours, Gazettes et Récidives approuvées, photos « scandale », « Pour les journaux », pépites). Elle montre aussi la date de la dernière écriture réussie de la file d'envoi (séjours, parutions, photos « scandale »).
- **Essais légers** : les sources web refont la lecture courte de l'ancienne vérification (une page, sans rien garder, 6 s au plus) ; carnet relit sa liste ; Immich cherche le tag « scandale » ; l'IA lit la liste des modèles (jamais de réveil du PC) ; Douze points relit la liste des soirées ; Sillage lit son `/health`. Home Assistant n'est jamais appelé : la fiche dit le dernier séjour reçu (et le note dès que HA annonce un séjour).
- **Guides** : la fiche « IA du PC » porte le guide complet d'`ollama.guide` tel quel (réglages lus avec le second modèle, Allumer normalement, En cas de problème avec les commandes PowerShell, Installation une seule fois), plus la ligne « PowerShell » et la note de la stack que l'ancien écran écrivait lui-même, et la dernière erreur en tête des réglages. Ce que l'ancien écran montrait en plus va dans les réglages du guide de la fiche : pages gardées et dernière lecture (Wikipédia FR, Wikidata, Larousse), Larousse allumé ou coupé, porte `/ha/sejour`, dernier séjour reçu et dernier appel de HA, contacts lus et envois en attente (carnet), adresse, édition spéciale allumée ou éteinte, soirées et numéros (Douze points), dernière erreur de chaque service.
- « Connexion › Vérifier les sources » devient « Connexion › IA du PC › Vérifier » dans les textes de l'IA. Le **rendu PDF** (Chromium et polices du conteneur) n'est pas un service extérieur : il passe dans **Réglages › Rendu PDF** (polices présentes ou absentes).
- **Ancienne route** : `GET /api/connexion/etat` et `POST /api/connexion/verifier` (« Vérifier les sources ») ne servent plus à l'écran ; gardées une version, **à retirer à la version suivante**.
- Clé de l'Anneau : `ANNEAU_CLE` (docker-compose.yml, .env.example) ouvre seulement `/api/maison/services` ; vide = l'Anneau ne lit pas les fiches.
- Tests : `tests/test_fiches_connexion.py` (forme du contrat 3, accès session ou `ANNEAU_CLE`, pas relié sans essai, copies signées, états de départ, lecture coupée et pages gardées, dernier appel de HA, guide complet de l'IA, rendu dans Réglages) ; `test_maison` (contrat 3), `test_sante_taches` (socle 0.11.0), test d'écran de l'IA du PC adapté à la fiche commune. 234 tests et 48 tests d'écran.
- **Jamais essayé sur la vraie installation.**

## 0.28.0 — 20 novembre 2026 (« Good Evening Europe! », l'édition spéciale Eurovision)
- **Troisième journal** (dossier et conseil du 20/11/2026, arbitrage de Julien) : un livret A5 de 4 pages par soirée clôturée dans **Douze points** (≥ 1.9), le même pour tous, même feuille et même imposition que la Gazette et La Récidive (A4 paysage, recto-verso bord court ; PDF lecture pour les absents). Style « Paillettes » des maquettes (bleu nuit et rose). Titre réglable (défaut « Good Evening Europe! ») et interrupteur du type dans Réglages › Le journal.
- **Lecture de Douze points** (`GAZETTE_DOUZE_POINTS_URL`, défaut `http://douze-points:8088`, jeton commun `MAISON_JETON`) : la liste des soirées clôturées est relue à l'ouverture d'« À traiter » et toutes les 10 minutes. Une soirée nouvelle → un numéro à relire ; une reclôture d'un numéro pas encore approuvé → le brouillon prend la nouvelle version ; d'un numéro paru → tuile « Nouvelle version du résultat » (refaire le numéro ou le garder ; jamais changé tout seul). Le magazine d'une demi-finale n'est pas refait après la finale. Contrat versionné : `docs/journal-exemple.json` (finale) et `docs/journal-exemple-demi.json` (demi-finale), recopiés de Douze points 1.9.0.
- **Finale** : une (photo apéro, sinon poster, sinon logo ; logo en pastille ; l'invité le plus proche du vrai avec sa photo de duo), podium de la maison face au vrai podium (et le vote jury / public si les deux jurys existent), 3 mieux devinés et 3 plus ratés, haut du palmarès (l'invité en une retiré), 2 ou 3 commentaires tirés au hasard (sans IA, sans mention), jumeaux de vote (grille selon le nombre de duos, repli en vignettes), bannière (bandeau bleu nuit si absente) et colophon.
- **Demi-finale** (livret « qualifiés ») : une avec l'invité au meilleur flair, nos 10 contre les 10 qualifiés (« Pas vu venir »), on les pleure, on les déteste, le flair des invités, coup de cœur et nul point de la maison, commentaires, jumeaux, « Rendez-vous samedi » et la phrase sur le classement exact qui arrivera dans la fiche PDF de Douze points.
- **Relecture** élément par élément (N°, images gardées ou retirées, photo de chaque duo, chaque commentaire : Changer = nouveau tirage, Refuser), approbation refusée si une page déborde, Archives, essai par Réglages › Simuler (jamais compté). Photos des duos et apéro lues dans Immich (clé `GAZETTE_IMMICH_CLE`, lecture seule).
- **À l'approbation** : la parution est notée sur la fiche carnet (« Journaux parus ») de chaque invité qui a un identifiant de carnet, par la file d'envoi existante (clé `eurovision-<soirée>`).
- Connexion : tuile « Douze points ». Jamais essayé sur la vraie installation (aucune soirée réelle clôturée, Douze points 1.9 pas encore installé sur le NAS).

## 0.27.0 — 19 novembre 2026 (envois vers carnet 3.1, photos scandale, identifiants de la carte de réservation)
- **Séjours envoyés à carnet** (décision de Julien du 19/11/2026, dossier « coffre Contacts » v2) : à chaque annonce de Home Assistant, chaque séjour part à l'adresse commune de carnet 3.1 (`PUT /evenements/gazette/sejour-<date>-<chambre>`), avec ses invités (identifiant de carnet, personne d'Immich, nom) ; un séjour annulé est retiré (`DELETE`). carnet range le séjour dans la fiche et le coffre Contacts ; une personne qu'il ne reconnaît pas va dans son À traiter.
- **Identifiants reçus de la carte de réservation** (carte 2.4) : `/ha/sejour` accepte `personnes: [{nom, personne_id, immich_id}]` ; la fiche de Gazette garde l'identifiant de carnet (`carnet_personne_id`), qui passe avant le nom pour retrouver la personne dans carnet.
- **Gazettes et Récidives** : à l'approbation d'une Gazette, le numéro part dans « Journaux parus » de carnet comme La Récidive ; les deux portent le lien de leur page dans Gazette.
- **Photos « scandale »** : toutes les 6 heures, Gazette compte les photos taguées « scandale » dans Immich pour chaque fiche liée et envoie le compte à carnet (`/compteurs/gazette/photos_scandale`), affiché sur la fiche de carnet (tuile Gazette). Une personne **sans aucune photo scandale** arrive dans **À traiter › Aucune photo « scandale »** (Ignorer possible).
- **Remarques de l'Eurovision dans les brèves** (demande de Julien du 19/11/2026) : la fiche lue dans carnet porte les remarques laissées par la personne aux soirées de Douze points (pays, points donnés de 12 à 0, note sur 20, commentaire) ; pour les rumeurs, le courrier, le droit de réponse et la une, l'IA reçoit les trois plus sévères avec une idée de brève (« l'émissaire de Suède demande l'expulsion de Camille de son pays à cause de sa note »). Les sujets interdits filtrent toujours les propositions.
- **File de nouvel essai** : un envoi raté (carnet arrêté, trop ancien) est gardé et réessayé toutes les 10 minutes ; Réglages › Envois vers carnet montre les envois en attente et « Tout envoyer à carnet » reprend tout l'historique. Rien ne part en lecture seule.

## 0.26.0 — 18 novembre 2026 (courrier des lecteurs dans la banque, plus de chats)
- **Courrier des lecteurs dans la banque d'inspiration** (demande de Julien du 18/11) : section « # COURRIER » (aussi « Courrier des lecteurs », « Lettres »), une lettre par ligne au format « lettre ::: signature ::: réponse » (réponse facultative) ; lettre ≤ 400 signes avec {prenom}, signature ≤ 60, réponse ≤ 200. Bouton « Banque » à côté de « 4 lettres » dans La Récidive (4 lettres, jamais déjà parues) ; l'IA reçoit des lettres de la banque comme exemples, au format à étiquettes qu'elle doit rendre. Réglages : 5 compteurs.
- **Plus aucun chat** (demande de Julien) : les chats deviennent des chiens dans la banque fabriquée par Claude, l'exemple du courrier donné à l'IA, l'exemple de la fiche complète et le prompt ChatGPT/Gemini.
- Banque de Claude : 1000 lettres ajoutées (`tools/banque_gen.py`, `banque/gazette-banque-claude.txt`, 5000 textes) ; prompt ChatGPT/Gemini avec la 5e sorte.
- Tests : 245. Jamais essayé sur la vraie installation.

## 0.25.1 — 18 novembre 2026 (import de la banque plus tolérant)
- Vu sur deux fichiers de ChatGPT et Gemini envoyés par Julien le 18/11 (aucun texte lu) :
  - section écrite **sans « # »** (« RUMEURS », « **Titres :** ») : reconnue ;
  - textes **sans tiret**, séparés de lignes vides : sous une section, chaque ligne non vide compte ; les phrases de l'IA autour (« Voici la suite : », « Souhaitez-vous… ? ») sont ignorées ;
  - **balise {prenom} perdue** par l'IA (« Selon le facteur,  aurait… ») : remise à la place du double espace ; une rumeur ou un titre sans {prenom} est désormais écarté (« sans {prenom} »).
- **Élision devant le prénom** : « qu'{prenom} » ou « que {prenom} » donne « que Paul » ou « qu'Aurore » ; pareil pour « de / d' ».
- Résultat sur les deux fichiers : 100 et 103 rumeurs lues. Tests : 245. Jamais essayé sur la vraie installation.

## 0.25.0 — 18 novembre 2026 (bouton IA qui lance tout, mot des hôtes jamais répété, banque d'inspiration)
- **Bouton « IA » de La Récidive** (demande de Julien du 18/11) : il lance désormais toutes les demandes possibles : gros titre, légende de chaque photo décrite ou connue d'Immich, rumeurs, courrier des lecteurs, horoscope (si le signe est connu) et droit de réponse, **même déjà remplis** (ce ne sont que des propositions). Tous les blocs s'ouvrent (« Montrer aussi les validés »). Une demande sans résultat n'arrête plus la série ; seul un PC injoignable l'arrête. Le message final compte les photos sans description ni personne connue.
- **Mot des hôtes jamais deux fois pour la même personne** : Gazette garde les mots parus (Gazette approuvée, Récidives approuvées). L'approbation refuse un mot déjà paru (proche à 82 %) en disant où (« La Récidive N° 2 ») ; l'éditeur prévient dès la saisie. Quand le droit de réponse par défaut a déjà paru, l'édition reçoit à l'ouverture un mot de la banque jamais paru (gardé). L'IA reçoit les mots parus pour ne pas les reprendre.
- **Banque d'inspiration** (Réglages) : rumeurs, horoscopes, mots des hôtes et titres scandale importés d'un fichier texte (sections « # RUMEURS », « # HOROSCOPES », « # MOTS », « # TITRES », une ligne « - texte » par élément ; balises {prenom}, {salut}, {chez}, {il}, {e}). Doublons ignorés (réimport sans risque), textes trop longs ou à balise inconnue écartés avec la raison ; export au même format ; vider par sorte. Elle sert deux fois :
  - bouton **« Banque »** à côté de chaque bouton IA (gros titre, légendes, rumeurs, horoscope, droit de réponse de La Récidive ; mot des hôtes de la Gazette) : propositions toutes prêtes, même sans le PC, jamais déjà parues pour la personne, sans sujet interdit, les moins servies d'abord ; un texte avec {il} ou {e} n'est pas proposé si le genre est inconnu ;
  - l'**IA du PC** reçoit 5 textes de la banque comme exemples de ton (« n'en recopie aucun ») pour les titres, rumeurs, horoscopes et mots.
- Fichier de départ fait par Claude : `banque/gazette-banque-claude.txt` (1000 de chaque sorte, fabriqué par `tools/banque_gen.py`) ; prompt pour en faire d'autres avec ChatGPT ou Gemini : `banque/prompt-chatgpt-gemini.md`.
- API : `GET/DELETE /api/banque`, `POST /api/banque/import`, `GET /api/banque/export`, `POST /api/recidives/{rid}/banque`, `POST /api/livrets/{pid}/banque`. Base : table `banque`.
- Tests : 242 (`tests/test_banque_025.py`, écran `test_banque_d_inspiration`). Jamais essayé sur la vraie installation.

## 0.24.2 — 18 novembre 2026 (courrier des lecteurs, légendes avec les complices, albums toujours affichés)
- **Courrier des lecteurs : « rien d'utilisable »** (vu chez Julien le 18/11 sur la Récidive d'Aurore). Le modèle écrivait des lettres plus longues que la place (400 signes) et elles étaient toutes écartées ; avec un genre inconnu, « il faut », « il y a » faisaient aussi écarter une lettre. Désormais une lettre (et sa réponse) trop longue est ramenée à ses premières phrases entières, la signature est coupée au mot, et le « il » impersonnel ne compte plus. Si tout est encore écarté, le message dit pourquoi (« Écartées : 3 trop longue, 1 genre inconnu… »). Même règle du « il » pour les titres.
- **Modèle par défaut : mistral-nemo** (au lieu de qwen2.5:7b) quand `GAZETTE_OLLAMA_MODELE` est vide : l'écran affichait « Modèle : qwen2.5:7b », la variable n'arrivait plus au conteneur.
- **Légende de gabarit avec les personnes de la photo** (demande de Julien du 18/11) : « Cliché du 28 juin 2007, avec Bastien, Clémence et Rosalie, ressorti pour l'occasion. » (personnes reconnues par Immich sur la photo elle-même, sans l'invité ; au-delà de trois : « … et leurs complices »). Une légende retouchée n'est jamais remplacée. Pour l'IA, les personnes de la photo sont distinguées de celles de l'album, et au moins trois propositions sur cinq mettent l'invité en scène avec l'une d'elles, en la nommant.
- **Album toujours affiché** (« Immich · Album : … ») : tous les albums de la photo, même ceux qui ne disent rien à l'IA (« 2008 », « Divers ») ; l'IA ne reçoit toujours que les albums parlants. Valable aussi pour la photo de la Gazette.
- Contexte Immich lu avant la 0.24.2 : relu une fois à l'ouverture d'une édition pas approuvée (et à la préparation), la légende de gabarit est alors complétée.
- `immich.contexte` rend aussi `tous` (albums) et `sur_photo` (prénoms) ; `recidive.legende(photo, avec_gens)`, `recidive.est_gabarit`, `recidive.complices` ; `ollama.genre_devine`, `ollama.phrases_qui_tiennent`, `lettres(…, ecarts)`.
- Tests : 230. Jamais essayé sur la vraie installation.

## 0.24.1 — 18 novembre 2026 (séjour annulé le jour de l'arrivée)
- **Séjour annulé qui arrivait aujourd'hui** (signalé par Julien le 18/11 : séjour de la chambre Ado du 18 au 19, annulé, toujours affiché). La 0.24.0 ne regardait que les séjours commençant demain ou plus tard. Le jour d'arrivée compte désormais comme « pas commencé » (un séjour qui finit le jour même excepté) : chambre annoncée libre, séjour plus tardif annoncé ou bouton « Séjour annulé » le retirent, avec le ménage habituel des journaux. Le bouton s'affiche donc jusqu'au jour d'arrivée compris.
- Tests : 226. Jamais essayé sur la vraie installation.

## 0.24.0 — 18 novembre 2026 (séjour annulé encore proposé ; plus de « Nouvelle fiche » ; simuler depuis carnet)
- **Séjour annulé encore proposé** (signalé par Julien le 18/11 : un séjour annulé avant la mise à jour restait dans « Séjours à venir »). Cause : Home Assistant n'annonce que le **prochain** séjour de chaque chambre ; quand une réservation était annulée puis la chambre réservée plus tard, Gazette recevait le nouveau séjour, mais gardait l'ancien (il ne chevauchait pas). Désormais, à chaque annonce, un séjour **pas encore commencé** de la même chambre qui arrivait **avant** le séjour annoncé est retiré, avec le ménage de la 0.22.1 (Récidive supprimée même approuvée, Gazette remise à zéro si l'invité n'a plus de séjour, fiche gardée, copie de la base avant). Un séjour plus tardif reste (une réservation plus proche a pu s'intercaler). Home Assistant rappelle Gazette à 09:05, 18:00 et au démarrage : le séjour fantôme part au prochain appel.
- **Bouton « Séjour annulé »** sur chaque séjour pas encore commencé de Livrets (avec confirmation) : même ménage, pour un cas que Home Assistant ne couvre pas. Si la réservation existe encore dans Home Assistant, elle revient à son prochain appel. API `DELETE /api/sejours/{id}` (409 pour un séjour commencé).
- **Ménage au démarrage** : les numéros de La Récidive d'un séjour à venir que plus aucun séjour ne porte (séjour retiré avant la 0.22.1, qui ne nettoyait pas les journaux) sont supprimés, notés au journal, copie de la base avant (`/data/sauvegardes/gazette-…-avant-menage.db`). Les Gazettes ne sont pas touchées par ce ménage. Jamais un essai.
- **Plus de « Nouvelle fiche »** dans Livrets (demande de Julien : les noms viennent de carnet). Les fiches se créent d'après carnet à l'annonce de Home Assistant, ou depuis À traiter (invité que carnet ne reconnaît pas tout seul, saisie assistée par carnet) : ce chemin reste.
- **Simuler un journal depuis carnet** (Réglages) : la personne se choisit dans les contacts de carnet (recherche par nom). Sa fiche de Gazette sert si elle existe ; sinon une fiche d'essai est faite d'après carnet (nom, prénom, date de naissance), jamais reliée à Home Assistant, et part avec l'essai. La Gazette d'essai demande une date de naissance complète dans carnet (sinon message) ; La Récidive d'essai s'en passe (signe de l'horoscope vide). Sans carnet réglé : choix parmi les fiches, comme avant.
- API : `POST /api/essais` accepte `{carnet_id, journal}` (l'ancienne forme `{personne_id, journal}` reste) ; `/api/carnet/suggestions` rend `carnet_id`. Base : `essai_de` = -1 (Gazette d'essai sans vraie fiche) ou -2 (fiche qui porte une Récidive d'essai).
- Tests : `tests/test_sejours_024.py` (17) ; écrans : `test_livrets_sans_nouvelle_fiche_avec_sejour_annule`, simulation par carnet. 224 tests.
- Jamais essayé sur la vraie installation.

## 0.23.1 — 18 novembre 2026 (proches des photos retrouvés par Immich)
- **Sujets interdits des proches vus sur les photos** (question de Julien du 18/11 : « identifiant Immich et identifiant carnet sont déjà liés entre eux non ? ») : Gazette garde maintenant l'identifiant Immich de chaque personne reconnue sur une photo (et dans ses albums parlants) et retrouve le contact de carnet par l'identifiant Immich lié à ce contact, au lieu du prénom affiché par Immich (qui ne correspondait presque jamais à un nom de carnet). Le sujet interdit d'un proche filtre donc les propositions même s'il porte un autre nom dans Immich.
- Les identifiants ne partent jamais à l'IA (seuls l'album et les prénoms restent dans la consigne). Les photos dont le contexte a été lu avant la 0.23.1 (sans identifiants) retombent sur l'ancienne recherche par nom ; « Compléter » ou une nouvelle photo relit le contexte.
- `immich.contexte` rend `ids` en plus d'`albums` et `personnes`.
- Tests : `test_proche_des_photos_retrouve_par_son_identifiant_immich` ; contextes de `tests/test_ia_012.py` mis à jour (207 tests).
- Jamais essayé sur la vraie installation.

## 0.23.0 — 18 novembre 2026 (fiche complète d'une personne)
- **Fiche complète** (demande de Julien du 18/11, version retenue après le conseil) : un écran `#/fiche/<id>` demande le plus de détails possible sur une personne, pour que l'IA du PC écrive des textes plus justes et plus drôles. On l'ouvre par le bouton **« Fiche complète »** de La Récidive (en-tête et bloc « Pour l'IA » des rumeurs) et du Livret (sous le mot des hôtes).
  - **Toutes les rubriques** (39, en cinq familles et « Autre ») en amorces repliables, chacune avec 3 à 6 exemples à toucher ; chaque réponse est une **pépite** (200 caractères au plus), modifiable, déplaçable d'une rubrique à l'autre, effaçable.
  - **Ligne « vrac »** en haut : un détail en texte libre, rangé dans la rubrique la plus probable par mots-clés (sans IA ; « Autre » sinon), modifiable avant d'ajouter.
  - **Jauge** = nombre de pépites (paliers : 5 « de quoi rire », 15 « bien fournie », 30 « inépuisable »).
  - **Déjà connu, à valider** : métier, conjoint, enfants, animaux, aliments (fiche de carnet), événements et indices des anciennes Récidives, étapes du chemin de Sillage (nom et année) ; en gris, rien n'est recopié sans « Ajouter ».
  - **Sujets interdits** à part, masqués par défaut (« Afficher ») ; une pépite y passe d'un geste (« Interdire »).
  - Rangée dans **carnet 2.33** (une seule fiche, modifiable dans les deux applis), écrite pépite par pépite : une pépite changée ailleurs entre-temps est refusée (409) et la fiche est relue. **Brouillon local** (navigateur) tant qu'un ajout n'a pas réussi.
  - carnet **pas réglé, pas à jour (avant 2.33) ou personne introuvable** : la page le dit et n'écrit rien ; carnet **arrêté** : la dernière fiche lue s'affiche en lecture seule (« carnet injoignable »). La Gazette et La Récidive marchent comme avant dans tous ces cas.
- **L'IA reçoit la fiche** : rumeurs, horoscope, courrier, gros titre et légendes de La Récidive, mot d'accueil du Livret reçoivent à chaque demande **3 à 5 pépites tirées au hasard** (d'abord celles jamais parues) et le **ton souhaité** ; la ligne d'indices du séjour reste et part toujours. Avec la fiche, l'ancien texte libre « Pour les journaux » n'est plus envoyé ni repris dans la ligne d'indices (il est versé dans la fiche par carnet).
- **Sujets interdits** : jamais envoyés à l'IA ; toute proposition qui contient un de leurs mots (4 lettres au moins, hors mots vides ; « divorce » écarte aussi « divorcée ») est écartée, pour **toutes les personnes du numéro** (Récidive : la personne, les autres invités du séjour et les proches reconnus sur les photos ; Gazette : la personne, mot des hôtes et légende de la photo). Tout écarté : « Propositions écartées par les sujets interdits, relance. »
- **Pépites parues** : Gazette garde quelles pépites ont servi à quelles propositions ; à l'approbation d'un numéro (pas d'un essai), celles des textes retenus (même retouchés) reçoivent la date du jour comme `parue_le` dans carnet.
- Réglage de la stack **`GAZETTE_SILLAGE_URL`** (facultatif, défaut `http://sillage:8093`, jeton commun `MAISON_JETON`) : Sillage ≥ 0.20 pour les étapes. Sans Sillage, la fiche marche sans ces suggestions.
- API : `GET /api/fiches/{id}` (rubriques avec exemples, pépites, jauge, suggestions, état de carnet et de Sillage), `POST /api/fiches/{id}/pepites` {texte, rubrique (« vrac » : rangée), source}, `PUT` et `DELETE /api/fiches/{id}/pepites/{pépite}` (corps avec `le` ; 409 si changée), `POST /api/fiches/ranger` {texte}. `GET /api/recidives/{id}` rend `fiche_complete` ; `POST /api/livrets/{id}/approuver` et `/api/recidives/{id}/approuver` rendent `fiche`. Vers carnet : `GET /gazette/personnes/{personne_id}/fiche`, `POST …/fiche/pepites`, `PUT`/`DELETE …/fiche/pepites/{id}`, `POST …/fiche/parues` {ids, date}. Vers Sillage : `GET /externe/personnes/{immich_id}/etapes`. `app/rubriques_journaux.json` : copie à l'identique de celui de carnet.
- Tests : `tests/test_fiche.py` (19 : rubriques identiques à carnet par empreinte, tirage, interdits, filtre d'un autre invité, rangement du vrac, pré-remplissage, 409, contact introuvable, carnet arrêté ou pas à jour, IA, pépites parues, clients carnet et Sillage), carnet 2.33 simulé (`tests/carnet_simule.py`, aussi dans la démo) ; écrans PC et iPhone : `test_fiche_complete`, `test_fiche_contact_introuvable`, `test_fiche_carnet_arrete_lecture_seule`. 206 tests.
- Jamais essayé sur la vraie installation.

## 0.22.1 — 18 novembre 2026 (séjour annulé : les journaux partent)
- **Séjour annulé dans Home Assistant** (signalé par Julien le 18/11 : « la gazette reste alors qu'elle devrait être supprimée »). Quand un séjour **pas encore commencé** disparaît (chambre remise à libre avant l'arrivée, invité retiré de la liste, séjour remplacé), Gazette fait le ménage selon les choix de Julien :
  - **La Récidive** de ce séjour est **supprimée, même approuvée** (« toujours supprimé ») ;
  - si l'invité **n'a plus aucun séjour**, sa **Gazette repart à zéro** (état « à préparer », contenu, propositions, mot, photo et validations vidés) ; une Gazette **approuvée est gardée** et notée au journal ;
  - la **fiche de la personne reste** (rubriques, photo Immich, alias) ;
  - **dates seulement déplacées** (le séjour chevauche l'ancien) : rien n'est supprimé, le numéro de La Récidive suit le séjour ; un séjour déplacé loin (sans chevauchement) est traité comme une annulation puis un nouveau séjour (numéro refait) ;
  - un séjour **commencé ou fini** n'est jamais touché : la chambre libérée au départ garde tout.
- Une copie de la base est faite avant le ménage (`/data/sauvegardes/gazette-…-avant-annulation.db`, 10 gardées). Chaque suppression est notée au journal de Gazette ; la réponse à `/ha/sejour` dit `annules` (noms et dates).
- Tests : `tests/test_annulation.py` (6).
- Jamais essayé sur la vraie installation.

## 0.22.0 — 18 novembre 2026 (régénérer avec un second modèle)
- **« Autres propositions (qwen) »** (choix de Julien du 18/11 : « on génère avec mistral, on régénère avec qwen ») : le premier jet garde le modèle de la stack (`GAZETTE_OLLAMA_MODELE`, aujourd'hui **mistral-nemo**) ; sous chaque série de propositions, un bouton redemande la même chose au second modèle, **qwen2.5:14b** par défaut (essai du 18/11 : plus sage, plus lent, 2 titres sur 5 retenus en Récidive). Les nouvelles propositions remplacent les anciennes, comme une nouvelle demande. Le modèle utilisé est indiqué discrètement sous les propositions.
  - Partout où l'on demande des propositions : aides de la Gazette (titres, raccourcir, version journal, traduire, mot des hôtes), légende de la photo de la page 4, et dans La Récidive gros titre et légendes, rumeurs, courrier, horoscope, droit de réponse.
- **Réglage `modele_second`** (Réglages › Le journal › L'IA du PC ; un réglage de Gazette, pas une variable de la stack) : nom tel que dans « ollama list », sans espace ; vide = bouton caché. Il part avec les autres réglages dans la sauvegarde de l'Anneau (ce n'est pas un secret).
- API : les 7 routes qui appellent l'IA (`/api/livrets/{pid}/photo/proposer`, `/api/livrets/{pid}/ia`, `/api/recidives/{rid}/proposer`, `/rumeurs`, `/courrier`, `/horoscope`, `/mot`) acceptent `"second": true` dans le corps → second modèle ; réglage vide → 400 avec un message clair. Elles rendent aussi `modele`. `ollama.Ollama` : `proposer`, `rumeurs`, `courrier`, `horoscope` et `gazette` (dont la légende et le droit de réponse) prennent `modele=None` (None = modèle habituel) ; filtres, essais et longueurs inchangés.
- **Connexion › Vérifier les sources** dit si le second modèle est sur le PC (`second_present`, d'après `/api/tags`), sans changer le voyant de l'IA ; « IA du PC » montre le second modèle dans les réglages lus.
- Tests : `tests/test_second_modele.py` (8) ; écrans : `test_autres_propositions_second_modele`, `test_autres_propositions_absent_sans_reglage` (PC et iPhone). Démo : l'IA simulée répond d'autres titres avec qwen2.5:14b.
- Jamais essayé sur la vraie installation (ni qwen2.5:14b appelé depuis le NAS, ni sa durée réelle sous les 120 s d'attente).

## 0.21.0 — 18 novembre 2026 (santé des tâches de fond)
- **Tâches suivies dans `/health`** (module commun `maison.py` du socle 0.9.1) : `/health` garde tous ses champs et ajoute `version_socle`, `taches` et `copie_base`. Les messages d'erreur des tâches n'y paraissent qu'avec le jeton commun `MAISON_JETON` ou une session.
  - À la demande (jamais d'orange dans l'Anneau) : `preparation` (livret de la Gazette) et `recidive` (édition de La Récidive), une préparation par tour de la file. Une préparation qui finit avec une erreur notée sur le livret ou l'édition compte comme ratée.
  - Gazette n'a pas de boucle régulière à elle : la seule tâche régulière est la copie de la base.
- **Copie cohérente de la base chaque nuit à 01:10, heure de Paris** (`copie-des-bases`, 24 h) : `gazette.db` copiée par l'API de sauvegarde de SQLite et vérifiée vers `/data/copies/gazette-derniere.db` (écrasée chaque nuit ; Hyper Backup tient l'historique). Les copies d'avant suppression (`/data/sauvegardes`) ne changent pas.
- Rien d'autre ne change : les erreurs sont traitées comme avant.

## 0.20.9 — 18 novembre 2026 (constats moyens de l'audit)
- **M16** : pendant le rendu (PDF, mesure), Chromium ne sort plus sur le réseau : toute demande autre que `data:` ou la page elle-même (`about:`) est coupée, `file:` compris (aucun fichier du conteneur ne peut entrer dans le PDF ; `page.route`), les WebSocket aussi (`rendu.permise`, `_page_sans_reseau`). Le navigateur reste lancé à chaque rendu : l'API synchrone de Playwright est liée à son fil et les routes tournent dans plusieurs fils.
- **M17** : supprimer une fiche exige maintenant `{"confirmation": true}` dans le corps de `DELETE /api/personnes/{id}` (400 sinon) ; l'écran de la fiche l'envoie après sa question. La copie de la base avant suppression existait déjà (0.20.6).
- **M19** : trois redirections Wikipédia suivies au plus ; deux pages qui se renvoient l'une à l'autre ne font plus des centaines de requêtes (la page est tenue pour vide).
- `maison.py` du socle 0.8.2 (réglages secrets reconnus par mots, champ `ecartes` dans la sauvegarde).

## 0.20.8 — 18 novembre 2026 (cookies Secure)
- **Cookies `Secure` en https** (audit du 17/11/2026, même correctif dans toutes les applis maison) : ouverte en https (directement, derrière Tailscale Serve qui le dit par `X-Forwarded-Proto`, ou d'après l'origine de la page), l'appli pose ses cookies de session avec l'attribut `Secure` : ils ne partent jamais en clair. En http (adresse locale), rien ne change.
- `entrypoint.sh` refuse de lancer l'appli en root quand `/data` appartient à root (dossier créé par Docker) et dit le remède ; dépannage seulement : `MAISON_ROOT_ACCEPTE=oui`.

## 0.20.7 — 18 novembre 2026 (révocation du cookie commun)
- **« Se déconnecter » dans l'Anneau ferme vraiment la connexion commune** (audit du 17/11/2026, même correctif dans toutes les applis maison) : le cookie commun `maison_session` porte maintenant la génération tenue par l'Anneau (« génération.expiration.signature ») ; « Se déconnecter » l'augmente, et chaque appli la lit dans l'annuaire de l'Anneau (`/externe/services`, au plus une minute de retard) : un cookie commun d'avant la déconnexion ne vaut plus nulle part. Si l'Anneau ne répond pas, le cookie reste accepté comme avant (rien ne se bloque). **Toutes les applis doivent être à jour ensemble** ; une seule reconnexion est demandée après la mise à jour.
- Module commun `maison.py` (socle 0.8.0) : `generation_commune()`, `definir_generation_commune()` ; l'annuaire lit aussi `generation_commune` (une ancienne réponse de l'Anneau, liste seule, reste lue).

## 0.20.6 — 17 novembre 2026 (corrections de l'audit, suite)
- Supprimer une fiche fait d'abord une copie de la base dans `sauvegardes/` (livret, Récidives approuvées et mémoire des scandales partent avec la fiche) ; les 10 dernières copies sont gardées.
- `/health` (public, appelé chaque minute) ne recalcule plus « À traiter » qu'une fois par minute.

## 0.20.5 — 17 novembre 2026 (connexion plus sûre)
- **Connexion plus sûre** (audit du 17/11/2026, même correctif dans toutes les applis maison) :
  - un cookie portant un caractère non ASCII donnait une erreur 500 sur toute l'API ; il est maintenant simplement refusé ;
  - les clés qui signent les cookies (celui de l'appli et le cookie commun `maison_session` posé par l'Anneau) sont tirées du mot de passe par PBKDF2 : un cookie capté sur le réseau local ne permet plus de chercher le mot de passe à grande vitesse. **Toutes les applis doivent être à jour ensemble** ; une seule reconnexion est demandée après la mise à jour ;
  - des essais de mot de passe lancés en parallèle ne contournent plus le délai : au-delà de 30 essais en 5 minutes, tout est refusé sans comparer.
- Module commun `maison.py` (socle 0.7.0) : l'annuaire de l'Anneau est relu 30 s après un échec (avant : 10 min sans adresses après un redémarrage de la stack) ; un réglage `nan` ou infini est refusé ; un `reglages.json` abîmé est mis de côté (`.corrompu`) au lieu d'être écrasé.

## 0.20.4 — 17 novembre 2026 (corrections de l'audit)
- **Bug** : une erreur inattendue pendant la préparation d'un livret ou d'une Récidive tuait le fil de préparation, sans trace ; les livrets suivants restaient « en préparation » jusqu'au redémarrage du conteneur. Le fil continue maintenant : la fiche repasse « à préparer » avec l'erreur affichée, et la ligne va au journal.
- Intégration continue : l'image n'est plus publiée si les tests échouent (`docker.yml` appelle `tests.yml` avant de construire).
- Tests : 154 (dont `test_ouvrier.py`).

## 0.20.3 — 17 novembre 2026 (vérification de l'IA avec un modèle sans étiquette)
- **Bug** : avec `GAZETTE_OLLAMA_MODELE=mistral-nemo` (nom sans « : »), « Vérifier les sources » plantait (le nom était coupé sur « : ») et l'écran n'en disait rien : la tuile « IA du PC » restait sur « à vérifier » alors que le PC répondait. Trouvé sur le PC de Julien le 17/11 (journal d'Ollama : `GET /api/tags` du NAS en 200). `ollama.meme_modele` : « mistral-nemo » = « mistral-nemo:latest ».
- Une sonde qui plante ne fait plus tomber toute la vérification (Immich, IA) ; une vérification qui échoue s'affiche en rouge en haut de Connexion.
- Tests : 153.

## 0.20.2 — 17 novembre 2026 (marche à suivre de l'IA du PC)
- **Connexion › IA du PC** (demande de Julien du 17/11) : le panneau donne maintenant la marche à suivre complète, mise en forme : réglages lus (adresse appelée, modèle, nombre de titres, attente), « Allumer normalement » en cinq étapes, « En cas de problème » (six pannes connues, chacune avec ses gestes et ses commandes PowerShell à copier : PC injoignable, modèle introuvable, `ollama list` refusé dans le terminal, Ollama qui se ferme seul, lenteur, pas de titres), et « Installation » repliée. La dernière erreur s'affiche en tête. `ollama.guide(url)`, rendu par `etat()["guide"]`.
- Le texte suit le modèle réglé (`GAZETTE_OLLAMA_MODELE`) : il disait toujours `qwen2.5:7b`. Messages d'erreur raccourcis, renvoyant au panneau. Règle de pare-feu proposée limitée au réseau local (`-RemoteAddress LocalSubnet`).
- Tests : 151 (guide, écran du panneau sur PC et iPhone).

## 0.20.1 — 17 novembre 2026 (tuile « IA du PC »)
- **Connexion, tuile « IA du PC »** : avant « Vérifier les sources », elle disait « rien de lu pour l'instant » avec un voyant gris, même réglée. Elle dit maintenant « réglée, à vérifier (PC allumé ?) » (ou « pas réglée : écris les titres toi-même », ou l'erreur de la dernière demande), avec le voyant qui va avec. Le texte était rangé dans `voyant()` au lieu de `detail()` (`pages/Services.svelte`). Relevé par Julien le 17/11 en branchant Ollama.

## 0.20.0 — 17 novembre 2026 (archives ; simuler un journal)
- **Archives** (nouvel onglet, demande de Julien du 17/11) : chaque Gazette et chaque Récidive approuvée dont le séjour est fini y est rangée, par année, avec recherche par nom, filtre par année et par journal, lecture et PDF (à imprimer, lecture). Elles quittent la liste Livrets (« n anciens numéros rangés dans les Archives »).
- **Simuler un journal** (Réglages, tout en haut) : choisir une personne et La Gazette ou La Récidive → un numéro d'essai à part, ouvert dans l'éditeur. Gazette d'essai : fiche copiée « (essai) », le vrai livret n'est pas touché. Récidive d'essai : date du jour, photos depuis le séjour précédent (ou la dernière année). Un essai ne compte jamais (N°, déjà paru, scandales publiés, carnet, archives, Home Assistant, À traiter) ; bandeau « essai » et « Supprimer l'essai » dans l'éditeur, liste des essais en cours dans Réglages.
- Tests : 149.

## 0.19.0 — 17 novembre 2026 (livre d'or ; allusions permises)
- **Livre d'or** (demande de Julien du 17/11) : les mots que la personne a laissés dans le livre d'or de la maison (carte de Home Assistant → fiche de carnet ≥ 2.31) sont donnés à l'IA pour les rumeurs, le courrier des lecteurs et le droit de réponse de La Récidive (les trois derniers mots). Jamais imprimés tels quels ; jamais mêlés aux indices gardés dans « Pour les journaux ».
- **Allusions coquines permises** (choix de Julien du 17/11) : le filtre de la 0.18.1 n'écarte plus que les moqueries sur l'apparence ; les consignes disent « allusions coquines permises, avec esprit ».
- Tests : 145.

## 0.18.1 — 17 novembre 2026 (corrections vues sur l'édition d'Camille)
- **« 1°) 2°) 3°) »** laissés par l'IA dans l'horoscope : retirés (propositions, enregistré, impression).
- **L'horoscope parlait d'Eurovision** pour un séjour « apéro avec le travail » : l'exemple de broderie de la consigne était recopié. Nouvel exemple sur un événement imaginaire, avec « n'en reprends aucun mot » et « n'invente aucun autre événement ».
- **Rien sur le corps** (une lettre de lecteur parlait de « seins rebondis ») : consignes plus nettes et filtre qui écarte toute proposition sur le corps ou le sexe (titres, légendes, rumeurs, lettres, horoscopes), y compris les propositions déjà gardées.
- **Droit de réponse de La Récidive : bouton IA** (comme les autres éléments) — 3 versions d'après les indices, l'événement du séjour, le gros titre et les rumeurs.
- Les cases « Pour l'IA » du courrier et de l'horoscope se replient quand leurs éléments sont validés.
- Tests : 144.

## 0.18.0 — 17 novembre 2026 (réglages généraux de La Récidive)
- **Réglages › Le journal › La Récidive** (demande de Julien du 17/11) : titre du magazine (« La Récidive » par défaut ; un titre plus long s'imprime plus petit pour tenir dans le bandeau), accroche sous le titre en trois versions selon le genre de la fiche carnet (femme, homme, inconnu ; {prenom} remplacé), droit de réponse par défaut ({salut} et {prenom} remplacés).
- Ce sont des valeurs par défaut : chaque édition reste modifiable. L'accroche est fixée à la préparation d'une édition ; vider la case de l'édition reprend le réglage.
- Réglages d'usage comme les autres : sauvegardés chaque nuit par l'Anneau, remis par « Restaurer les réglages ».
- Tests : 142.

## 0.17.0 — 17 novembre 2026 (relecture élément par élément, la même pour la Gazette et La Récidive)
- **Quatre gestes sur chaque élément** (paragraphe, photo, rumeur, lettre, horoscope, mot, code-barres, culture…), pareils dans les deux journaux (demande de Julien du 17/11) :
  - **Valider** : l'élément disparaît (la validation est enregistrée ; il revient s'il change ensuite) ;
  - **IA** : l'IA du PC propose sous l'élément, tu choisis ; si une analyse tourne déjà, la demande s'ajoute à la file en cours (« IA : … , puis n en file ») ;
  - **Changer** : d'autres données selon l'élément — Gazette : un autre événement des sources, le top 5 pour musique et cinéma, une autre photo, le mot ou le message par défaut ; Récidive : une autre photo d'Immich (« Compléter »), une autre proposition déjà faite pour le titre, la rumeur, la lettre ou l'horoscope (sinon l'IA), le mot ou le message par défaut ;
  - **Refuser** : l'élément est supprimé (brève, article, repère, photo, rumeur, lettre, horoscope, musique, cinéma) ; pas de Refuser pour les éléments obligatoires (une, gros titre, mot des hôtes, code-barres).
- **Tout validé : il ne reste qu'un gros bouton Approuver** (et « Revoir les éléments validés »). Un bandeau dit combien d'éléments restent ; « Montrer aussi les validés » les fait revenir.
- **Page trop pleine** : ses éléments réapparaissent, encadrés en rouge, même validés, jusqu'à ce qu'elle tienne.
- **Mot des hôtes de la Gazette** : l'IA s'appuie sur les événements racontés dans la Gazette (une, brèves, page 2) pour un ou deux clins d'œil (demande de Julien du 17/11).
- Une validation ne fait plus repasser un journal approuvé « à relire » ; seul un contenu qui change le fait.
- Tests : 141.

## 0.16.0 — 17 novembre 2026 (tout part sur la fiche de carnet à l'approbation)
- **Approuver une Récidive envoie tout à carnet** (choix de Julien du 17/11 : tout centraliser sur la fiche contact) : le numéro (date du séjour, N°, gros titre, événement du séjour, indices, descriptions des photos écrites pour l'IA, textes imprimés : titre, légendes, rumeurs, horoscope, courrier) est rangé dans « Journaux parus » de la fiche (carnet ≥ 2.30), et les indices dans « Pour les journaux ». Un numéro réapprouvé remplace le précédent. Le message d'approbation dit si c'est fait ; carnet injoignable ou en lecture seule : l'approbation reste faite, le message le dit.
- **Les numéros suivants relisent la fiche** : textes déjà imprimés (pour ne pas les répéter), événements des séjours précédents (horoscope), descriptions des photos des trois derniers numéros (clin d'œil des rumeurs) — même si la base de Gazette a été perdue.
- Tests : 139.

## 0.15.2 — 17 novembre 2026
- **Page trop pleine encadrée en rouge** (demande de Julien du 17/11) : dans l'édition de La Récidive, les réglages d'une page qui déborde à l'impression (Une, Photos, Rumeurs, Page 4) sont encadrés en rouge, avec « Page n trop pleine à l'impression (il manque environ x mm) : raccourcis un texte de cette page, puis Enregistrer pour revérifier ». Mesure de Chromium sur l'édition enregistrée, refaite à chaque enregistrement.
- Gazette classique : mêmes encadrés rouges sur les réglages de la page qui déborde (en plus des blocs en rouge), jusqu'à ce que les changements la fassent tenir.
- Tests : 138.

## 0.15.1 — 17 novembre 2026
- **Page 4 de l'édition dans l'ordre de l'impression** (demande de Julien du 17/11) : courrier des lecteurs, puis horoscope du séjour, puis droit de réponse (le mot des hôtes), puis le message du code-barres, comme sur le papier depuis la 0.11.3.

## 0.15.0 — 17 novembre 2026 (l'horoscope brode sur l'événement du séjour)
- **Événement du séjour** (choix de Julien du 17/11) : une case dans l'encart « Pour l'IA » de l'horoscope de La Récidive (« soirée Eurovision, dort à la maison pour ne pas rentrer trop tard »). Quand elle est remplie, les 3 horoscopes brodent dessus, chacun sous un angle différent (« les astres prédisent une victoire de la Suède grâce à votre costume de tigre », « Pluton percute le Cancer : migraine carabinée le lendemain »). Jamais imprimé : seul l'horoscope choisi l'est.
- **Gardé pour les séjours suivants** : l'événement reste dans l'édition ; les horoscopes des éditions suivantes reçoivent les événements des séjours précédents (« 2026 : soirée Eurovision ») pour un clin d'œil.
- Tests : 136.

## 0.14.1 — 17 novembre 2026
- **Chiffres en émoji retirés** : l'IA numérotait l'horoscope avec « 1️⃣ 2️⃣ 3️⃣ » (vu chez Julien le 17/11) et le chiffre restait dans le texte imprimé. Les chiffres en émoji et tous les émojis (interdits par la consigne) sont retirés des propositions, de ce qui est enregistré, de ce qui était déjà gardé et de l'impression (horoscope, rumeurs, courrier, titres). Tests : 135.

## 0.14.0 — 17 novembre 2026 (bouton « IA » en haut de la Gazette)
- **Bouton « IA » à côté d'Enregistrer et Approuver** dans la relecture de la Gazette classique (demande de Julien du 17/11, choix « Tout ») : l'IA du PC relit tous les textes et propose, sous chaque bloc, des titres, une version journal et une version raccourcie (une, brèves, page 2), version journal et raccourcie (chronologie), 3 mots des hôtes et une version raccourcie (mot), et 5 légendes pour la photo de la page 4 si elle est choisie. « Traduire » seulement pour un texte qui a l'air anglais. Avancement « IA 3/14 » ; arrêt net si le PC est injoignable. Compter une à deux minutes.
- Les propositions de chaque aide restent affichées ensemble sous le bloc (Titres, Version journal, Raccourcir…), chacune avec « Fermer ». Rien n'est appliqué sans un toucher ; rien n'est enregistré sans Enregistrer.
- L'en-tête de la relecture reste en haut de l'écran au défilement (comme La Récidive).
- Tests : 134.

## 0.13.0 — 17 novembre 2026 (une photo d'Immich en page 4 de la Gazette)
- **Photo en page 4 de la Gazette classique** (choix de Julien du 17/11) : Gazette propose 6 photos d'Immich où l'invité est reconnu, réparties dans le temps (cherchées à la préparation, ou « Chercher dans Immich »). Julien en choisit une à la relecture (ou aucune) ; elle est imprimée **en noir et blanc au-dessus du mot des hôtes**, cadrage réglable (haut, centre, bas, entière), légende en italique dessous. Toucher la photo choisie la retire.
- **Légende proposée par l'IA du PC**, façon presse de l'année de naissance (« Mlle…, photographiée lors de… », 90 caractères au plus) : d'après la description de Julien, l'album parlant et les personnes d'Immich (comme La Récidive 0.12) ; 5 propositions, rien choisi à sa place.
- **Code-barres clin d'œil** comme La Récidive : un vrai Code 128 dans le colophon, message réglable (« Bienvenue, {prénom} ! » par défaut, 30 caractères), barre la plus fine à 0,25 mm pour se scanner.
- Sans Immich, sans personne liée dans carnet ou sans photo : page 4 comme avant, aucune erreur. Avec une photo, le mot passe en 12 pt et l'ornement disparaît ; un mot trop long passe en rouge comme les autres blocs.
- Tests : 132.

## 0.12.0 — 17 novembre 2026 (l'IA du PC aide aussi la Gazette ; La Récidive lit les albums)
- **Gazette classique : aides de l'IA du PC** (choix de Julien du 17/11), sous chaque bloc de la relecture (une, brèves, page 2, chronologie, mot des hôtes) : **Titres** (5 titres dans le style des journaux de l'année de naissance), **Raccourcir** (3 versions qui tiennent : vise ce qu'il faut retirer quand le bloc déborde), **Version journal** (3 réécritures façon presse de l'époque, mêmes faits), **Traduire** (un extrait Wikipédia anglais en français journalistique), **3 mots** (mot des hôtes personnalisé d'après les indices de carnet). Rien n'est changé sans un toucher sur une proposition ; rien d'inventé hors du mot des hôtes. Route `POST /api/livrets/{id}/ia`.
- **La Récidive : albums et personnes d'Immich** (demande de Julien du 17/11) : pour chaque photo, Gazette lit les albums où elle se trouve et les personnes reconnues sur la photo et dans ces albums, et les donne à l'IA (titres, légendes, rumeurs). Les albums génériques sont écartés (une année seule, « Photos 2019 », un mois, « Divers », « Pense-bête », « À trier », captures, WhatsApp…). Les prénoms de ces personnes sont permis dans les propositions (complices, témoins, rivaux). Affiché sous la case « Pour l'IA » (« Immich · Album : … · Avec : … ») ; avec un album parlant ou une personne connue, la description devient facultative. Jamais imprimé.
- **Clé Immich** : ajouter les permissions **album.read** et **person.read** à la clé « gazette ». Sans elles, le contexte reste vide et tout marche comme avant.
- Tests : 127.

## 0.11.4 — 17 novembre 2026
- **Code-barres clin d'œil** (page 4 seulement, choix de Julien) : un vrai Code 128, lisible par n'importe quelle appli de scan, qui cache un message réglable dans l'édition (« Reviens vite, {prénom} ! » par défaut, 30 caractères, accents retirés à l'encodage). Aucun texte sous les barres : c'est la surprise. Le faux code-barres de la page 3 est retiré.

## 0.11.3 — 17 novembre 2026
- **Page 4 réordonnée** (choix de Julien) : courrier des lecteurs et horoscope en haut (bandeau « Le courrier »), « Droit de réponse » (mot des hôtes, tampon, signature) tout en bas, puis l'encart sur les photos pour finir. Sans courrier ni horoscope, la page reste « Droit de réponse » comme avant. Code-barres qui ne s'écrase plus.

## 0.11.2 — 17 novembre 2026
- **Courrier des lecteurs** (toujours « rien d'utilisable » chez Julien) : le filtre anti-refus écartait toute lettre contenant « je ne peux » ou « désolé », fréquents dans une lettre écrite à la première personne. Seul un vrai refus en tête est maintenant écarté. Lettre 400 et réponse 200 caractères au plus. Si rien n'est gardé, le message montre le début de la réponse de l'IA, pour diagnostiquer.

## 0.11.1 — 17 novembre 2026
- **Courrier des lecteurs** : l'IA ne suivait pas le format sur une ligne (« lettre ::: signature ::: réponse ») et rien n'était gardé (« rien proposé d'utilisable », vu chez Julien le 17/11). Consigne à étiquettes (« Lettre : … / Signature : … / Réponse : … ») ; la lecture accepte les deux formes, le gras, les numéros, une signature ou une réponse absente ; un peu plus de place (lettre 300, réponse 160 caractères).

## 0.11.0 — 17 novembre 2026 (page 4 : courrier des lecteurs et horoscope)
- **Courrier des lecteurs** (page 4, sous la signature) : l'IA du PC propose 4 fausses lettres de correspondants loufoques (« Un voisin inquiet », « Une tomate du jardin »…) avec la réponse de la rédaction, d'après les indices des rumeurs ; on en prend jusqu'à 2, on les modifie ou on écrit les siennes.
- **Horoscope du séjour** (encadré jaune) : 3 horoscopes loufoques proposés d'après le signe, calculé à partir de la date de naissance ; seul le signe est imprimé, jamais la date. On en choisit un ou on écrit le sien.
- Rien de choisi : rubrique absente. Le bouton « IA » du haut les demande aussi quand ils sont vides. Ce qui a paru dans un numéro précédent n'est pas reproposé.
- Choix de Julien du 17/11 pour remplir la page 4 (sans photo de plus). Tests : 118.

## 0.10.0 — 17 novembre 2026 (indices gardés dans carnet, l'IA se souvient des numéros précédents)
- **Indices des rumeurs gardés dans carnet** (choix de Julien du 17/11) : ce que tu écris sur la personne pour les rumeurs est enregistré dans carnet (fiche › « Pour les journaux », carnet ≥ 2.29) quand tu demandes les rumeurs, et repris tout seul à l'édition suivante. carnet le recopie dans la note de la personne de son coffre « Contacts ». Seule écriture de Gazette chez carnet ; pas en lecture seule ; carnet injoignable : un message, rien de bloqué.
- **Ce qui a déjà paru** : les gros titres, légendes écrites ou choisies et rumeurs des éditions approuvées précédentes de la personne sont donnés à l'IA (« ne les reprends pas, un clin d'œil façon feuilleton est bienvenu ») ; une proposition trop proche d'un texte déjà imprimé est écartée. Liste « Déjà paru dans les numéros précédents » dans l'édition.
- Tests : 116.

## 0.9.8 — 17 novembre 2026
- **Numéros retirés** : l'IA numérotait ses propositions à sa façon (« 2 - Il se murmure… ») et le numéro restait dans le texte. Toutes les formes (« 2 - », « 3) », « 4 – », « - ») sont retirées des propositions, des rumeurs enregistrées et de l'impression (les rumeurs déjà choisies sont corrigées à l'affichage). Vu chez Julien le 17/11.

## 0.9.7 — 17 novembre 2026 (les rumeurs de la rédaction)
- **Page 3 : « Les rumeurs de la rédaction »** pour remplir l'espace libre : l'IA du PC propose 8 rumeurs loufoques et inventées sur l'invité (130 caractères au plus, « Selon nos sources… », jamais méchant, rien de grave), d'après des indices facultatifs (« ce qu'on sait d'elle ») et les descriptions des photos. On en prend jusqu'à 4, on les modifie, ou on écrit les siennes. Imprimées dans un encadré avec « Rumeurs non vérifiées, et pour cause : tout est inventé. » Rien choisi : rien d'imprimé.
- Le bouton « IA » du haut demande aussi les rumeurs quand aucune n'est encore choisie.
- Tests : 113.

## 0.9.6 — 17 novembre 2026 (titres qui ne se chevauchent plus, IA plus piquante)
- **Gros titre de la une** : interligne élargi (les accents et le surlignage jaune ne chevauchent plus la ligne du dessus) et taille selon la longueur (58 px jusqu'à 22 signes, puis 50, 42, 36 px) ; accroche longue en plus petit. Vu chez Julien le 17/11 (« Soirée apéro : Camille dézingue l'Eurovision Asie »).
- **IA plus piquante** : consigne de rédacteur en chef de tabloïd (faux scoop, exagération, jeux de mots, vocabulaire people, toujours affectueux, rien de grave ni de vulgaire), cinq exemples du ton voulu, « ne décris pas la photo, transforme-la en scandale », cinq angles différents ; température 1,05, pénalité de répétition. Les propositions trop descriptives (« Camille sourit avec son iPhone ») venaient de l'ancienne consigne.
- **Modèle changeable** : `GAZETTE_OLLAMA_MODELE` (facultative ; défaut `qwen2.5:7b`), pour essayer un modèle plus drôle en français sans nouvelle version.

## 0.9.5 — 17 novembre 2026
- Édition de La Récidive : petits titres « Légende imprimée » et « Pour l'IA (non imprimé) » au-dessus des deux cadres de chaque photo ; « Gros titre de la une (imprimé) ». Demande de Julien.

## 0.9.4 — 17 novembre 2026
- **IA du PC** : quand Ollama répond par une erreur, Gazette affiche son message (ex. « model 'qwen2.5:7b' not found ») et la marche à suivre qui va avec, au lieu de « injoignable ». Vu chez Julien le 17/11 : 404 sur `/api/generate`.

## 0.9.3 — 17 novembre 2026 (La Récidive : bouton « IA » en haut)
- **En haut à droite de l'édition** : « IA », « Enregistrer », « Approuver », toujours visibles (la barre reste en haut quand on fait défiler).
- **« IA »** lance les propositions pour **tous les textes décrits** d'un coup (la une et chaque photo gardée qui a une description), l'un après l'autre, avec l'avancement (« IA 2/5… ») ; il s'arrête au premier « PC injoignable ». On choisit ensuite les titres, puis Enregistrer.
- Cases plus claires : « Décris la photo de la une (l'IA proposera 5 gros titres) », « Décris cette photo (l'IA proposera 5 légendes) ».

## 0.9.2 — 17 novembre 2026 (La Récidive : macaron et cadrage)
- **Macaron « Exclusif ! »** : sa place se choisit dans l'édition (en haut à gauche, en haut à droite, en bas à gauche, en bas à droite, ou sans macaron). Il est posé dans la photo de la une, plus en travers de la page, et un peu plus petit.
- **Cadrage de chaque photo** : rogner en gardant le haut (par défaut, les têtes ne sont plus coupées), le centre ou le bas, ou **photo entière** (sans rognage, bandes sombres autour). Gardé par « Compléter ».
- Écran : le bouton « 5 titres » ne dépasse plus de son cadre (description sur toute la largeur, bouton dessous).
- Tests : 111.

## 0.9.1 — 17 novembre 2026 (La Récidive : titres proposés par l'IA du PC)
- **Titres par l'IA, d'après ta description** (choix de Julien du 17/11) : dans l'édition, sous la photo de la une et sous chaque photo, on écrit en quelques mots ce qu'on voit, puis « 5 titres » : l'IA du PC (Ollama, `qwen2.5:7b`) propose cinq titres façon presse à scandale, **60 caractères au plus**. Un toucher en prend un pour le **gros titre de la une** ou pour la **légende** ; on peut toujours écrire le sien. Rien n'est choisi à ta place.
- **Pas de modèle de vision** : la photo ne quitte pas Gazette, seule la description part vers le PC (fin du plantage du pilote AMD sur les grandes photos).
- Filtres du code : 60 caractères, refus, anglais, doublons, « elle / il » écartés quand le genre est inconnu ; jusqu'à trois demandes pour en avoir cinq. Description et propositions gardées avec l'édition (et par « Compléter »).
- **Gros titre de la une** modifiable (vide : « [Nom] revient ! » ; le nom reste surligné s'il est dans le titre).
- **PC éteint ou Ollama fermé** : un message avec la marche à suivre (ouvrir Ollama ; une fois : `OLLAMA_HOST=0.0.0.0`, port 11434 ouvert dans le pare-feu) ; la légende de gabarit reste. **Connexion** : tuile « IA du PC » (modèle présent ?).
- Variable : `GAZETTE_OLLAMA_URL` (`http://<adresse du PC>:11434` ; vide : pas de propositions).
- Tests : 109. **Jamais essayé sur la vraie installation.**

## 0.9.0 — 17 novembre 2026 (La Récidive, journal à scandale)
- **La Récidive** : à partir du deuxième séjour d'une personne, une édition par séjour remplace la Gazette. Numéro = numéro du séjour (séjours connus + « séjours d'avant Gazette » de la fiche), corrigeable. Photos d'Immich où la personne (liée dans carnet) est reconnue, de l'arrivée du séjour précédent à l'arrivée du nouveau : la plus récente en une, six en page 2 ; s'il en manque, ses photos taguées « scandale » (rubrique « Anciens scandales », jamais parues d'abord, réparties sur les décennies). Aucune photo récente : la Gazette sert. Immich pas réglé : la Gazette sert, comme avant.
- **Relecture** (`#/recidive/<id>`) : N°, accroche (« Elle est revenue / Il est revenu / Prénom est de retour, nous aussi », d'après le genre de carnet), légendes de gabarit modifiables, retirer une photo, « Compléter », « Tout refaire », mot des hôtes (« Droit de réponse »), aperçu, PDF à imprimer et lecture, approbation refusée si une page déborde. Pas d'IA en 0.9.0.
- **Mise en page** tabloïd (maquette S) : polices Anton, Oswald, Special Elite embarquées.
- **Livrets** : le séjour à venir montre « La Récidive N° n » et son état ; liste des éditions. **À traiter** : « Récidives à relire », « Photos « scandale » à trouver », erreurs (Immich, personne non liée, séjour précédent inconnu). **Fiche** : « Séjours d'avant Gazette » (nombre, arrivée du dernier). **Connexion** : tuile Immich.
- **Home Assistant** : `/ha/sejour` rend `journal`, `numero` et le lien de l'édition ; `/ha/etat` compte les éditions à relire.
- **Séjours** : un séjour commencé n'est plus oublié quand la chambre est libérée (il compte comme visite) ; seuls les séjours pas commencés le sont.
- **Variables** : `GAZETTE_IMMICH_URL` (défaut `http://immich_server:2283`), `GAZETTE_IMMICH_CLE` (clé d'API Immich dédiée : asset.read, asset.view, tag.read ; vide : pas de Récidive). Lit `genre` et `immich_id` de carnet ≥ 2.27.
- Tests : 104 (dont 13 pour La Récidive et l'écran de relecture sur PC et iPhone). **Jamais essayé sur la vraie installation.**

## 0.8.0 — 16 novembre 2026 (réglages dans l'appli, sauvegarde et restauration ; anciens noms retirés)
- **Réglages dans l'appli** : le titre du journal, le sous-titre, le lieu, la ligne sous le lieu, « chez vous », la signature des hôtes, le mot par défaut, la couleur d'accent et Larousse sont les réglages de Gazette. Ils restent gardés dans `gazette.db` (Réglages › Le journal) ; `GET /api/reglages` les rend, `PUT /api/reglages` les change (valeur du mauvais type : refus 400 avec un message clair).
- **Reprise unique** : au premier démarrage de la 0.8, un réglage encore absent de la base prend la valeur de son ancienne variable si elle est posée (`GAZETTE_TITRE`, `GAZETTE_SIGNATURE`, `GAZETTE_LIEU`, `GAZETTE_LAROUSSE`) ; une ligne au journal de l'appli le dit. Ensuite ces variables ne sont plus jamais lues. Un réglage déjà enregistré dans l'appli n'est jamais écrasé.
- **Sauvegarde par l'Anneau** : `GET /externe/sauvegarde` rend les réglages et la version (contrat de sauvegarde 1). Porte ouverte par le jeton commun `MAISON_JETON` seul ; jeton commun vide : porte fermée (404). Ni mot de passe, ni jeton, ni variable, ni chemin dans la réponse.
- **Restaurer les réglages** (Réglages) : choisir une date gardée par l'Anneau, voir ce qui changerait (avant → sauvegardé), confirmer. Seuls les réglages du journal changent (ni fiches ni livrets) ; permis même en lecture seule ; une ligne au journal. Anneau injoignable ou rien à restaurer : un message, pas d'erreur.
- **Anciens noms retirés** : `GAZETTE_PASSWORD` n'est plus lu (sans `MAISON_PASSWORD`, Gazette ne démarre pas : « MAISON_PASSWORD est absent ou trop court… ») ; carnet est lu avec `MAISON_JETON` seul (`GAZETTE_CARNET_JETON` n'est plus lu) ; l'adresse de Gazette dans les liens vient seulement de l'Anneau (`GAZETTE_ADRESSE` n'est plus lue ; sans tuile « Gazette », les liens sont relatifs comme avant la 0.7). `GAZETTE_IMPRIMANTE` n'est plus lue non plus : l'impression (temps 3) n'existe pas encore, son adresse se réglera dans Réglages.
- **Restent dans la stack** : `MAISON_PASSWORD`, `MAISON_JETON`, `MAISON_LECTURE_SEULE`, `GAZETTE_LECTURE_SEULE` (forçage pour Gazette seule), `GAZETTE_JETON_HA` (inchangé, n'ouvre que `/ha/…`) et `GAZETTE_CARNET_URL`.
- Module commun `app/maison.py` : contrat 2 (copie du socle, non retouchée).

## 0.7.0 — 16/11/2026 (variables communes de la maison)
- **Module commun** `app/maison.py` (contrat 1 du socle 0.5.0), copié tel quel ; un test refuse une copie retouchée.
- **Mot de passe** : `MAISON_PASSWORD`, sinon `GAZETTE_PASSWORD` comme avant. Message d'erreur : « MAISON_PASSWORD (ou GAZETTE_PASSWORD) ».
- **Lecture seule** : `MAISON_LECTURE_SEULE=oui` met toute la maison en lecture seule ; `GAZETTE_LECTURE_SEULE` (« oui » ou « non »), si elle est posée, l'emporte pour Gazette. Le bandeau et Réglages disent d'où elle vient (« toute la maison » ou « cette appli »).
- **Jeton envoyé à carnet** (`/gazette/personnes`) : `GAZETTE_CARNET_JETON` d'abord tant qu'il est posé, sinon le jeton commun `MAISON_JETON` (carnet ≥ 2.25 l'accepte). Le jeton de Home Assistant (`GAZETTE_JETON_HA`) ne change pas : `MAISON_JETON` n'ouvre pas `/ha/…`.
- **Adresse de Gazette** dans les liens des notifications (`/ha/sejour`, `/ha/etat`) : lue dans l'Anneau (tuile « Gazette », adresse locale, car les liens partent vers Home Assistant), sinon `GAZETTE_ADRESSE`.
- **Correction** : une adresse avec un chemin (ex. `…:8089/ha/sejour`) donnait des liens faux (`…/ha/sejour/#/livret/3`, refusés sans jeton). Gazette ne garde plus que schéma, hôte et port.
- Rien ne change tant que la stack n'a pas les nouvelles variables : les anciens noms restent lus. `docker-compose.yml` et `.env.example` montrent les nouveaux noms.

## 0.6.0 — 14/11/2026 (dates de naissance lues dans carnet)
- **Fiche créée seule** : quand Home Assistant annonce un invité sans fiche et que carnet connaît un seul contact à ce nom avec une date de naissance complète, Gazette crée la fiche (nom de carnet, nom de la réservation gardé en « autre nom ») et prépare le livret. Il reste à relire et approuver ; la notification de HA dit « livret à relire » au lieu de « pas de fiche ».
- **À traiter › Invités sans fiche** dit ce que carnet sait (« né·e le … », « le 3 mai, année inconnue », « plusieurs contacts à ce nom ») ; bouton « Créer d'après carnet » quand la date est complète.
- **Saisie assistée** : en tapant un nom dans une nouvelle fiche, les contacts de carnet sont proposés ; un toucher remplit nom, prénom, date et autres noms.
- **Dates à vérifier** (nouvelle tuile d'À traiter) : une fiche dont la date diffère de celle de carnet ; « Prendre celle de carnet » (le livret est refait) ou « Garder la fiche ».
- **Connexion › Carnet** : nombre de contacts et de dates complètes, erreur claire (jeton refusé, carnet arrêté). Lecture seule : Gazette n'écrit rien dans carnet. Liste gardée 10 minutes, et la dernière bonne dans la base si carnet est en panne.
- Variables : `GAZETTE_CARNET_JETON` (même valeur que `CARNET_JETON_GAZETTE` de carnet 2.20) et `GAZETTE_CARNET_URL` (par défaut `http://carnet:8096`).

## 0.5.0 — 14/11/2026 (page trop pleine : on voit quoi changer)
- **Blocs en rouge** : quand une page déborde, ses blocs sont encadrés de rouge dans l'éditeur, avec un bandeau « Page 2 trop pleine : il manque environ 6 lignes ».
- **Compteur qui suit la frappe** : sous chaque bloc, le nombre de signes et ce qu'il faudrait retirer (« en retirer environ 316 suffirait ») ; tout passe au vert dès que la page devrait tenir (« enregistre pour vérifier »). Masquer un bloc compte aussi.
- **Remplacements en vert** : dans « Remplacer », les propositions qui feraient tenir la page sont en vert, en tête de liste, avec leur nombre de signes.
- Mesure faite par Chromium sur le livret enregistré (`GET /api/livrets/{id}/mesure` : hauteur de chaque bloc et place qui manque, page par page) ; l'estimation pendant la frappe vient de `frontend/src/lib/place.js` et la nouvelle mesure après « Enregistrer » tranche. Sans Chromium, l'éditeur marche sans ce contrôle.
- Zones de texte qui s'agrandissent avec leur contenu (navigateurs qui le permettent).

## 0.4.0 — 14/11/2026 (texte complet, plus de « … »)
- **Plus aucun texte coupé** : la une, les brèves, la page 2 et la chronologie gardent la phrase de la source en entier. Un titre n'est pris que s'il se détache naturellement (phrase courte, « : », « ; », tiret) ou s'il vient de la rubrique de la source (« Serbie », « ONU ») ; sinon pas de titre, juste le paragraphe (« chapo seul » en une, texte seul en page 2).
- **Taille du texte ajustée page par page** : si une page est trop pleine, le texte des articles baisse par petits pas (jusqu'à 84 %, corps ≥ 9 pt imprimé) au lieu d'être tronqué ; même calcul dans l'aperçu et le PDF. Le contrôle des débordements regarde maintenant chaque élément de la page.
- Choix des articles selon la place : la page 2 et les brèves prennent des faits qui tiennent ensemble (les très longs écartés d'abord) ; une semaine trop maigre passe au mois (celui de la naissance d'abord) au lieu de répéter les brèves de la une ; un même fait venu de deux sources n'apparaît qu'une fois.
- Wikipédia : les modèles cachés dans un lien sont rendus (« Mgr Lefebvre » n'est plus perdu) ; renvois « (chrono. 4/02) » retirés ; lignes sans fait (« Grande-Bretagne » seul) écartées.

## 0.3.0 — 14/11/2026 (le journal se règle dans l'appli)
- **Réglages › Le journal** : titre, sous-titre, nom du lieu et sa ligne de détail (colophon), « chez vous » avec l'article (« Imprimé au … », mot des hôtes), signature des hôtes, mot des hôtes par défaut (`{date}`, `{prenom}`, `{chez}`), couleur d'accent, Larousse oui ou non. Gardés dans la base, valables aussitôt pour tous les aperçus et PDF ; un mot déjà écrit dans un livret est gardé.
- Les variables `GAZETTE_TITRE`, `GAZETTE_SIGNATURE`, `GAZETTE_LIEU`, `GAZETTE_LAROUSSE` ne donnent plus que la valeur de départ ; retirées de `docker-compose.yml` et `.env.example`.
- « Imprimé à la maison » et le sous-titre de la une ne sont plus écrits en dur.

## 0.2.0 — 14/11/2026 (top 5 culturel)
- **Top 5 culturel** (films, séries, musique, 1900 à aujourd'hui) livré avec l'appli (`app/donnees/top5_culture_annuel.csv`) : la page 3 remplit Musique et Cinéma toute seule (2 titres, 2 films, la série n°1). « Le titre de l'année » et « en tête du box-office » seulement quand la source le mesure ; lignes « PROVISOIRE » et « à vérifier » signalées à la relecture.
- **Réglages › Top 5 culturel** : télécharger le fichier, copier le prompt de mise à jour (`app/donnees/prompt_culture.md`, à utiliser dans Claude), importer le fichier rendu (contrôlé avant d'être gardé : colonnes, catégories, rangs, doublons), revenir à la version livrée.
- Livret : bouton « Remplir depuis le top 5 » et liste du top 5 de l'année ; un texte écrit à la main est gardé par une nouvelle préparation.
- Chronologie ramenée à 6 repères (3 du pays, 3 du monde) pour laisser la place à la culture : rien ne déborde sur les dates d'essai.

## 0.1.1 — 14/11/2026 (alignement sur le socle et l'Anneau)
- `/health` donne aussi le nombre de livrets et de cas à traiter (aucun nom), comme Comptoir, pour la tuile de l'Anneau.
- Tests d'écran sur PC et iPhone (`tests/test_ecran.py`) avec un serveur de démonstration inventé (`python -m tools.demo`) : aucune erreur de page, aucun débordement horizontal.
- Preuve de la lecture seule des sources (leçons du socle, § 6) : seules des lectures partent, le cache évite toute nouvelle demande, le client ne contient aucune écriture.
- À traiter : un seul bouton plein par bloc (« Créer la fiche » en contour).

## 0.1.0 — complément du 14/11/2026
- Port publié sur le NAS : 8089 (8099 est pris par la vérification des dates) ; l'appli écoute toujours sur 8099 dans le conteneur.

## 0.1.0 — 14/11/2026 (temps 1)
- Copie du socle (FastAPI, Svelte 5, Tailwind 4), port 8099, couleur vert anis `#b5c94f`, mot de passe commun et cookie `maison_session`.
- Fiche personne (nom, prénom, date de naissance, autres noms) et un livret par personne, gardés dans `gazette.db`.
- Moteur sans IA : Wikipédia FR (trois formats de pages mensuelles, pages annuelles, pages du jour), Wikidata (notoriété de toutes les pages liées, personnes = P31 Q5), Wikipédia EN en repli (proposé, jamais choisi seul), Larousse 1966-2003 ; cache sans limite de durée.
- Règles revues d'après le banc d'essai : une jour → veille → semaine → mois avec la portée imprimée ; mots forts, pénalité du sport, bonus du pays ; drames repérés par mots entiers sur tous les blocs et marqués « sensibles » ; titres coupés à une frontière ; chronologie 4 repères du pays + 3 du monde.
- Relecture : chaque bloc se corrige, se masque ou se remplace par une proposition ; mot des hôtes libre ; musique et cinéma saisis à la main.
- Rendu HTML → PDF (Chromium) : à imprimer (A4 paysage imposé) et lecture (A5) ; contrôle des débordements avant « Approuver ».
- Porte Home Assistant `/ha/sejour` et `/ha/etat` (jeton `GAZETTE_JETON_HA`) ; À traiter : invités sans fiche, livrets à relire, anniversaires proches du séjour (± 14 jours, 3 phrases par cas), préparations en échec.

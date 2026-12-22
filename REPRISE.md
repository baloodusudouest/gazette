# Reprise — Gazette

À lire en premier ; mis à jour dans le même commit que le code.

> **0.39.0 (22 décembre 2026)** : réglage « Nom du village », balise `{village}` dans la banque d'inspiration (plus de nom réel dans le dépôt). Jamais essayé sur la vraie installation.
>
> **Geste à faire chez le propriétaire après la mise à jour** : Réglages › Les publications › La Gazette › « Nom du village », remplir puis Enregistrer. La banque déjà importée garde ses textes tels quels ; pour qu'elle suive le réglage, Connexion › Banque d'inspiration : exporter, vider, puis réimporter le nouveau fichier (réimporter sans vider ferait des presque-doublons).

## Changement (22/12/2026) — 0.39.0 : nom du village
- Réglage `village` (`publication.CHAMPS`, dans la clé « journal »). `banque.placer_village` (vide : « le village » ; contractions de / à), appelé par `banque.rendre` ; seul chemin : `main._banque_rendue` (boutons « Banque », mot automatique, exemples de l'IA). Import mesuré avec `ESSAI_VILLAGE`.
- `_noter(..., maintenir=)` : `_annuler_efface` (réglage de texte vide devenu rempli), pour l'enregistrement et la restauration.
- Règle : aucun nom de lieu réel du foyer dans ce dépôt public ; écrire `{village}` (tests : « Saint-Exemple »).
- Tests : `tests/test_village_039.py`.
- **Jamais essayé sur la vraie installation** : le réglage et les phrases sur les vrais numéros.

> **0.38.0 (22 décembre 2026)** : l'IA du PC réécrit, au choix, les gros titres et les remarques de Good Evening Europe! ; socle 0.18.1. Jamais essayé sur la vraie installation.

## Changement (22/12/2026) — 0.38.0 : textes d'Eurovision
- `app/textes_eurovision.py` : tons, dossier de la soirée (borné à 5000 caractères, commentaires refusés absents), consigne d'un texte.
- `rendu_eurovision.calcules(g)` : **seule source** des gros titres et remarques (clé, nom, longueur maximale, HTML) ; le rendu prend `eurovisions.textes[clé]`, sinon le calculé. Clés : `une_titre`, `une_texte`, `p2_titre`, `p2_intro` (finale), `p3_mieux`, `p3_rate` (finale), `p3_pleure`, `p3_deteste` (demi), `p4_titre`, `p4_intro`. Un texte plus long se vérifie avec `test_textes_les_plus_longs_sans_deborder`.
- `ollama.reecrire` / `variantes` ; `NUM_CTX` 4096 à tous les appels à Ollama. Codes : 503 IA injoignable, pas réglée ou demande refusée ; 422 rien d'utilisable pour ce texte ; 409 résultat changé pendant l'écriture. Routes `…/textes/proposer` et `PUT …/textes/{clé}` (seule une proposition gardée peut être choisie). `_champs_journal_euro` (nouvelle version) vide `textes` et `propositions` seulement si `textes_eurovision.faits` change. `rendu.CHROMIUM` : options de lancement (rendu et tests).
- Écran : `lib/TextesEurovision.svelte`.
- Socle 0.18.0 : `attente=` sur la fiche Registre ; aucune ligne de Journal à `maintenir` (aucune annulation n'efface une donnée chez un service).
- Tests : `tests/test_textes_eurovision_038.py`, `test_ecran.py::test_eurovision_textes_reecrits_par_l_ia_038`.
- **Jamais essayé sur la vraie installation** : mistral-nemo réel sur ces consignes, durée des huit demandes, rechargement du modèle dû à `num_ctx`, impression.

> **0.37.2 (21 décembre 2026)** : secours de l'IA du PC par le câble (`GAZETTE_OLLAMA_URL_SECOURS`, `app/ia_adresses.py`, `ollama._lire_deux` et `sonder`). Stack à compléter. Jamais essayé sur la vraie installation.
>
> **0.37.1 (20 décembre 2026)** : bouton du socle 0.17.3 (lien sans pourtour). Jamais essayé sur la vraie installation.
>
> **0.37.0 (20 décembre 2026)** : charte commune, partie serveur (socle 0.17.1 ; la partie écran suit dans la même version). Journal commun, fiches Connexion `source`, secrets jamais renvoyés, même origine pour les écritures, `GET /api/etat` et `GET /api/changelog`. Jamais essayé sur la vraie installation.

## État (20/12/2026) — 0.37.0 : serveur de la charte commune. 365 tests verts (hors écrans). Jamais essayé sur la vraie installation.

## Changement (20/12/2026) — 0.37.0 : serveur
- `app/journal.py` devient `app/publication.py` (modèles) ; `app/journal.py` est le Journal commun du socle (signé, jamais retouché), avec `maison.py` et `paperless.py`. Clé de réglage `journal` et `PUT /api/reglages/journal` inchangées.
- `main.py` : `_noter(...)` remplace `base.noter` partout (phrases françaises, origine `ecran` / `automatique` / `externe` par `ContextVar`) ; `_reprendre_ancien_historique` (une clé `gazette-<id>` par ancienne ligne, non annulable) ; annuleurs `reglage` et `restauration` (`_defaire_reglage`, seulement si inchangé) ; `GET /api/etat` ; `GET /api/changelog` ; `DELETE /api/culture` ; essai d'écriture du dossier de données (tâche `ecriture-du-dossier`, tuile `donnees`) ; contrôle de même origine sur toute écriture `/api/` sauf `/api/connexion`.
- `base.py` : `noter` retiré (l'ancienne table `journal` n'est plus écrite, encore lue par `fiches_remises_a_zero` et pour la reprise) ; `anciennes_lignes()`.
- Fiches Connexion : `banque-inspiration` et `top5-culturel` (`source`) ; `reglages` sur `larousse`, `ia-pc`, `douze-points` ; gestes sur `carnet` et `paperless`. Guides Ollama et Douze points : plus d'adresse affichée.
- `rendu_eurovision.py` : logo plein dans le badge, affiche entière au bandeau (hauteur lue dans l'image, au plus 40 px de plus), titre du bandeau d'une seule taille calculée.
- Paperless 0.16 : PDF de même empreinte relié, pas renvoyé (les tests de renvoi font varier le PDF).
- Relecture d'Ultron (G2 à G10, G14) : voir CHANGELOG 0.37.0. Reprise de l'ancien historique en fond par lots (clé = numéro + geste + date + texte) ; `_corriger_coquille_ont` (marque `corr_ont_0370`) ; une fiche « Wikipédia » ; `_dh` pour les dates ; même origine aussi sur « Vérifier » ; `AJUSTER_TITRE` (titre du bandeau mesuré) ; pyflakes en CI.
- Tests : `tests/test_serveur_0370.py` (34), `tests/journal_aide.py`.
- **Jamais essayé sur la vraie installation** : la reprise de l'ancien historique réel, les écritures sur le NAS (essai du dossier de données), le contrôle de même origine derrière le proxy de l'Anneau (en-têtes `Sec-Fetch-Site` / `Origin` réels), la correction de « Nos amis on des secrets » sur la vraie valeur enregistrée, la reprise en fond sur le vrai historique, le titre du bandeau mesuré avec la vraie affiche, l'interface (autre agent).

> **0.36.0 (19 décembre 2026)** : listes repliables (socle 0.15.0) — `Repliable` dans À traiter, Livrets, Archives, Réglages, Livret (page 2, chronologie) et Eurovision (duos) ; liste complète dans CHANGELOG. Jamais essayé sur la vraie installation : l'affichage sur PC et iPhone réels.

> **0.35.2 (18 décembre 2026)** : Prêt pour Immich 4 — recherches Immich en forme structurée (`filter`, `cursor`), valable en 3.4 et en 4.0. Jamais essayé sur la vraie installation.

## État (18/12/2026) — 0.35.2 : recherches Immich par curseur. Jamais essayé sur la vraie installation.

## Changement (18/12/2026) — 0.35.2 : Immich 4
- `immich.py` : `_chercher(filtre)` envoie `{"filter": {…, "type": {"eq": "IMAGE"}, "trashedAt": {"eq": null}}, "size": 250}` puis `"cursor": nextCursor` jusqu'à `nextCursor` nul (8 pages au plus). `photos` : `personIds {all}` + `takenAt {gte, lt}` ; `toutes` : `personIds {all}` ; `scandales` : `personIds {all}` + `tagIds {any}` ; contexte d'une photo (membres d'un album) : un appel, `albumIds {any}`, `size` ECHANTILLON, sans curseur. Ne jamais mêler un champ à plat (`page`, `personIds`, `withDeleted`…) à `filter` : 400.
- Tests : `tests/test_immich_curseur_0352.py` ; `verifier_recherche` et `_faux_immich(taille_page=)` dans `tests/test_recidive.py`.
- **Jamais essayé sur la vraie installation** : Immich 3.4.3 réel (le schéma `filter` existe depuis la 3.2), Immich 4.0.0.

> **0.35.1 (17 décembre 2026)** : Archives — un numéro approuvé dont Gazette n'a plus le séjour (repris par Registre, ou retiré par l'ancienne voie de HA) passe aux Archives d'après le séjour de Registre, sinon la date de l'édition. Jamais essayé sur la vraie installation.

## État (17/12/2026) — 0.35.1 : Archives avec séjour de Registre. Jamais essayé sur la vraie installation.

## Changement (17/12/2026) — 0.35.1 : Archives
- `main.py` : `_sejour_registre(p, du, registre_id)` (Registre relié d'abord, sinon `registres_de_personne` + `_registre_pour` à l'arrivée seule ; annulé jamais) ; `_archives` s'en sert pour la Gazette (fiche sans séjour de Gazette) et pour chaque Récidive (séjour absent), puis, pour une Récidive, la date de l'édition (`sejour_du` comme début et fin).
- Tests : `tests/test_archives_0351.py`.
- **Jamais essayé sur la vraie installation** : la Récidive réelle qui restait dans Livrets doit passer aux Archives dès la mise à jour (rien à faire) ; son rangement dans Paperless suit les règles habituelles des Archives.

> **0.35.0 (13 décembre 2026)** : contrat 4 — « À traiter » lu par l'Anneau (`GET /api/maison/a-traiter`, maison.py 0.12.0). Jamais essayé sur la vraie installation.

## État (13/12/2026) — 0.35.0 : contrat 4, nombres « À traiter » lus par l'Anneau. Jamais essayé sur la vraie installation.

## Changement (13/12/2026) — 0.35.0 : contrat 4
- `main.py` : `TUILES_A_TRAITER` (id du DOM, clé de `a_traiter()`, libellé), `_tuiles_a_traiter()` (même calcul que `route_a_traiter`, y compris `relire_douze_points()`), `A_TRAITER = maison.monter_a_traiter(...)` juste après `monter_services`, middleware `_oublier_a_traiter` (POST/PUT/PATCH/DELETE réussis → `A_TRAITER.oublier()`). Si une tuile est ajoutée à l'écran, l'ajouter à `TUILES_A_TRAITER` (id = clé avec tirets).
- Écran : `ATraiter.svelte` (id sur chaque tuile, `<AllerALaTuile>`, `?tuile=` ouvre la liste) ; `App.svelte` ignore ce qui suit « ? » dans l'adresse.
- Tests : `tests/test_a_traiter.py`, `test_ecran.py::test_a_traiter_ouvert_sur_une_tuile_par_l_anneau`.
- **Jamais essayé sur la vraie installation** : la lecture par le vrai Anneau (clé `ANNEAU_CLE`), le défilement sur la tuile depuis l'Anneau.

> **0.34.1 (12 décembre 2026)** : « Supprimer cette édition » (édition de La Récidive pas approuvée, avec case pour retirer aussi le séjour) ; une annonce Registre `annule` ou `test` supprime les éditions pas approuvées du séjour. Jamais essayé sur la vraie installation.

## Changement (12/12/2026) — 0.34.1 : édition en double
- `main.py` : `_sejour_de_edition`, `_sejour_retirable(ed)` (possible sauf édition approuvée du séjour ou Gazette approuvée de son premier séjour), `DELETE /api/recidives/{rid}` (`supprimer_edition`), `_retirer_editions_registre` (appelée par `registre_sejour` avant la branche `repris`, seulement à la transition vers `annule` / `test` ; une version rejouée est sortie avant), `_menage_sans_sejour` (extrait de `_apres_annulation`), `_rafraichir_numeros(pid, sauf=)`. `GET /api/recidives/{id}` et À traiter portent `sejour_retirable`.
- Écran : `lib/SupprimerEdition.svelte` (confirmation en place, case « Retirer aussi le séjour »), montée dans `Recidive.svelte` et `ATraiter.svelte`. Pas compilée ici (pas de node) : à vérifier par la CI.
- Tests : `tests/test_registre_0341.py`, `test_ecran.py::test_supprimer_cette_edition_0341`.
- **Geste à faire chez Julien** : supprimer l'édition « La Récidive N° 3 » en double (séjour du 7 déc., à relire) — À traiter › « La Récidive : éditions à relire » › « Supprimer », cocher « Retirer aussi le séjour du 7 déc. » ; l'édition approuvée (10 au 11/12, Paperless) n'est pas touchée.
- **Jamais essayé sur la vraie installation** : le bouton et la case (interface non compilée ici), le retrait d'un séjour passé issu de HA, l'effet sur les vrais numéros à venir.

> **0.34.0 (12 décembre 2026)** : Registre 0.7 — séjours `repris` (aucun effet de bord, liés aux journaux approuvés), séjours `test` (hors du compte), numéro du prochain journal choisi, journaux parus, `capacites` dans `/health`. Jamais essayé sur la vraie installation.

## Changement (12/12/2026) — 0.34.0 : contrat Registre 0.7
- `main.py` : `CAPACITES` (`/health`). `registre_sejour` : `repris` → `poser_registre(repris=True)` puis `_lier_invites` seulement (retour avant tout le reste) ; `test` → `ids[nom]["test"]` (vrai si tous les lits de l'invité sont test) → `invites.test` ; si `test` change : `_rafraichir_numeros(pid)` (saute les séjours test et les journaux approuvés). `_suite_sejour` : un invité `test` n'a ni fiche créée ni préparation. `/api/livrets` et `modifier_personne` sautent aussi les séjours test.
- Numérotation : `_numero_et_precedent` compte `sejours_de(pid, comptables=True)` (sans les test) et passe par `_compte` / `_pivot`. Pivot = (arrivée, numéro) : pour les séjours arrivés à cette date ou après, n = numéro du pivot + séjours comptables arrivés depuis. Numéro choisi (table `prochain_choisi`, clé = identifiant carnet) = pivot provisoire sur `_cible` (premier séjour comptable pas fini dont le journal n'est pas approuvé). `_consommer_choix` (appelé par `approuver` et `approuver_edition`, seulement pour une NOUVELLE approbation, jamais un essai) retire le choix et enregistre le pivot sur la fiche. `sejours_a_venir_de_chambre` et `recidives_orphelines` ne regardent pas `test` : un séjour test n'est jamais « disparu », donc aucun ménage.
- Liens : `_lier_journaux(p)` (appelé à chaque annonce et à chaque approbation) renseigne `registre_id` des journaux approuvés ; `_registre_pour` (même arrivée, départ ± 1 jour). `_fiche_de_carnet` : fiche par identifiant carnet, sinon par le nom d'un séjour Registre (lecture seule). Le `PUT …/prochain` n'écrit jamais l'identifiant carnet sur une fiche (fiche liée par identifiant exact seulement ; sinon le choix attend dans `prochain_choisi`) ; « gazette » avec Gazette déjà approuvée : 409.
- Routes : `GET/PUT /registre/personnes/{id}/prochain`, `GET /registre/personnes/{id}/journaux`, `GET /registre/journaux/{cle}.pdf`.
- Tests : `tests/test_registre_034.py`.
- **Jamais essayé sur la vraie installation** : Registre 0.7 réel (annonces `repris`/`test`, lecture de `capacites`), liens avec les vrais journaux approuvés et les vrais séjours de HA (convention des dates de fin de Gazette : tolérance d'un jour supposée, non vérifiée sur les données réelles), PDF relayé par `/registre/journaux/{cle}.pdf` (Chromium absent des tests), numéro choisi sur une vraie fiche en préparation (IA, Immich), migration de la base de service.
- Point ouvert : un choix posé avant que la fiche porte l'identifiant carnet n'est appliqué qu'une fois la fiche liée (une annonce normale de Registre la lie) ; `/ha/sejour` n'est pas touchée (fermée en service).

> **0.33.1 (12 décembre 2026)** : texte d'impression sans « à venir » ; garde du socle 0.12.5, une adresse `/api`, `/ha`, `/externe` inconnue répond 404 (audit « 20 signes »). Jamais essayé sur la vraie installation.

## État (11/12/2026) — 0.33.0 : séjours de Registre. Jamais essayé sur la vraie installation.

## Changement (11/12/2026) — 0.33.0 : Registre
- `main.py` : `ha_sejour` fermée si `cfg.porte_ha_sejours` faux (410 ; `GAZETTE_PORTE_HA_SEJOURS`, défaut vrai dans `Config` pour les tests, faux en service par `charger`) ; fin de l'ancien `ha_sejour` déplacée dans `_suite_sejour(sid, du, fin)` (fiche d'après carnet, Gazette ou Récidive en préparation). Section « Registre » : `registre_sejour` (`PUT /registre/sejours/{rid}`, `_jeton_commun`) — table `registre_sejours`, groupes (chambre, arrivée) touchés (ancien et nouveau), `base.registre_groupe` → `poser_sejour(…, heuristique=False)` ou `retirer_sejour`, puis `_apres_annulation` et `_sejours_vers_carnet` par chambre (avant capturé AVANT tout changement : un séjour déplacé garde son numéro), puis `_suite_sejour`. `registre_journal`, `registre_journal_pdf` (lecture seule ; `_journal_d_invite` n'appelle jamais `_edition_du_sejour`, qui crée). `_essai_registre`, fiche « registre ».
- `base.py` : table `registre_sejours`, `registre_sejour`, `poser_registre`, `registre_groupe`, `retirer_sejour` ; `poser_sejour(heuristique=)` ; fiche retrouvée par `carnet_personne_id` avant le nom.
- Tests : `tests/test_registre_033.py`. Le PDF relayé n'est pas essayé dans les tests (Chromium).

## État (02/12/2026) — 0.32.3 : « En tête » aligné sur les n° 1 des deux podiums. Jamais essayé sur la vraie installation.

## Changement (02/12/2026) — 0.32.3 : grille des podiums
- `rendu_eurovision.f_page2` : `div.votes` > `div.r` (en-tête `.t`) ; grille `repeat(3,1fr) 8px repeat(3,1fr)`, `gap 4px` (= 3 marches de 4 px de chaque podium + 16 px de `.deux`) : libellé colonne 1, Chez nous colonne 2 (`.g`), En Europe colonne 6 (`.d`). Si l'espacement de `.podium` ou `.deux` change, changer cette grille aussi.

## Avant : 02/12/2026 — 0.32.2 : « En tête » transposé (colonnes Chez nous / En Europe, lignes Jury / Public). Jamais essayé sur la vraie installation.

## Changement (02/12/2026) — 0.32.2 : tableau transposé
- `rendu_eurovision.f_page2` : `lignes` (une `<tr>` par vote de `colonnes`), en-tête `En tête · Chez nous (classe rose) · En Europe` ; CSS : en-têtes bleu nuit, `.votes thead th.rose` en rose.

## Avant : 02/12/2026 — 0.32.1 : page 2 de Good Evening Europe!, « En tête » en tableau. Jamais essayé sur la vraie installation.

## Changement (02/12/2026) — 0.32.1 : « En tête » en tableau
- `rendu_eurovision.f_page2` : bloc `data-bloc="votes"` devenu `<table class="votes">` (thead : En tête / Jury / Public ; tbody : Chez nous, En Europe) ; CSS `.votes` refaite (largeur fixe, première colonne 28 %, traits).
- Tests : `test_eurovision.py::test_en_tete_en_tableau_0321`.

## Avant : 29/11/2026 — 0.32.0 : « Vérifier dans Paperless » et « Renvoyer les disparus » (socle 0.12.4). Jamais essayé sur la vraie installation.

## Changement (29/11/2026) — 0.32.0 : numéros disparus de Paperless
- `main.py`, juste après `_etats_paperless` : `_tri_disparus()` → (à renvoyer : originaux disparus sans copie vivante ; à retirer : renvois disparus et originaux dont une copie vit) ; `POST /api/paperless/verifier` (`FileEnvois.verifier_ranges`) ; `POST /api/paperless/disparus/renvoyer` (retirés → `abandon` avec une note ; à renvoyer → `remettre`, puis `_relancer_paperless`). `_etats_paperless` : « disparu ».
- `Reglages.svelte` : bouton, bloc `data-bloc="disparus"`, ligne « disparu de Paperless » ; `Archives.svelte` : pastille « Disparu de Paperless ».
- Tests : `tests/test_disparus_032.py`.

## État (29/11/2026) — 0.31.7 : titres envoyés à Paperless bornés à 100 octets (dossier chiffré du Synology, ~143 octets par nom) ; Eurovision sans numéro redit. Jamais essayé sur la vraie installation.

## Changement (29/11/2026) — 0.31.7 : titres Paperless courts
- `main.py`, section « 0.30 : Paperless » : `TITRE_PAPERLESS_OCTETS` (100), `borner_titre(base, suffixe)` (base coupée au mot + « … », suffixe gardé), `_titre_euro_paperless` ; appliqués dans `_paperless_element`, au renvoi et au titre de secours « (clé) » de `mettre_en_file_paperless`. `paperless.py` (socle) inchangé : la borne pourrait y monter pour Dîme (noté au coffre).
- Pourquoi 100 : l'export de Paperless nomme `AAAA-MM-JJ <titre>-thumbnail.webp` (+26 octets) dans `coffre-paperless`, sur le volume chiffré (eCryptfs).
- Tests : `tests/test_titres_paperless_0317.py`.

## Avant : 28/11/2026 — 0.31.6 : erreurs d'albums Immich et de note de préparation journalisées ; `paperless.py` du socle 0.12.3.

## Changement (28/11/2026) — 0.31.5 : sujets interdits, plus de passage en silence
- `main.py` : `_MANQUES` (ContextVar posée par `garde`, une liste par demande ; les routes synchrones la reçoivent par copie du contexte) et `_manque(texte)` ; en-tête `ENTETE_FILTRE` (`X-Gazette-Filtre-Incomplet`, texte encodé par `quote`) posé par `garde` si la liste n'est pas vide. `_interdits_carnet` : 401/503 avec carnet réglé → `_manque` ; 404 → rien. `_interdits_de(p)` : identifiant carnet absent et `_liste_carnet_absente()` → `_manque`. `_interdits_du_numero` : liste de carnet absente avec des photos à identifiants → `_manque` ; photo `contexte.incomplet` (et pas `retiree`) → `_relire_contexte` (Immich relu ; encore incomplet → `HTTPException(503)`).
- `immich.py` : `contexte` rend `incomplet: True` si `_gens` échoue (journal `log.warning`) ; les erreurs d'albums restent « pas d'albums » (heuristique, pas la photo elle-même).
- Écran : `lib/avertissement.svelte.js` (`filtre`, `noterFiltre`, `fermerFiltre`), `lib/api.js` appelle `noterFiltre` sur chaque réponse, bandeau dans `App.svelte` au-dessus de la page. `Services.svelte` (commun) a son propre `fetch` : il n'appelle aucune route qui filtre.
- Tests : `tests/test_filtre_0315.py`, `test_ecran.py::test_bandeau_filtre_incomplet_0315`. Jamais essayé sur la vraie installation : carnet arrêté pendant une Récidive, clé Immich sans `person.read`.

## Changement (27/11/2026) — 0.31.4 : séjour annulé, la fiche part
- `_apres_annulation` : plus aucun séjour → Gazette approuvée gardée ; sinon si `base.recidives(pid)` ou `sejours_avant` → `remettre_livret` (fiche gardée) ; sinon `supprimer_personne` + note « fiche et Gazette supprimées » (geste `fiche`). Séjour raccourci : (personne, arrivée) inchangé, rien de disparu.
- `Base.fiches_remises_a_zero` + `main._menage_remises_a_zero` (au démarrage, après `_menage_orphelines`) : critère = livret `a_preparer` à `contenu` vide, aucun invité ni Récidive, `sejours_avant` 0, ligne de journal « Gazette remise à zéro ».
- `Livret.svelte` : branche `contenu && !contenu.une` (pas préparée : « Préparer la Gazette », « Supprimer la fiche », relectures `suivre`). `Livrets.svelte` : texte de confirmation de « Séjour annulé ». **Jamais essayé sur la vraie installation.**

## Changement (27/11/2026) — 0.31.3 : un renvoi attend 2 minutes
- `main.DELAI_RENVOI_S` (120) : `paperless_renvoyer` pose `prochain_essai = horloge() + délai` sur le renvoi (par `FileEnvois._modifier`, `paperless.py` du socle inchangé) et lance un `threading.Timer(délai + 1, tour_paperless)` (pas en mode synchrone) ; délai 0 = départ immédiat (tests anciens). `GET /api/paperless` : `part_dans` (secondes) par élément `attente`. `Reglages.svelte` : « part dans … », relecture toutes les 5 s tant qu'un élément est `attente`/`parti`. Clé d'un renvoi à la seconde : un renvoi annulé puis refait dans la même seconde retrouverait l'ancien (sans effet en vrai, confirmation en deux touchers). **Jamais essayé sur la vraie installation.**

## Changement (27/11/2026) — 0.31.2 : annuler un envoi, renvoi confirmé
- `POST /api/paperless/{cle}/annuler` (`FileEnvois.abandonner`, sous `_PAPERLESS_VERROU`, seulement `attente`) ; `GET /api/paperless` ne liste plus les `abandon` ; `paperless_renvoyer` refuse (409) un renvoi si un `<clé>-renvoi-…` est `attente`/`parti`. `Reglages.svelte` : bouton Annuler, confirmation de Renvoyer (`aConfirmer`), `geste` (un à la fois). **Jamais essayé sur la vraie installation.**

## Changement (27/11/2026) — 0.31.1 : étiquette du journal dans Paperless
- `main.ETIQUETTE_JOURNAL` (gazette → « Gazette », recidive → « La Récidive », eurovision → « Eurovision ») ajoutée en tête des `etiquettes` de `_paperless_element`.
- `_etiqueter_ranges` (appelée par `tour_paperless`) : éléments `range` sans l'étiquette du journal → `POST /api/documents/bulk_edit/` `{documents, method: add_tag, parameters: {tag}}` par journal (par `client._appel`, `paperless.py` du socle inchangé) ; clés faites dans `<données>/paperless-etiquetes.json`. **Jamais essayé sur la vraie installation.**

## Changement (27/11/2026) — 0.31.0 : « Du nouveau dans les souvenirs » (Sillage ≥ 0.26)
- `app/sillage.py` : `_lire_nouveautes_http` (GET `/externe/nouveautes?personne=&depuis=`), `Sillage.nouveautes` → `{lignes (4 au plus), autres_photos}` ; injectable par `ETAT["sillage_nouveautes"]` ; `tests/conftest.py` coupe le réseau par défaut.
- `main._preparer_recidive` : lecture best-effort avec `depuis` = `precedent.jusqu_au` (sinon `du`) ; colonne `recidives.souvenirs` (JSON, liste vide ou un élément).
- `rendu_recidive._souvenirs` (page 3, bloc `.souv`, `data-bloc="souvenirs"`, entre la note et les rumeurs).
- Tests : `tests/test_souvenirs_031.py`. **Jamais essayé sur la vraie installation.** Aucune variable de stack ajoutée (`GAZETTE_SILLAGE_URL` existe).

## Changement (21/11/2026) — 0.30.0 : rangement dans Paperless (socle 0.12.0)
- `app/paperless.py` et `tests/faux_paperless.py` : copies du socle 0.12.0 (`python3 ../socle/tools/diffuser_maison.py --paperless .`), jamais retouchées.
- `config.py` : `paperless_url` (`GAZETTE_PAPERLESS_URL`, défaut `http://paperless:8000`), `paperless_jeton` (`GAZETTE_PAPERLESS_JETON`).
- `main.py`, section « 0.30 : Paperless » (juste avant `SERVICES`) : `etiquette_personne` (homonyme dans carnet → année), `_paperless_element` (clé `gazette-<pid>` / `recidive-<rid>` / `eurovision-<eid>`, source, titre, date, étiquettes ; None pour un essai), `_pdf_pour_paperless` (PDF de lecture refait), `mettre_en_file_paperless` (renvoi : clé `…-renvoi-<horodatage>`, titre suffixé), `tour_paperless` (verrou : un tour à la fois), `vers_paperless` (appelé par les trois approbations), `_etats_paperless` (pour Archives et « anciens »). `cycle` crée `ETAT["paperless"]` et `ETAT["paperless_file"]` (injectables : `paperless_transport`, `paperless_dormir`) ; `_boucle_carnet` appelle `tour_paperless`. Fiche Connexion `paperless` (`_essai_paperless`). Routes `GET /api/paperless`, `POST /api/paperless/anciens`, `POST /api/paperless/{cle}/renvoyer`, `POST /api/paperless/{cle}/rechercher` ; `/api/archives` gagne `paperless` par numéro et `paperless_relie`.
- Écrans : section « Paperless » de `Reglages.svelte`, pastille dans `Archives.svelte`. Démo : faux Paperless (`tools/demo.py`).
- Tests : `tests/test_paperless_030.py` (10), `test_ecran.py::test_reglages_paperless`, `IDS` de `test_fiches_connexion.py`. **Jamais essayé sur la vraie installation.**
- Variables de stack ajoutées : `GAZETTE_PAPERLESS_URL`, `GAZETTE_PAPERLESS_JETON`.
- Compte Paperless « gazette » : Document, Tag, DocumentType : Add et View ; règle « Propriétaire » de Paperless limitée au dossier d'arrivée et au courrier (sinon Gazette ne retrouve pas ses envois). Voir le coffre : « Paperless – Gazette et Dîme — dossier ».

## Changement (20/11/2026) — 0.29.0 : fiches « Connexion » communes (contrat 3, socle 0.11.0)
- **0.29.1 (20/11/2026)** : copies communes du socle 0.11.1 (titre « Pour le relier » quand le réglage est dans l'appli).
- `app/maison.py` recopié du socle 0.11.0 (contrat 3) et `frontend/src/lib/services/{Services,FicheService}.svelte` (copies signées : ne jamais les retoucher ; `python3 ../socle/tools/diffuser_maison.py .` pour les refaire). `pages/Services.svelte` retiré ; `App.svelte` monte l'écran commun (`etiquette="Gazette"`, `lectureSeule`).
- `main.py`, section « fiches Connexion » (juste avant `/api/reglages`) : `SERVICES` (ids `wikipedia-fr`, `wikipedia-en`, `wikidata`, `larousse`, `home-assistant`, `carnet`, `immich`, `ia-pc`, `douze-points`, `sillage`), essais `_essai_*` (légers, sans écriture), guides `_guide_*` (réglages lus : pages gardées, dernier appel de HA, contacts lus, envois en attente, soirées lues, dernière erreur nettoyée par `_propre`) ; `_guide_ia` = `ollama.guide` complet + second modèle (`_ia_etat`) + dernière erreur. `maison.monter_services` après la garde (seul `@app.middleware`). `ha_sejour` appelle `SERVICES.noter("home-assistant", …)` ; `_vers_carnet` pose `carnet_derniere_ecriture` (réglage, ISO) après un envoi accepté → `derniere_ecriture` de la fiche carnet.
- `sources.py` : `Sources.ESSAIS`, `sonder_une(nom, delai)` ; `sonder()` l'appelle pour chaque source. `ollama.guide` gagne `terminal` et `note` ; « Vérifier les sources » → « Connexion › IA du PC › Vérifier ».
- Larousse « pas relié » = coupé dans Réglages › Le journal (pas une variable de la stack : le texte de `reglage` le dit). Rendu PDF → `GET /api/reglages` champ `rendu.polices`, section « Rendu PDF » de `Reglages.svelte`.
- **À retirer à la version suivante** : `GET /api/connexion/etat`, `POST /api/connexion/verifier` (et les tests qui les lisent : `test_api`, `test_eurovision`, `test_recidive`, `test_second_modele`).
- Tests : `tests/test_fiches_connexion.py` (le registre est remis à vide à chaque test). 234 tests, 48 tests d'écran. **Jamais essayé sur la vraie installation** (ni `ANNEAU_CLE`, ni la lecture par l'Anneau).
- Variable de stack ajoutée : `ANNEAU_CLE` (facultative).

## Changement (20/11/2026) — 0.28.0 : « Good Evening Europe! » (édition spéciale Eurovision)
- `app/douze_points.py` : `DouzePoints` (`soirees`, `journal(sid, version)` contrôle `format` = 1, `image(chemin)`, `sonder`, `etat`) ; `type_image` ; adresse `GAZETTE_DOUZE_POINTS_URL` (`config.douze_points_url`, défaut `http://douze-points:8088`), jeton `MAISON_JETON`. Injectable : `ETAT["douze_lire"]` ; `tests/conftest.py` coupe le réseau.
- `app/eurovision.py` (pur) : `livret` (finale / qualifies), `numero_defaut`, `places`, `ecart_clair`, `rang`, `invite_une`, `haut_palmares` (invité en une retiré, complets seulement), `tirer` / `changer_commentaire` / `commentaires_vus` (2 ou 3, hasard, ≤ 220 signes), `duos_defaut` / `accorder_duos`, `grille`, `images_presentes`, `image_une`. Tous les calculs viennent du journal de Douze points.
- `app/rendu_eurovision.py` : `donnees(numero, titre, images, duo_image)`, `document(g, mode)` ; pages finale (`page1`, `f_page2..4`) et demi (`page1`, `q_page2..4`), polices de La Récidive, `rendu.AJUSTER`/`pdf`/`mesurer` réutilisés.
- Base : table `eurovisions` (une ligne par soirée, `essai` à part ; `journal` = version lue, `version_dispo`, `images` {sorte: gardée}, `duos`, `commentaires`, `refuses`, `valides`, `carnet`). Images figées copiées dans `/data/eurovision/<soirée>/<version>/<sorte>.img` ; aperçus Immich comme La Récidive.
- `main.py`, section « 0.28 » : `relire_douze_points` (À traiter, pause 30 s ; `_boucle_carnet` toutes les 10 min ; rien si le type est éteint), `_champs_journal_euro`, `_nouvelle_version` (jamais pour une demi), routes `/api/eurovisions…` (lecture, PUT, `tirer`, `image`, `photo`, `apercu`, `pdf`, `mesure`, `approuver`, `refaire`, `ignorer-version`), `/api/eurovision/relire`, `/api/eurovision/soirees`, essais (`POST /api/essais {journal: eurovision, soiree_id}`), Archives, À traiter (`eurovisions`, `eurovision_versions`), Connexion (`douze_points`), `/ha/etat`. Parution : `_parution_euro` → `_vers_carnet("PUT", "/gazette/personnes/<pid>/parus/eurovision-<soirée>")` ; identifiant = `personne_id` du journal, sinon contact de `carnet_id`.
- Réglages (`journal.py`) : `e_titre` (défaut « Good Evening Europe! ») et `eurovision` (oui/non) — donc dans la sauvegarde de l'Anneau.
- Écrans : `pages/Eurovision.svelte` (`#/eurovision/<id>`), tuiles dans `ATraiter.svelte`, filtre dans `Archives.svelte`, section et Simuler dans `Reglages.svelte`, tuile dans `Services.svelte`. Démo : une finale et une demi simulées.
- Tests : `tests/test_eurovision.py` (règles, API, rendu des 4 pages finale et demi sans débordement, cas chargé), `tests/douze_simule.py`, deux tests d'écran. **Jamais essayé sur la vraie installation** : Douze points 1.9 sur le NAS, adresse `douze-points:8088` dans la stack, visibilité des photos de l'album de la soirée par la clé Immich « gazette », route `parus` de carnet avec `journal: eurovision`, impression réelle.
- Nouvelle variable de stack : `GAZETTE_DOUZE_POINTS_URL` (facultative ; défaut `http://douze-points:8088`).

## Changement (19/11/2026) — 0.27.0 : envois vers carnet 3.1
- `main.py`, section « 0.27 » : `_ids_de_ha` (corps `personnes` de la carte 2.4, identifiant `p-` + 10 hexa seulement), `_sejours_de_chambre`, `_personne_pour_carnet` (identifiant HA > fiche > contact trouvé par nom ; immich), `_corps_sejour`, `_vers_carnet` (PUT/DELETE vers carnet ; réseau, 401, 5xx, 404 « Not Found » → `base.garder_envoi`), `_sejours_vers_carnet` (appelé par `ha_sejour` et `annuler_sejour` : séjours nouveaux ou changés, disparus retirés), `_gazette_vers_carnet` (approbation d'une Gazette → `ecrire_paru` clé `gazette-<1er séjour>`), `compter_scandales` (6 h, réglage `scandales_compte`, envoi complet), `_sans_scandale` (À traiter, sorte d'ignorés `sans_scandale`), `renvoyer_a_carnet`, `_boucle_carnet` (10 min, pas en mode synchrone), routes `POST /api/carnet/envoyer-tout`, `GET /api/carnet/envois`. `_contact` passe d'abord par `carnet.par_identifiant(carnet_personne_id)`. `_envoyer_a_carnet` ajoute `lien`.
- `base.py` : colonnes `personnes.carnet_personne_id`, `invites.carnet_id` / `immich_id` ; table `envois_carnet` (unique méthode + chemin ; un DELETE remplace un PUT en attente) ; `poser_sejour(…, ids)`.
- `carnet.py` : `par_identifiant`, `envoyer` (passe par `_fiche`, injectable) ; `fiche()` garde `eurovision` (carnet 3.1).
- `fiche.py` : `eurovision(prenom, soirees, cible)` (cibles `CIBLES_EUROVISION`, 3 remarques les plus sévères : points puis note), ajouté au texte de `_tirage`.
- Écrans : tuile « Aucune photo « scandale » » (`ATraiter.svelte`), bloc « Envois vers carnet » (`Reglages.svelte`).
- Tests : `tests/test_carnet_031.py`. Jamais essayé sur la vraie installation. Demande carnet 3.1 (sinon les envois restent en attente, rien ne casse).

## Changement (18/11/2026) — 0.26.0
- `banque` : sorte `courrier` (`lettre()` coupe sur « ::: », `MAXI_SIGNE`, `MAXI_REPONSE`, `pour_ia` au format à étiquettes) ; `recidive_banque` rend des {lettre, signe, reponse} gardés dans `propositions_courrier` ; `_banque_rendue` compare une lettre par son texte ; `_avec_banque` dans `/courrier`. Chats remplacés par des chiens (banque, exemples IA, fiche, prompt).

## Correctif (18/11/2026) — 0.25.1
- `banque.lire` : `_section` accepte un titre sans « # » ; ligne sans puce sous une section = élément, sauf `_bavardage` ; `_reparer_prenom` (double espace → {prenom} pour `EXIGE_PRENOM` = rumeur, titre) ; `mesurer` écarte « sans {prenom} ». `rendre` : élision qu'/que, d'/de devant le prénom.

## Dernier changement (18/11/2026) — 0.25.0 : bouton IA qui lance tout, mot jamais répété, banque d'inspiration
- `app/banque.py` : lecture du fichier (`lire`, sections ou « sorte | texte », puces/numéros/guillemets retirés, balises mal écrites corrigées), `mesurer` (longueurs `MAXI` mesurées avec un prénom de 10 lettres), `rendre` (balises ; None si {il}/{e} sans genre), `pour_ia`, `exporter`. Base : table `banque` (`cle` unique = sorte + texte à plat), `banque_ajouter/comptes/tirer/servi/tout/vider`.
- `main.py` : `_mots_parus(_detail)`, `_mot_deja_paru` (409 à l'approbation des deux journaux, jamais pour un essai), `_mot_neuf_recidive` (GET d'une édition sans mot dont le défaut a paru), `_banque_rendue`, `_avec_banque` (ajouté au texte `fiche` envoyé à l'IA : titres, rumeurs, horoscope, droit, mot de la Gazette), routes `/api/banque*`, `/api/recidives/{rid}/banque`, `/api/livrets/{pid}/banque`. `_deja_paru` inclut le mot.
- Écrans : `Recidive.svelte` (`proposerTout` lance tout et met `revoir`, `piocher`, boutons « Banque », alerte « déjà paru ») ; `Livret.svelte` (« Banque » sous le mot) ; `Reglages.svelte` (section Banque d'inspiration).
- `banque/` : fichier de départ (4000 textes) et prompt ChatGPT/Gemini ; `tools/banque_gen.py` le refabrique à l'identique.

## Correctif (18/11/2026) — 0.24.2
- Courrier : `lettres` ramène lettre/réponse à des phrases entières (`phrases_qui_tiennent`), compte les écarts (`ecarts`) repris dans le message d'erreur de `Ollama.courrier` ; `genre_devine` (ignore le « il » impersonnel, `IMPERSONNEL`) remplace `\b(elle|il)\b` dans `lettres` et `nettoyer`. `ollama.MODELE` par défaut : mistral-nemo.
- Contexte Immich : `tous`, `sur_photo` ; un contexte sans `tous` est relu (`_preparer_recidive`, `_contexte_photo`, et `GET /api/recidives/{rid}` pour une édition pas approuvée). Légende de gabarit : `R.legende(photo)` nomme `sur_photo` ; `R.est_gabarit` reconnaît l'ancien et le nouveau gabarit (remplace les `!= R.legende(x)`). Écrans : `ctxTexte` affiche `tous` (Récidive et Livret). `consigne` : ligne « au moins trois propositions mettent en scène … ».

## Correctif (18/11/2026) — 0.24.1
- « Pas commencé » = `du > aujourd'hui` ou (`du = aujourd'hui` et `jusqu_au > aujourd'hui`) dans `poser_sejour`, `retirer_sejours`, `sejours_a_venir_de_chambre` ; `annuler_sejour` refuse seulement `du < aujourd'hui` ; bouton affiché dès `s.du >= aujourdhui`. Tests `test_jour_d_arrivee_*`.

## Changement (18/11/2026) — 0.24.0 : séjour annulé encore proposé, plus de « Nouvelle fiche », simuler depuis carnet
- `base.poser_sejour` : en plus des séjours qui chevauchent, retire ceux de la même chambre pas encore commencés et arrivant **avant** le séjour annoncé (HA n'annonce que le prochain séjour de la chambre). `ha_sejour` calcule `avant` avant l'écriture : `_apres_annulation` fait le ménage habituel.
- `DELETE /api/sejours/{sid}` (`main.annuler_sejour`) : séjour pas commencé seulement (409 sinon), même ménage ; `base.sejour`, `base.supprimer_sejour`. Écran : bouton discret « Séjour annulé » sur les cartes de `Livrets.svelte` (séjour à partir de demain, date locale), confirmation.
- `main._menage_orphelines()` au démarrage (`cycle`) : `base.recidives_orphelines()` (essai = 0, `sejour_du` > aujourd'hui, aucun séjour de cette personne à cette date) → supprimées, copie `…-avant-menage.db`.
- « Nouvelle fiche » retirée de `Livrets.svelte` (`POST /api/personnes` reste : À traiter et la démo s'en servent).
- Simuler : `Reglages.svelte` cherche dans carnet (`/api/carnet/suggestions`, qui rend `carnet_id`) ; `POST /api/essais {carnet_id}` → `_contact_par_id`, `_fiche_du_contact` (trouver par nom de carnet puis nom HA) ; sans fiche : `base.creer_essai_contact` (nom « … (essai) », nom de carnet en alias pour que `_contact` retrouve le contact, `essai_de` = `ESSAI_GAZETTE` -1 ou `ESSAI_PORTEUR` -2). `supprimer_essai` : une fiche porteuse part avec sa dernière Récidive d'essai ; elle n'est jamais listée comme Gazette d'essai.
- Tests : `tests/test_sejours_024.py`, `test_recidive.test_troisieme_sejour…` passe par une autre chambre (même chambre : le séjour j+10 serait retiré par la nouvelle règle). 224 tests. Jamais essayé sur la vraie installation.

## Changement précédent (18/11/2026) — 0.23.0 : fiche complète d'une personne
- Version retenue le 18/11 (conseil + arbitrages de Julien) : rubriques complètes + pépites, rangées dans **carnet 2.33** (déployer carnet d'abord ; sans lui, tout marche comme en 0.22). Spécification : chantier « Fiche complète » (Gazette 0.23, carnet 2.33, Sillage 0.20).
- `app/fiche.py` (pur) : `charger_rubriques` (contrôle `rubriques_journaux.json`, **copie à l'identique** de celui de carnet ; `tests/test_fiche.py` vérifie son empreinte SHA-256 : si carnet change le fichier, recopier et mettre l'empreinte à jour), `SUGGESTIONS` (exemples par rubrique), `tirer` (3 à 5, jamais parues d'abord, jamais interdits ni « ton »), `pour_ia`, `ton`, `interdits`, `filtrer` (mots ≥ 4 lettres hors `MOTS_VIDES`, prolongements dès 5 lettres), `ranger` (vrac par `MOTS_CLES`, aliments + négation → plats aimés/détestés), `preremplir` (suggestions de carnet si présentes, sinon `suggestions_connues` depuis `connu` et `parus` ; + étapes de Sillage), `jauge`, `proche`.
- `app/carnet.py` : `ErreurFiche(statut, message, ancien)` ; `fiche(personne_id, forcer)` (30 s de mémoire pour l'IA, dernière fiche bien lue gardée dans `reglages` clé `fiche:<personne_id>` → lecture seule si carnet injoignable), `ajouter_pepite`, `modifier_pepite`, `effacer_pepite`, `marquer_parues`. 404 « Not Found » ou 405 = carnet d'avant 2.33 (`ancien`). Injectable : `ETAT["carnet_fiche"]`.
- `app/sillage.py` : `Sillage.etapes(immich_id)` (`/externe/personnes/{immich_id}/etapes`, contrat 1, 60 au plus, 10 min de mémoire) ; adresse `GAZETTE_SILLAGE_URL` (`config.sillage_url`, défaut `http://sillage:8093`), jeton `MAISON_JETON`. Injectable : `ETAT["sillage_lire"]`.
- `app/base.py` : table `tirages` (journal, numero = id de fiche ou d'édition, cible, personne carnet, pépites, propositions, marque_le) ; déclencheurs qui l'effacent avec l'édition ou la fiche ; `remettre_livret` l'efface aussi.
- `app/main.py` : section « 0.23 » — `_fiche_ia`, `_tirage`, `_garder_tirage`, `_interdits_du_numero` (personne + autres invités du même séjour + `contexte.personnes` des photos, cherchés dans carnet par nom), `_filtrer` (422 si tout est écarté), `_marquer_parues` (à l'approbation, pas pour un essai ; date du jour), `_etat_fiche`, routes `/api/fiches…`. `ollama.py` : paramètre `fiche` des consignes (titres, rumeurs, courrier, horoscope, mot, droit). Avec la fiche : `indices_carnet` vide, `_garder_indices` n'écrit plus le texte libre, le mot des hôtes n'envoie plus `journaux`.
- Écran : `pages/Fiche.svelte` (route `#/fiche/<id>?retour=…` dans `App.svelte`), boutons dans `Recidive.svelte` (en-tête et bloc des rumeurs) et `Livret.svelte` (sous le mot). Brouillon `localStorage` clé `gazette-fiche-<id>`.
- Le filtre ne s'applique pas aux aides de la Gazette sur les textes historiques (titres, raccourcir, version journal, traduire) : elles ne parlent pas de la personne.
- Tests : `tests/test_fiche.py`, `tests/carnet_simule.py`, `tests/conftest.py` (aucun test ne sort vers carnet ni Sillage : par défaut carnet « d'avant 2.33 »), trois tests d'écran. 206 tests. Jamais essayé sur la vraie installation.

## Changement plus ancien (18/11/2026) — 0.22.0 : régénérer avec un second modèle
- Choix de Julien du 18/11 : premier jet avec le modèle de la stack (`GAZETTE_OLLAMA_MODELE`, **mistral-nemo**) ; « Autres propositions (qwen) » redemande la même chose au second modèle, **qwen2.5:14b** (essai du 18/11 : plus sage, plus lent, 2 titres sur 5 retenus en Récidive).
- Réglage `modele_second` dans `journal.CHAMPS`/`DEFAUTS` (défaut « qwen2.5:14b », vide permis = bouton caché, `[\w.:/-]*`) : donc dans `/api/reglages`, la sauvegarde de l'Anneau et la restauration. Pas de variable de stack, homelab inchangé.
- `ollama.py` : `modele: str | None = None` sur `proposer`, `rumeurs`, `courrier`, `horoscope`, `gazette` (et `_demander`, `_brut`) ; `sonder(second="")` ajoute `second`, `second_present` et une phrase au détail, `ok` ne dépend que du modèle habituel.
- `main.py` : `_modele_demande(corps)` (`"second": true` strict → réglage ; vide → 400), `_ia_etat()` (état + `modele_second`, ligne « Second modèle » dans `guide.reglages`) ; les 7 routes IA rendent `modele` ; `GET /api/livrets/{pid}` rend `ia: {modele, modele_second}`, `GET /api/recidives/{rid}` le rend dans `ia`.
- Écran : `lib/AutresIa.svelte` (modèle utilisé + bouton, nom court par `format.nomCourt`), utilisé dans `IaBloc.svelte` (prop `second`), `Livret.svelte` (légende de la photo) et `Recidive.svelte` (titres, rumeurs, courrier, horoscope, droit de réponse ; `bis()` : un clic passe un événement, d'où `=== true`). `Element.svelte` et `FicheForm.svelte` n'affichent pas de propositions : inchangés. Le modèle utilisé n'est connu que pour les propositions demandées depuis l'ouverture de la page (pas gardé en base).
- Tests : `tests/test_second_modele.py`, deux tests d'écran. Jamais essayé sur la vraie installation.

## Changement plus ancien (18/11/2026) — 0.21.0 : santé des tâches de fond (socle 0.9.0)
- `app/maison.py` 0.9.0 recopié (ne pas retoucher). `main.cycle` déclare `preparation` et `recidive` (« demande ») et lance `maison.planifier_copie("gazette", [<data>/gazette.db], <data>/copies, "01:10")` (tâche asyncio annulée à l'arrêt, avant la fermeture de la base). `_ouvrier` passe par `_preparer_suivi(tache)` : un tour de `maison.TACHES` par préparation, `_PreparationRatee` (avalée aussitôt) quand le livret ou l'édition garde une erreur ; les autres exceptions repartent vers le `except` de l'ouvrier comme avant. Mode `synchrone` (tests, démo) : non suivi.
- `/health` fusionne `maison.sante(request, jeton_commun=maison.jetons(), session_ok=...)` dans les deux réponses (normale et de repli). Un seul worker uvicorn (registre en mémoire).
- Tests : `tests/test_sante_taches.py`. Jamais essayé sur la vraie installation (ni la copie de nuit, ni la remise en place d'une copie).

## État (23/11/2026) — 0.30.2 : listes déroulantes lisibles en sombre (`frontend/src/app.css`, bloc « Listes déroulantes (socle 0.12.2) » : `select option, select optgroup` aux couleurs `--popover`). Jamais essayé sur la vraie installation.

## État (22/11/2026) — 0.30.1 : barre d'onglets collée en bas sur iPhone (`App.svelte`, classes du socle 0.12.1 : `fixed inset-x-0 bottom-0 … pb-[calc(0.375rem+env(safe-area-inset-bottom))]`, `md:right-auto md:justify-start`). Jamais essayé sur la vraie installation.

## État (17/11/2026) — 0.20.3 (vérification de l'IA réparée pour un modèle sans étiquette ; marche à suivre de l'IA du PC dans Connexion ; tuile corrigée en 0.20.1 ; La Récidive + IA du PC pour les deux journaux + albums Immich + photo et code-barres en page 4 de la Gazette) sur 0.8.0, temps 1 livré + top 5 culturel + journal réglé dans l'appli + texte complet + aide à la place + carnet + réglages sauvegardés par l'Anneau, installé sur le NAS le 14/11 (pas encore de vrai livret)
- Appli complète : fiches, livrets, relecture, aperçu, PDF à imprimer et lecture, À traiter, Connexion, Réglages, porte HA (`/ha/sejour`, `/ha/etat`).
- Moteur essayé en vrai (réseau) sur trois dates maigres du banc (1964, 1983, 1997) : une, brèves, semaine, chronologie, nés et disparus remplis ; rendu PDF contrôlé à l'œil (aucun débordement).
- Top 5 culturel : fichier livré dans `app/donnees/`, remplaçable depuis Réglages (fichier importé gardé dans `/data/culture.csv`) ; prompt de mise à jour annuelle dans `app/donnees/prompt_culture.md` (il nomme les années 2026 et 2027 : à adapter chaque année).
- Texte complet (0.4.0) : rien n'est coupé ; la taille du texte baisse page par page (variable CSS `--k`, script `AJUSTER` de `rendu.py`, plancher 0,84) ; la place est tenue en amont par `BUDGET_P2`, `LONG_P2`, `BUDGET_BREVES` (`regles.py`). Essayé sur six dates (1953, 1964, 1972, 1983, 1988, 1997) : aucun débordement.
- Page trop pleine (0.5.0) : chaque bloc du rendu porte `data-bloc` (`une`, `breve:i`, `p2:i`, `chrono:i`, `musique`, `cinema`, `mot`) ; `window.mesure()` (script `AJUSTER`) rend hauteurs et excès ; `lib/place.js` estime en direct (partie fixe `FIXE` + part proportionnelle aux signes, relevée sur des mesures) et dit quelles propositions tiennent.
- Carnet (0.6.0) : `app/carnet.py` lit `GET /gazette/personnes` de carnet ≥ 2.25 (0.8 : jeton commun `MAISON_JETON` seul) ; `_fiche_depuis_carnet` (main.py) à l'annonce de HA et depuis À traiter ; `a_traiter()` rend `dates` ; `/api/carnet/suggestions` pour `FicheForm`. Tests : carnet simulé (`ETAT["carnet_lire"]`), aussi dans la démo.
- Variables communes (0.7.0, 16/11/2026) : `app/maison.py` (copie du socle, ne pas retoucher) ; `config.charger()` lit `MAISON_PASSWORD` (repli `GAZETTE_PASSWORD`), `MAISON_LECTURE_SEULE` (forçable par `GAZETTE_LECTURE_SEULE`), jeton vers carnet `GAZETTE_CARNET_JETON` puis `MAISON_JETON` ; `main._adresse()` : tuile « Gazette » de l'Anneau (`ANNUAIRE`), repli `GAZETTE_ADRESSE`, réduite à schéma+hôte+port (`config.racine`). Porte `/ha/…` : `GAZETTE_JETON_HA` seul. Tests : `tests/test_maison.py`. (0.8 : les replis sur les anciens noms sont retirés, voir ci-dessous.)
- **Réglages, sauvegarde, restauration et anciens noms retirés (0.8.0, 16/11/2026)** :
  - Réglages d'usage = le journal (`app/journal.py`) : `titre`, `sous_titre`, `lieu`, `lieu_detail`, `chez`, `signature`, `mot_modele`, `accent` (textes) et `larousse` (oui/non). Stockage inchangé : `gazette.db`, table `reglages`, clé « journal » (JSON). `journal.reprendre()` au démarrage (`main.cycle`) : clé absente → ancienne variable si posée (`GAZETTE_TITRE`, `GAZETTE_SIGNATURE`, `GAZETTE_LIEU`, `GAZETTE_LAROUSSE`, table `journal.VARIABLES`), ligne « … repris de … » au journal de l'appli ; clé présente → jamais changée. Pas de `maison.Reglages` ici (la table existait déjà).
  - `GET /api/reglages` (rend `reglages`, `journal`, `champs`, `libelles`) ; `PUT /api/reglages` (refus 400, `journal.valider` contrôle les types) ; `PUT /api/reglages/journal` gardé (422, ancienne adresse).
  - `GET /externe/sauvegarde` (`main.externe_sauvegarde`) : `maison.jetons()` seul, vide → 404 ; réponse `maison.sauvegarde("gazette", __version__, journal, exclus=journal.EXCLUS)`. Le middleware laisse passer `/externe/…` (pas de session), `Cache-Control: no-store`.
  - `GET/POST /api/restaurer` : `maison.lire_sauvegarde("gazette", le, lire=ETAT.get("anneau_lire"))` (Anneau simulé dans les tests et la démo) ; erreurs → `AnneauMuet` (404 rien, 503 injoignable ou jeton refusé) ; application par `journal.valider` (sauvegarde invalide → 422), ligne au journal ; permis en lecture seule. Écran : tuile « Restaurer les réglages » dans `pages/Reglages.svelte`.
  - Nettoyage : `config.charger()` lit `maison.mot_de_passe()` seul, `maison.jeton_a_envoyer()` seul (carnet) ; `main._adresse()` = annuaire seul (sans tuile : liens relatifs) ; `Config` n'a plus `titre`, `signature`, `lieu`, `larousse`, `adresse`, `imprimante`. Variables encore lues : `MAISON_PASSWORD`, `MAISON_JETON` (+ `MAISON_JETON_ANCIEN`, `MAISON_ANNEAU_URL` par le module), `MAISON_LECTURE_SEULE`, `GAZETTE_LECTURE_SEULE`, `GAZETTE_JETON_HA`, `GAZETTE_CARNET_URL`, et `GAZETTE_DATA` (posée par l'image, pas la stack).
  - Tests : `tests/test_maison.py` (anciens noms refusés), `tests/test_sauvegarde.py` (reprise, PUT, porte, restauration), écran Restaurer dans `tests/test_ecran.py`.
  - **Déploiement en deux temps** : d'abord la nouvelle image avec la stack actuelle (les réglages sont repris des anciennes variables au premier démarrage), vérifier Réglages, puis la nouvelle stack sans les anciennes lignes (`GAZETTE_PASSWORD`, `GAZETTE_CARNET_JETON`, `GAZETTE_ADRESSE`, et `GAZETTE_TITRE`, `GAZETTE_SIGNATURE`, `GAZETTE_LIEU`, `GAZETTE_LAROUSSE`, `GAZETTE_IMPRIMANTE` s'il y en a). Avant : vérifier que `MAISON_PASSWORD` et `MAISON_JETON` sont bien dans le service gazette de la stack (sinon Gazette ne démarre pas, ou ne lit plus carnet).
  - **Jamais essayé sur la vraie installation** (ni la reprise, ni la collecte par l'Anneau, ni la restauration).
- **La Récidive (0.9.0, 17/11/2026)** : journal à scandale dès le 2e séjour (dossier, dernière section ; décisions du conseil et de Julien le 17/11).
  - `app/recidive.py` (pur : `numero`, `precedent`, `accroche`, `mot_par_defaut`, `legende`, `etaler`, `decennies`, `choisir`, `jours_absence` ; `PLACES = 7`, `ACCENT`), `app/immich.py` (`Immich` : `photos`, `tag_scandale`, `scandales`, `apercu` → `/data/photos/<id>.jpg`, `gardee`, `sonder` ; lecture injectable par `ETAT["immich_lire"]`), `app/rendu_recidive.py` (pages en px CSS, `rendu.AJUSTER`/`pdf`/`mesurer` réutilisés).
  - `main.py` : `_edition_du_sejour(pid, du)` (crée / met à jour / retire l'édition ; None = Gazette ; appelé par `/ha/sejour`, `/api/livrets`, la modification d'une fiche), `_preparer_recidive(rid, completer)` dans la même file que les livrets (tâche `("r", id, completer)`), `_contact(p)` (carnet : genre, immich_id). Routes `/api/recidives…`. `a_traiter()` : `recidives`, `scandales` (ignorer : sorte `scandale`, clé = id de fiche), erreurs avec `recidive`.
  - Base : tables `recidives` (`etat` dont « vide », `numero`, `numero_main`, `precedent`, `photos` JSON `{id, date, ancien, legende, retiree}`, `trouvees`, `manque_scandale`, `tag_absent`, `genre`, `immich_id`, `accroche`, `mot`) et `scandales_publies` ; colonnes `sejours_avant`, `dernier_avant` (ALTER au démarrage). `retirer_sejours` garde les séjours commencés (fin = veille).
  - Écrans : `pages/Recidive.svelte`, route `#/recidive/<id>` ; Livrets, À traiter, Connexion, fiche (« Séjours d'avant Gazette »).
  - Démo : Lou Martin revient (Immich simulé, petite image grise).
  - **Jamais essayé sur la vraie installation** : forme réelle de `search/metadata` (`personIds`, `tagIds`, `takenAfter/Before`), permissions de la clé, tag « scandale », impression des photos. Dépend de carnet 2.27.0 (`genre`, `immich_id`) : sans lui, `immich_id` manque → message dans À traiter.
- **Titres par l'IA (0.9.1)** : `app/ollama.py` (`Ollama.proposer(description, sorte, genre, prenom)` → 5 titres ≤ `MAXI` = 60 ; `consigne`, `nettoyer`, `sonder` ; `MARCHE` = marche à suivre sur le PC ; lecture injectable `ETAT["ollama_lire"]`). Route `POST /api/recidives/{id}/proposer` {cible « une » ou id de photo, description} (422 description vide, 503 IA injoignable). Colonnes `titre_une`, `description_une`, `propositions_une` (ALTER au démarrage) ; photos : `description`, `propositions`. `rendu_recidive._gros_titre`. Écran : snippet `ia` de `Recidive.svelte`. Variable `GAZETTE_OLLAMA_URL`. Jamais essayé : Ollama du PC joint depuis le NAS (OLLAMA_HOST, pare-feu).
- **0.9.2** : colonne `macaron` (`R.MACARONS` : hg, hd, bg, bd, aucun ; défaut hd), `cadrage` par photo (`R.CADRAGES` : haut par défaut, centre, bas, entiere → classes de l'`img` dans `rendu_recidive`). Le macaron est passé dans `_photo(…, dedans=)`.
- **0.9.3** : en-tête collant de `Recidive.svelte` (IA, Enregistrer, Approuver) ; `proposerTout` appelle `/proposer` pour chaque texte décrit, l'un après l'autre.
- **0.9.6** : `rendu_recidive._taille_titre` (taille du gros titre selon la longueur), interligne 1,12 ; `ollama.SYSTEME` + `EXEMPLES` (ton tabloïd), option `system`, température 1,05 ; `GAZETTE_OLLAMA_MODELE` facultative. Jamais essayé sur le vrai PC.
- **0.9.7** : rumeurs de la page 3 — `Ollama.rumeurs` (`consigne_rumeurs`, `MAXI_RUMEUR` 130, 8 propositions ; `_demander` commun), route `POST /api/recidives/{id}/rumeurs` {indices}, colonnes `rumeurs`, `indices_rumeurs`, `propositions_rumeurs`, `R.RUMEURS` = 4, `rendu_recidive._rumeurs`.
- **0.10.0** : `Carnet.ecrire_journaux` (PUT `/gazette/personnes/{personne_id}/journaux`, carnet 2.29 ; injectable `ETAT["carnet_ecrire"]`), `main._garder_indices` (appelé par `/rumeurs`), `main._deja_paru(pid, sauf)` ; `ollama._feuilleton`, `ollama.proche_de` (difflib ≥ 0,82), paramètre `deja` de `proposer`/`rumeurs`. Réponse de `/api/recidives/{id}` : `indices_carnet`, `deja_paru`.
- **0.11.0** : page 4 — `Ollama.courrier` (format « lettre ::: signature ::: réponse », `lettres()`), `Ollama.horoscope`, `R.signe` (DEBUTS), routes `/api/recidives/{id}/courrier` et `/horoscope`, colonnes `courrier`, `propositions_courrier`, `horoscope`, `propositions_horoscope`, `R.LETTRES` = 2, `rendu_recidive._courrier` / `_horoscope`.
- **0.11.4** : `app/code_barres.py` (Code 128 jeu B, vérifié avec python-barcode ; `svg()`), colonne `code_barres`, `R.code_barres(prenom)` par défaut ; page 3 sans code-barres.
- 122 tests (`python -m pytest -q`, dont 18 d'écran), sans réseau : pages de sources inventées (`tests/fixtures.py`) ; écrans sur PC et iPhone par le serveur de démonstration (`python -m tools.demo`, mot de passe demo-demo-demo).
- Tuile de l'Anneau : `/health` donne `livrets` et `a_traiter` ; sa ligne du `services.yaml` de l'Anneau est dans Atlas (`data/anneau-services.yaml`, dépôt privé, qui fait foi), comme la stack (`data/homelab.yml`).
- Package HA `chambres/gazette.yaml` v1.0 : pas dans ce dépôt (il nomme les chambres et le téléphone de la maison) ; sa copie de référence est décrite dans le master doc Home Assistant (§ 6.1 et § 10). Contrat de la porte : `docs/dossier.md`, section « Temps 1 tel que construit ».

## Prochaine étape

- 0.28.0 : installer Douze points 1.9 d'abord ; vérifier Connexion › Douze points ; clôturer une fausse soirée dans Douze points, ouvrir À traiter, relire le numéro, imprimer un exemplaire (recto-verso bord court) ; ajouter si besoin l'accès à l'album de la soirée à la clé Immich « gazette ».
- 0.25.0 : importer `banque/gazette-banque-claude.txt` dans Réglages › Banque d'inspiration ; essayer « Banque » et « IA » dans une Récidive ; vérifier le refus d'un mot déjà paru.
- 0.24.0 : après déploiement, attendre le prochain appel de Home Assistant (09:05, 18:00 ou redémarrage de HA) et vérifier que le séjour annulé a quitté « Séjours à venir » (sinon bouton « Séjour annulé ») ; Réglages › Simuler : chercher un contact de carnet sans fiche, simuler, supprimer l'essai.
- 0.23.0 : déployer carnet 2.33.0 (et Sillage 0.20.0) d'abord ; ouvrir la fiche complète d'un habitué depuis La Récidive, ajouter quelques pépites et un sujet interdit, vérifier dans carnet que les pépites arrivent (et l'inverse) ; demander des rumeurs avec la vraie IA et vérifier qu'elles s'appuient sur la fiche ; approuver et vérifier « parue le » dans la fiche.
- 0.20.0 : essayer Réglages › Simuler (Gazette et Récidive d'une vraie personne), puis supprimer les essais ; vérifier l'onglet Archives après un premier séjour fini.
- 0.19.0 : déployer carnet 2.31.0, le paquet HA livre_dor.yaml v2 et la carte v1.2, renvoyer le livre d'or à carnet ; vérifier que les rumeurs y font allusion.
- 0.17.0 : relire une Gazette et une Récidive avec les quatre gestes (Valider, IA, Changer, Refuser) ; vérifier le gros bouton Approuver et le retour en rouge d'une page trop pleine ; essayer le mot des hôtes de la Gazette avec la vraie IA.
- 0.16.0 : déployer carnet 2.30.0 d'abord ; approuver une Récidive et vérifier « Journaux parus » sur la fiche de carnet et dans le coffre Contacts.
- 0.15.0 : essayer l'événement du séjour sur l'horoscope avec la vraie IA du PC.
- 0.14.0 : essayer le bouton « IA » du haut sur une vraie Gazette, PC allumé (durée, qualité des versions journal).
- 0.13.0 : à la prochaine Gazette, choisir une photo en page 4, imprimer un exemplaire (noir et blanc sur papier, taille du mot) et scanner le code-barres avec le téléphone (jamais essayé).
- 0.12.0 : ajouter **album.read** et **person.read** à la clé Immich « gazette » ; à la relecture, vérifier la ligne « Immich · Album : … · Avec : … » sous une photo (jamais essayé sur la vraie photothèque) ; essayer les aides de l'IA sur une Gazette (Titres, Raccourcir sur un bloc rouge).
0. 0.9.0 : déployer carnet 2.27.0 d'abord, puis Gazette 0.9.0 avec `GAZETTE_IMMICH_CLE` (clé Immich dédiée « gazette » : asset.read, asset.view, tag.read) ; Connexion › Vérifier (tuile Immich : tag « scandale » trouvé ?) ; noter les séjours d'avant Gazette sur les fiches des habitués ; taguer quelques vieilles photos « scandale » dans Immich ; à la première Récidive, relire puis imprimer un exemplaire pour contrôler les photos sur papier.
0. 0.9.1 : sur le PC, `setx OLLAMA_HOST 0.0.0.0`, rouvrir Ollama, ouvrir le port 11434 ; poser `GAZETTE_OLLAMA_URL` dans la stack ; Connexion › Vérifier (tuile « IA du PC ») ; essayer « 5 titres » sur une vraie édition.
0. 0.8.0 : déploiement en deux temps (ci-dessus) ; puis Réglages › Restaurer les réglages, une fois que l'Anneau a fait sa première collecte de nuit.
1. Après l'installation, remplir Réglages › Le journal (titre, lieu, hôtes, mot par défaut).
1. Installé le 14/11 (port **8089** sur le NAS, 8099 dans le conteneur) : vérifier la version (0.5.0) et la tuile « Rendu PDF » de Connexion.
2. Créer les fiches des proches attendus, relire, approuver, imprimer un livret à la main (recto-verso bord court) : c'est l'essai demandé avant l'impression IPP.
3. Installer le package HA, vérifier au premier séjour : noms reçus, dates (`sejour_fin` − 1 h = dernier jour), notification.
4. Temps 3 : impression IPP (adresse de l'imprimante à régler dans Réglages, plus dans la stack), seulement après l'essai du recto-verso.

## Pièges
- Dépôt public : aucun nom réel, aucune date de naissance réelle, aucun lieu ni adresse. Titre, lieu, hôtes et mot par défaut se règlent dans l'appli (gardés dans `gazette.db`, sauvegardés par l'Anneau sur le NAS), jamais dans le code. Rien de Larousse dans le dépôt (ni texte ni page en cache).
- Wikipédia : User-Agent descriptif obligatoire, pauses entre deux pages ; une première préparation prend une à deux minutes. Le cache (`sources` dans `gazette.db`) rend les suivantes instantanées.
- L'aperçu exécute un petit script (ajustement de la taille) : le CSP de `/apercu` autorise `script-src 'unsafe-inline'`, rien d'autre.
- Le PDF demande Chromium dans l'image (≈ 400 Mo) : sans lui, l'aperçu marche, le PDF répond 503 et l'approbation ne contrôle plus les débordements.
- Impression recto-verso « bord court » pour l'imposition paysage.

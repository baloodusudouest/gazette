<script>
  // 0.9 : une édition de La Récidive (journal à scandale, à partir du 2e séjour) — relecture à gauche (N°, accroche,
  // photos et légendes, retrait, mot des hôtes), aperçu des 4 pages à droite. « Approuver » contrôle d'abord
  // qu'aucune page ne déborde. Rien ne s'imprime sans approbation. Légendes de gabarit ; 0.9.1 : Julien décrit une
  // photo en quelques mots, l'IA du PC propose 5 titres (60 caractères au plus), il en choisit un ou écrit le sien.
  import { onMount, onDestroy, setContext } from 'svelte'
  import ArrowLeft from '@lucide/svelte/icons/arrow-left'
  import Download from '@lucide/svelte/icons/download'
  import EyeOff from '@lucide/svelte/icons/eye-off'
  import Eye from '@lucide/svelte/icons/eye'
  import RefreshCw from '@lucide/svelte/icons/refresh-cw'
  import Sparkles from '@lucide/svelte/icons/sparkles'
  import Library from '@lucide/svelte/icons/library'
  import NotebookPen from '@lucide/svelte/icons/notebook-pen'
  import { api } from '$lib/api.js'
  import { Button } from '$lib/components/ui/button/index.js'
  import Etat from '$lib/Etat.svelte'
  import Element from '$lib/Element.svelte'
  import AutresIa from '$lib/AutresIa.svelte'
  import Relecture from '$lib/Relecture.svelte'
  import SupprimerEdition from '$lib/SupprimerEdition.svelte'
  import { enfiler } from '$lib/fileIa.svelte.js'
  import { dateCourte, dateLongue } from '$lib/format.js'

  let { id, onchange, ondeconnecte } = $props()
  let d = $state(null)
  let photos = $state([])
  let mot = $state('')
  let accroche = $state('')
  let numero = $state('')
  let titreUne = $state('')
  let macaron = $state('hd')         // 0.9.2 : place du macaron « Exclusif ! »
  let descriptionUne = $state('')
  let propsUne = $state([])
  let demande = $state('')          // cible en cours de proposition (« une » ou id de photo)
  let lot = $state(null)            // « IA » sur tout : {fait, total}
  let rumeurs = $state([])          // 0.9.7 : rumeurs imprimées en page 3
  let indices = $state('')
  let propsRumeurs = $state([])
  let courrier = $state([])         // 0.11 : page 4
  let propsCourrier = $state([])
  let horoscope = $state('')
  let evenement = $state('')        // 0.15 : événement du séjour (pour l'horoscope, jamais imprimé)
  let codeBarres = $state('')       // 0.11.4 : message caché dans le code-barres
  let propsHoroscope = $state([])
  let propsMot = $state([])         // 0.18.1 : droit de réponse proposé par l'IA
  // 0.22 : modèle qui a rendu chaque série ({« une », id de photo, rumeurs, courrier, horoscope, mot : modèle}) ;
  // « Autres propositions » refait la même demande avec le second modèle (Réglages), qui remplace la série
  let modeles = $state({})
  const second = $derived(d?.ia?.modele_second ?? '')
  const bis = (deuxieme) => (deuxieme === true ? { second: true } : {})    // un clic passe un événement : comparaison stricte
  let modifie = $state(false)
  let message = $state('')
  let attente = $state('')
  let tampon = $state(Date.now())
  // 0.15.2 : pages qui débordent à l'impression (mesure de Chromium sur l'édition enregistrée) → encadré rouge
  let mes = $state(null)
  const trop = $derived(Object.fromEntries((mes ?? []).filter((p) => p.deborde).map((p) => [p.page, p.exces])))
  // 0.17 : relecture élément par élément (Valider, IA, Changer, Refuser), commune avec la Gazette
  let valides = $state({})
  let revoir = $state(false)
  const registre = $state({})
  setContext('validation', {
    valides: () => valides, revoir: () => revoir, registre,
    trop: (n) => !!trop[n],
    valider: async (cle, h) => { valides = { ...valides, [cle]: h }; await enregistrer(true) },
  })
  const total = $derived(Object.keys(registre).length)
  const restants = $derived(Object.values(registre).filter((x) => !x).length)
  const fini = $derived(total > 0 && restants === 0)
  // 0.18.1 : les cases « Pour l'IA » se replient quand ce qu'elles nourrissent est validé
  const courrierAFaire = $derived(revoir || !d || courrier.length < d.lettres_maxi || courrier.some((_, i) => registre[`lettre:${i}`] === false))
  function aFaire(...prefixes) {
    if (revoir) return true
    const miens = Object.entries(registre).filter(([k]) => prefixes.some((p) => k === p || k.startsWith(p + ':')))
    return !miens.length || miens.some(([, ok]) => !ok)
  }
  async function mesurer() {
    try { mes = (await api.get(`/api/recidives/${id}/mesure`)).pages } catch { mes = null }   // sans Chromium : rien
  }
  const cadre = (n) => (trop[n] ? 'border-destructive ring-2 ring-destructive/50' : '')
  let largeur = $state(400)
  let minuteur = null

  async function lire() {
    try {
      d = await api.get(`/api/recidives/${id}`)
      const ed = d.edition
      photos = ed.photos.map((p) => ({ ...p }))
      mot = ed.mot || ed.mot_defaut
      accroche = ed.accroche || ed.accroche_defaut
      numero = ed.numero_main ?? ''
      titreUne = ed.titre_une || ''
      macaron = ed.macaron || 'hd'
      descriptionUne = ed.description_une || ''
      propsUne = ed.propositions_une || []
      rumeurs = (ed.rumeurs || []).map((r) => r.replace(/^\s*(\d+\s*[.)\-:–—/]+|[-•*–—])\s*/, ''))   // 0.9.8 : numéros de l'IA
      indices = ed.indices_rumeurs || d.indices_carnet || ''      // 0.10 : repris de carnet (« Pour les journaux »)
      propsRumeurs = ed.propositions_rumeurs || []
      courrier = (ed.courrier || []).map((x) => ({ ...x }))
      propsCourrier = ed.propositions_courrier || []
      horoscope = ed.horoscope || ''
      evenement = ed.evenement || ''
      codeBarres = ed.code_barres || ''
      propsHoroscope = ed.propositions_horoscope || []
      valides = { ...(ed.valides ?? {}) }
      modifie = false
      tampon = Date.now()
      clearTimeout(minuteur)
      if (ed.etat === 'en_preparation') minuteur = setTimeout(lire, 3000)
      else mesurer()
    } catch (err) {
      if (err.statut === 401) ondeconnecte?.()
      else message = err.message
    }
  }
  function toucher() { modifie = true; message = '' }
  const corps = () => ({ numero_main: numero === '' ? null : +numero, accroche, mot, titre_une: titreUne, description_une: descriptionUne, macaron, rumeurs, indices_rumeurs: indices, courrier, horoscope, evenement, code_barres: codeBarres, valides: $state.snapshot(valides),
                         photos: photos.map((p) => ({ id: p.id, legende: p.legende, retiree: p.retiree, description: p.description ?? '', cadrage: p.cadrage ?? 'haut' })) })
  // « IA » en haut : 5 titres pour chaque texte décrit (la une et chaque photo gardée), l'un après l'autre
  // 0.12 : ce qu'Immich dit d'une photo (albums parlants, personnes) — l'IA s'en sert, même sans description
  const ctxTexte = (p) => {
    const c = p?.contexte
    if (!c) return ''
    const albums = c.tous?.length ? c.tous : (c.albums ?? [])      // 0.24.2 : tous les albums, même « 2008 »
    return [albums.length ? `Album : ${albums.join(', ')}` : '', c.personnes?.length ? `Avec : ${c.personnes.join(', ')}` : '']
      .filter(Boolean).join(' · ')
  }
  const photoUne = () => photos.find((p) => !p.retiree)
  const pret = (description, p) => description.trim().length >= 3 || ctxTexte(p) !== ''
  const cibles = () => [...(pret(descriptionUne, photoUne()) ? ['une'] : []),
                        ...photos.filter((p) => !p.retiree && pret(p.description ?? '', p)).map((p) => p.id)]
  const proposerRumeurs = (deuxieme = false) => enfiler('Rumeurs', () => proposerRumeurs_(deuxieme))
  async function proposerRumeurs_(deuxieme = false) {
    demande = 'rumeurs'
    message = ''
    try {
      const r = await api.post(`/api/recidives/${id}/rumeurs`, { indices, ...bis(deuxieme) })
      propsRumeurs = r.propositions
      modeles = { ...modeles, rumeurs: r.modele ?? '' }
      if (indices.trim() && r.carnet) message = `Indices : ${r.carnet}.`
      toucher()
    }
    catch (err) { message = err.message }
    demande = ''
  }
  const proposerPage4 = (quoi, deuxieme = false) => enfiler(quoi === 'courrier' ? 'Courrier des lecteurs' : 'Horoscope', () => proposerPage4_(quoi, deuxieme))
  async function proposerPage4_(quoi, deuxieme = false) {
    demande = quoi
    message = ''
    try {
      const r = await api.post(`/api/recidives/${id}/${quoi}`, { ...(quoi === 'horoscope' ? { indices, evenement } : { indices }), ...bis(deuxieme) })
      if (quoi === 'courrier') propsCourrier = r.propositions
      else propsHoroscope = r.propositions
      modeles = { ...modeles, [quoi]: r.modele ?? '' }
      toucher()
    } catch (err) { message = err.message }
    demande = ''
  }
  function prendreLettre(x) {
    if (courrier.some((y) => y.lettre === x.lettre)) return
    if (courrier.length >= d.lettres_maxi) { message = `${d.lettres_maxi} lettres au plus : retires-en une d'abord.`; return }
    courrier = [...courrier, { ...x }]; toucher()
  }
  function prendreRumeur(t) {
    if (rumeurs.includes(t)) return
    if (rumeurs.length >= d.rumeurs_maxi) { message = `${d.rumeurs_maxi} rumeurs au plus : retires-en une d'abord.`; return }
    rumeurs = [...rumeurs, t]; toucher()
  }
  // 0.25 : « IA » lance tout ce qui peut l'être (gros titre, chaque photo décrite ou connue d'Immich, rumeurs, courrier,
  // horoscope, droit de réponse), même déjà rempli : ce ne sont que des propositions. Tous les blocs s'ouvrent.
  // Un échec n'arrête la série que si le PC est injoignable.
  async function proposerTout() {
    revoir = true
    const liste = cibles()
    const autres = [() => proposerRumeurs(), () => proposerPage4('courrier'), ...(d.signe ? [() => proposerPage4('horoscope')] : []), () => proposerMot()]
    lot = { fait: 0, total: liste.length + autres.length }
    const echecs = []
    const pc = (m) => /injoignable|pas réglée|refusé/.test(m)
    for (const f of [...liste.map((c) => () => proposer(c)), ...autres]) {
      await f()
      if (message) { echecs.push(message); if (pc(message)) break }
      lot = { fait: lot.fait + 1, total: lot.total }
    }
    const sans = photos.filter((p) => !p.retiree && !pret(p.description ?? '', p)).length
    message = echecs.length && pc(echecs.at(-1)) ? echecs.at(-1)
      : `Propositions prêtes : touche celles qui te plaisent sous chaque bloc, puis Enregistrer.`
        + (sans ? ` ${sans} photo${sans > 1 ? 's' : ''} sans description ni personne connue : décris-la pour avoir ses légendes.` : '')
        + (echecs.length ? ` (${echecs.length} demande${echecs.length > 1 ? 's' : ''} sans résultat : ${echecs[0]})` : '')
    lot = null
  }
  // 0.25 : propositions tirées de la banque d'inspiration (Réglages), même sans l'IA du PC
  async function piocher(sorte, cible = 'une') {
    demande = `banque:${sorte}:${cible}`
    message = ''
    try {
      const r = await api.post(`/api/recidives/${id}/banque`, { sorte, cible })
      const cle = sorte === 'titre' ? cible : { rumeur: 'rumeurs', horoscope: 'horoscope', mot: 'mot', courrier: 'courrier' }[sorte]
      if (sorte === 'titre' && cible === 'une') propsUne = r.propositions
      else if (sorte === 'titre') { const p = photos.find((x) => x.id === cible); p.propositions = r.propositions }
      else if (sorte === 'rumeur') propsRumeurs = r.propositions
      else if (sorte === 'horoscope') propsHoroscope = r.propositions
      else if (sorte === 'courrier') propsCourrier = r.propositions
      else propsMot = r.propositions
      modeles = { ...modeles, [cle]: "banque d'inspiration" }
    } catch (err) { message = err.message }
    demande = ''
  }
  const plat = (t) => (t || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/[^a-z0-9]+/g, ' ').trim()
  const motDejaParu = $derived(!!d?.edition?.mots_parus?.some((m) => plat(m) === plat(mot)))
  const proposer = (cible, deuxieme = false) => enfiler(cible === 'une' ? 'Gros titre' : 'Légende d\'une photo', () => proposer_(cible, deuxieme))
  async function proposer_(cible, deuxieme = false) {
    const description = cible === 'une' ? descriptionUne : photos.find((p) => p.id === cible)?.description ?? ''
    demande = cible
    message = ''
    try {
      const r = await api.post(`/api/recidives/${id}/proposer`, { cible, description, ...bis(deuxieme) })
      if (cible === 'une') propsUne = r.propositions
      else { const p = photos.find((x) => x.id === cible); p.propositions = r.propositions }
      modeles = { ...modeles, [cible]: r.modele ?? '' }
      toucher()
    } catch (err) { message = err.message }
    demande = ''
  }
  async function enregistrer(silencieux = false) {
    attente = 'enregistrer'
    try { await api.put(`/api/recidives/${id}`, corps()); await lire(); if (silencieux !== true) message = 'Enregistré.'; onchange?.() }
    catch (err) { message = err.message }
    attente = ''
  }
  async function approuver() {
    if (modifie) await enregistrer()
    attente = 'approuver'
    try {
      const r = await api.post(`/api/recidives/${id}/approuver`)
      await lire()
      message = `Édition approuvée : prête à imprimer. Carnet : ${r.carnet}.`       // 0.16 : tout part sur la fiche
      onchange?.()
    }
    catch (err) { message = err.message }
    attente = ''
  }
  async function preparer(completer) {
    if (!completer && !confirm('Refaire le choix des photos depuis Immich ? Les légendes écrites sont perdues ; le mot, l\'accroche et le N° corrigé sont gardés.')) return
    if (modifie) await api.put(`/api/recidives/${id}`, corps())
    await api.post(`/api/recidives/${id}/preparer`, { completer })
    await lire()
  }
  function basculer(p) { p.retiree = !p.retiree; toucher() }
  // 0.17 : gestes des éléments
  function iaPour(cible, description, p) {
    if (!pret(description, p)) { message = cible === 'une' ? 'Décris d\'abord la photo de la une (case « Pour l\'IA »).' : 'Décris d\'abord cette photo (case « Pour l\'IA ») : Immich ne dit rien d\'elle.'; return }
    proposer(cible)
  }
  function suivant(liste, actuel) {        // la proposition suivante, autre que l'actuelle
    const autres = liste.filter((x) => x !== actuel)
    if (!autres.length) return null
    const i = liste.indexOf(actuel)
    return liste[(i + 1) % liste.length] === actuel ? autres[0] : liste[(i + 1) % liste.length]
  }
  function changerTitre() { const t = suivant(propsUne, titreUne); titreUne = t ?? ''; toucher(); if (!t) message = 'Gros titre par défaut ; « IA » en propose d\'autres.' }
  async function changerPhoto(p) {          // retirée, puis « Compléter » cherche une autre photo dans Immich
    p.retiree = true
    if (!photos.some((x) => !x.retiree)) { p.retiree = false; message = 'C\'est la seule photo : « Compléter » d\'abord.'; return }
    await preparer(true)
  }
  function changerRumeur(i) {
    const t = propsRumeurs.find((x) => !rumeurs.includes(x))
    if (t) { rumeurs[i] = t; toucher() } else proposerRumeurs()
  }
  function changerLettre(i) {
    const x = propsCourrier.find((y) => !courrier.some((z) => z.lettre === y.lettre))
    if (x) { courrier[i] = { ...x }; toucher() } else proposerPage4('courrier')
  }
  const proposerMot = (deuxieme = false) => enfiler('Droit de réponse', async () => {
    demande = 'mot'
    message = ''
    try {
      const r = await api.post(`/api/recidives/${id}/mot`, { texte: mot, ...bis(deuxieme) })
      propsMot = r.propositions
      modeles = { ...modeles, mot: r.modele ?? '' }
    }
    catch (err) { message = err.message }
    demande = ''
  })
  function changerHoroscope() {
    const t = suivant(propsHoroscope, horoscope)
    if (t) { horoscope = t; toucher() } else proposerPage4('horoscope')
  }
  const vues = $derived(photos.filter((p) => !p.retiree))
  const echelle = $derived(Math.min(1, largeur / 600))
  const ed = $derived(d?.edition)
  onMount(lire)
  onDestroy(() => clearTimeout(minuteur))
</script>

{#snippet alerte(n)}
  {#if trop[n]}
    <p class="mb-3 rounded-lg border border-destructive/60 bg-destructive/10 px-3 py-2 text-sm text-destructive" role="alert">
      Page {n} trop pleine à l'impression (il manque environ {Math.ceil(trop[n] / 3.78)} mm) : raccourcis un texte de cette page, puis Enregistrer pour revérifier.</p>
  {/if}
{/snippet}

{#snippet ia(cible, description, props, ecrire, choisir, photo)}
  <div class="mt-2 grid min-w-0 gap-1.5 rounded-lg border border-dashed p-2">
    <span class="text-[0.7rem] font-medium tracking-wide text-muted-foreground uppercase">Pour l'IA (non imprimé)</span>
    <div class="flex min-w-0 flex-wrap items-center justify-end gap-2">
      <input class="w-full min-w-0 rounded-lg border bg-background px-2 py-1 text-sm" maxlength="400" value={description}
             oninput={(e) => ecrire(e.currentTarget.value)} placeholder={cible === 'une' ? "Décris la photo de la une (l'IA proposera 5 gros titres)" : "Décris cette photo (l'IA proposera 5 légendes)"}
             aria-label={cible === 'une' ? 'Description de la photo de la une' : 'Description de la photo'} />
      <Button size="sm" variant="outline" class="shrink-0" onclick={() => piocher('titre', cible)} disabled={demande === `banque:titre:${cible}`}
              title="5 titres tirés de la banque d'inspiration (sans l'IA)">
        <Library class="size-3.5" aria-hidden="true" />{demande === `banque:titre:${cible}` ? '…' : 'Banque'}</Button>
      <Button size="sm" variant="outline" class="shrink-0" onclick={() => proposer(cible)} disabled={demande === cible || !pret(description, photo)}>
        <Sparkles class="size-3.5" aria-hidden="true" />{demande === cible ? '…' : '5 titres'}</Button>
    </div>
    {#if ctxTexte(photo)}<p class="text-[0.7rem] break-words text-muted-foreground">Immich · {ctxTexte(photo)}</p>{/if}
    {#if props.length}
      <ul class="grid gap-1" aria-label="Propositions de l'IA">
        {#each props as t}
          <li><button type="button" class="w-full rounded-md px-2 py-1 text-left text-sm break-words whitespace-normal hover:bg-secondary" onclick={() => choisir(t)}>« {t} » <span class="text-xs text-muted-foreground">{t.length}</span></button></li>
        {/each}
        <li><AutresIa modele={modeles[cible]} {second} attente={demande === cible} onautres={() => proposer(cible, true)} /></li>
      </ul>
    {/if}
  </div>
{/snippet}

{#if d}
  <header class="sticky top-0 z-10 -mx-2 mb-5 flex flex-wrap items-end justify-between gap-3 bg-background/90 px-2 py-2 backdrop-blur">
    <div>
      <a href="#/livrets" class="mb-1 inline-flex items-center gap-1 text-sm text-muted-foreground hover:text-foreground"><ArrowLeft class="size-4" aria-hidden="true" />Livrets</a>
      <p class="etiquette">La Récidive · N° {ed.numero_main ?? ed.numero}</p>
      <h1 class="titre flex flex-wrap items-center gap-3">{d.personne.nom} <Etat etat={ed.etat} /></h1>
      <p class="mt-1 text-sm text-muted-foreground">Séjour du {dateLongue(ed.sejour_du)}
        {#if ed.precedent} · photos depuis le {dateLongue(ed.precedent.du)}{/if}
        · {ed.trouvees} photo{ed.trouvees > 1 ? 's' : ''} trouvée{ed.trouvees > 1 ? 's' : ''} dans Immich</p>
    </div>
    <div class="flex flex-wrap gap-2">
      <Button variant="outline" onclick={proposerTout} disabled={lot !== null || demande !== '' || !['a_relire', 'approuve'].includes(ed.etat)}
              title="Tout proposer par l'IA du PC : gros titre, légendes, rumeurs, courrier, horoscope, droit de réponse">
        <Sparkles class="size-4" aria-hidden="true" />{lot ? `IA ${lot.fait}/${lot.total}…` : 'IA'}</Button>
      <!-- 0.23 : la fiche complète de la personne (carnet 2.33), aussi depuis le bloc « Pour l'IA » des rumeurs -->
      <Button variant="outline" href={`#/fiche/${d.personne.id}?retour=recidive/${id}`} title="Tout ce qu'on sait de la personne, pour l'IA (rangé dans carnet)">
        <NotebookPen class="size-4" aria-hidden="true" />Fiche complète</Button>
      <Button variant="outline" onclick={enregistrer} disabled={!modifie || attente !== ''}>{attente === 'enregistrer' ? 'Enregistrement…' : 'Enregistrer'}</Button>
      <Button onclick={approuver} disabled={attente !== '' || !['a_relire', 'approuve'].includes(ed.etat) || ed.etat === 'approuve' && !modifie}>
        {attente === 'approuver' ? 'Contrôle…' : ed.etat === 'approuve' && !modifie ? 'Approuvée' : 'Approuver'}</Button>
    </div>
  </header>

  {#if ed.essai}
    <p class="mb-4 flex flex-wrap items-center justify-between gap-2 rounded-xl border border-primary/60 px-4 py-2 text-sm" role="status">
      <span>Récidive d'essai (simulation) : photos de la dernière année si aucun séjour précédent ; elle ne compte jamais (N°, déjà paru, carnet, archives).</span>
      <button type="button" class="text-xs underline hover:text-destructive" onclick={async () => { await api.del(`/api/essais/recidive/${id}`); location.hash = '#/reglages' }}>Supprimer l'essai</button>
    </p>
  {/if}
  {#if message}<p class="mb-4 rounded-xl border px-4 py-2 text-sm" role="status">{message}</p>{/if}
  {#if ed.etat !== 'approuve' && !ed.essai}
    <div class="mb-4 flex flex-wrap items-center justify-end gap-2">
      <SupprimerEdition {id} nom={d.personne.nom} numero={ed.numero_main || ed.numero} retirable={d.sejour_retirable}
                        onfait={() => { location.hash = '#/a-traiter'; onchange?.() }} />
    </div>
  {/if}
  {#if ed.erreur}<p class="mb-4 rounded-xl border border-destructive/60 px-4 py-2 text-sm text-destructive" role="alert">{ed.erreur}</p>{/if}
  {#if ed.etat === 'vide'}
    <p class="mb-4 rounded-xl border px-4 py-2 text-sm">Aucune photo de {d.personne.prenom || d.personne.nom} depuis le séjour précédent : ce séjour garde la <a class="underline" href={'#/livret/' + d.personne.id}>Gazette</a>.</p>
  {/if}
  {#if ed.manque_scandale && ed.etat === 'a_relire'}
    <p class="mb-4 rounded-xl border border-primary/50 px-4 py-2 text-sm">{vues.length} photo{vues.length > 1 ? 's' : ''} sur {d.places} :
      {ed.tag_absent ? 'le tag « scandale » n\'existe pas encore dans Immich.' : 'aucune photo de la personne avec le tag « scandale » dans Immich.'}
      Tague quelques vieilles photos, puis « Compléter ».</p>
  {/if}

  <div class="grid gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,26rem)]">
    <div class="grid min-w-0 content-start gap-4">
      <Relecture {restants} {total} bind:revoir {approuver} {attente} etat={ed.etat} {modifie} journal="La Récidive" />
      <div class="grid min-w-0 content-start gap-4" class:hidden={fini && !revoir}>
      <section class="min-w-0 rounded-2xl border bg-card p-4 {cadre(1)}" class:hidden={!aFaire('une')} aria-label="Une">
        {@render alerte(1)}
        <h2 class="etiquette mb-2">Page 1 · la une</h2>
        <Element cle="une" page={1} titre="La une : N°, accroche, gros titre, macaron" valeur={{ n: numero, a: accroche, t: titreUne, m: macaron }}
                 onia={() => iaPour('une', descriptionUne, photoUne())} onchanger={changerTitre} changer="Un autre gros titre">
        <div class="grid gap-3 sm:grid-cols-[8rem_minmax(0,1fr)]">
          <label class="grid gap-1 text-sm"><span class="etiquette">N° (corrigé)</span>
            <input type="number" min="2" max="99" placeholder={String(ed.numero)} class="rounded-lg border bg-background px-2 py-1" bind:value={numero} oninput={toucher} /></label>
          <label class="grid gap-1 text-sm"><span class="etiquette">Accroche sous le titre</span>
            <input class="rounded-lg border bg-background px-2 py-1" maxlength="80" bind:value={accroche} oninput={toucher} /></label>
        </div>
        <p class="mt-1 text-xs text-muted-foreground">N° vide : celui du séjour ({ed.numero}). Accroche proposée d'après le genre de la fiche carnet : « {ed.accroche_defaut} ».</p>
        <label class="mt-3 grid gap-1 text-sm"><span class="etiquette">Gros titre de la une (imprimé)</span>
          <input class="rounded-lg border bg-background px-2 py-1" maxlength="90" placeholder={d.titre_defaut} bind:value={titreUne} oninput={toucher} /></label>
        <fieldset class="mt-3 grid gap-1 text-sm">
          <legend class="etiquette mb-1">Macaron « Exclusif ! » sur la photo</legend>
          <div class="flex flex-wrap gap-1.5" role="radiogroup" aria-label="Place du macaron">
            {#each Object.entries(d.macarons) as [cle, nom]}
              <button type="button" role="radio" aria-checked={macaron === cle} onclick={() => { macaron = cle; toucher() }}
                      class="rounded-full border px-3 py-1 text-xs aria-checked:border-primary aria-checked:bg-primary aria-checked:text-primary-foreground">{nom}</button>
            {/each}
          </div>
        </fieldset>
        {@render ia('une', descriptionUne, propsUne, (v) => { descriptionUne = v; toucher() }, (t) => { titreUne = t; toucher() }, photoUne())}
        </Element>
      </section>

      <section class="min-w-0 rounded-2xl border bg-card p-4 {cadre(2)}" class:hidden={!aFaire('photo')} aria-label="Photos">
        {@render alerte(2)}
        <div class="mb-2 flex flex-wrap items-center justify-between gap-2">
          <h2 class="etiquette">Les preuves · {vues.length} photo{vues.length > 1 ? 's' : ''} sur {d.places}</h2>
          <span class="flex flex-wrap gap-2">
            <Button size="sm" variant="outline" onclick={() => preparer(true)} disabled={ed.etat === 'en_preparation'}><RefreshCw class="size-3.5" aria-hidden="true" />Compléter</Button>
            <Button size="sm" variant="ghost" onclick={() => preparer(false)} disabled={ed.etat === 'en_preparation'}>Tout refaire</Button>
          </span>
        </div>
        <p class="mb-3 text-xs text-muted-foreground">La première photo fait la une. « Retirer » écarte une photo (elle ne reviendra pas) ; « Compléter » cherche de quoi remplir les places libres.</p>
        <ul class="grid gap-3 sm:grid-cols-2">
          {#each photos as p, i (p.id)}
            {#if p.retiree}
              {#if revoir}
                <li class="flex min-w-0 items-center justify-between gap-2 rounded-xl border p-2 text-sm opacity-60">Photo du {dateCourte(p.date)} retirée
                  <button type="button" class="inline-flex items-center gap-1 text-xs text-muted-foreground hover:text-foreground" onclick={() => basculer(p)}><Eye class="size-3.5" aria-hidden="true" />Remettre</button></li>
              {/if}
            {:else}
            <li class="min-w-0">
            <Element cle="photo:{p.id}" page={vues.indexOf(p) === 0 ? 1 : 2} titre="{vues.indexOf(p) === 0 ? 'Photo de la une' : `Photo ${vues.indexOf(p) + 1}`} · {dateCourte(p.date)}"
                     valeur={{ l: p.legende, c: p.cadrage ?? 'haut' }} onia={() => iaPour(p.id, p.description ?? '', p)}
                     onchanger={() => changerPhoto(p)} changer="Une autre photo d'Immich" onrefuser={() => basculer(p)}>
            <div class="flex min-w-0 flex-col gap-2">
              <div class="relative aspect-[4/3] overflow-hidden rounded-lg bg-muted">
                <img src={`/api/recidives/${id}/photos/${p.id}`} alt="Photo du {dateLongue(p.date)}" loading="lazy"
                     class="size-full {p.cadrage === 'entiere' ? 'object-contain bg-black' : 'object-cover'} {p.ancien ? 'grayscale sepia-[.35]' : ''}"
                     style="object-position:50% {({ haut: '20%', centre: '50%', bas: '85%' })[p.cadrage ?? 'haut'] ?? '50%'}" />
                <span class="absolute bottom-1 left-1 rounded bg-black/75 px-1.5 text-[0.7rem] text-white">
                  {p.ancien ? 'Ancien scandale' : i === 0 ? 'En une' : 'Récente'} · {dateCourte(p.date)}</span>
              </div>
              {#if !p.retiree}
                <div class="flex flex-wrap items-center gap-1" role="radiogroup" aria-label="Cadrage de la photo du {dateLongue(p.date)}">
                  {#each Object.entries(d.cadrages) as [cle, nom]}
                    <button type="button" role="radio" aria-checked={(p.cadrage ?? 'haut') === cle} onclick={() => { p.cadrage = cle; toucher() }}
                            class="rounded-full border px-2 py-0.5 text-[0.7rem] aria-checked:border-primary aria-checked:bg-primary aria-checked:text-primary-foreground">{nom}</button>
                  {/each}
                </div>
              {/if}
              <span class="text-[0.7rem] font-medium tracking-wide text-muted-foreground uppercase">Légende imprimée</span>
              <textarea rows="2" class="min-w-0 rounded-lg border bg-background px-2 py-1 font-mono text-sm" maxlength="220" bind:value={p.legende}
                        oninput={toucher} aria-label="Légende de la photo du {dateLongue(p.date)}" disabled={p.retiree}></textarea>
              {#if !p.retiree}{@render ia(p.id, p.description ?? '', p.propositions ?? [], (v) => { p.description = v; toucher() }, (t) => { p.legende = t; toucher() }, p)}{/if}
            </div>
            </Element>
            </li>
            {/if}
          {:else}
            <li class="text-sm text-muted-foreground">{ed.etat === 'en_preparation' ? 'Recherche des photos dans Immich…' : 'Aucune photo.'}</li>
          {/each}
        </ul>
      </section>

      <section class="min-w-0 rounded-2xl border bg-card p-4 {cadre(3)}" class:hidden={!aFaire('rumeur')} aria-label="Rumeurs">
        {@render alerte(3)}
        <h2 class="etiquette mb-2">Page 3 · les rumeurs de la rédaction ({rumeurs.length}/{d.rumeurs_maxi})</h2>
        <p class="mb-2 text-xs text-muted-foreground">Des scandales loufoques, tout inventés, pour remplir la page 3. Imprimées avec la mention « tout est inventé ».</p>
        <span class="text-[0.7rem] font-medium tracking-wide text-muted-foreground uppercase">Rumeurs imprimées</span>
        <ul class="mt-1 grid gap-1.5">
          {#each rumeurs as r, i}
            <li class="min-w-0">
              <Element cle="rumeur:{i}" page={3} titre="Rumeur {i + 1}" valeur={r} onia={proposerRumeurs} onchanger={() => changerRumeur(i)} changer="Une autre rumeur proposée"
                       onrefuser={() => { rumeurs = rumeurs.filter((_, j) => j !== i); toucher() }}>
              <textarea rows="2" class="min-w-0 rounded-lg border bg-background px-2 py-1 text-sm" maxlength="160" value={r}
                        oninput={(e) => { rumeurs[i] = e.currentTarget.value; toucher() }} aria-label="Rumeur {i + 1}"></textarea>
              </Element>
            </li>
          {:else}<li class="text-sm text-muted-foreground">Aucune : la page 3 garde son espace libre.</li>{/each}
        </ul>
        {#if rumeurs.length < d.rumeurs_maxi}
          <button type="button" class="mt-1 text-xs text-muted-foreground hover:text-foreground" onclick={() => { rumeurs = [...rumeurs, '']; toucher() }}>+ Écrire une rumeur</button>
        {/if}
        <div class="mt-3 grid min-w-0 gap-1.5 rounded-lg border border-dashed p-2">
          <span class="text-[0.7rem] font-medium tracking-wide text-muted-foreground uppercase">Pour l'IA (non imprimé)</span>
          <div class="flex min-w-0 flex-wrap items-center justify-end gap-2">
            <input class="w-full min-w-0 rounded-lg border bg-background px-2 py-1 text-sm" maxlength="400" bind:value={indices} oninput={toucher}
                   placeholder="Ce qu'on sait d'elle ou de lui (facultatif) : passions, manies, petites histoires…" aria-label="Indices pour les rumeurs" />
            <Button size="sm" variant="outline" class="shrink-0" onclick={() => piocher('rumeur')} disabled={demande === 'banque:rumeur:une'}
                    title="8 rumeurs tirées de la banque d'inspiration (sans l'IA)">
              <Library class="size-3.5" aria-hidden="true" />{demande === 'banque:rumeur:une' ? '…' : 'Banque'}</Button>
            <Button size="sm" variant="outline" class="shrink-0" onclick={proposerRumeurs} disabled={demande === 'rumeurs'}>
              <Sparkles class="size-3.5" aria-hidden="true" />{demande === 'rumeurs' ? '…' : '8 rumeurs'}</Button>
          </div>
          <!-- 0.23 : la fiche complète (carnet 2.33) nourrit toutes les demandes à l'IA ; la ligne reste propre au séjour -->
          <div class="flex min-w-0 flex-wrap items-center justify-between gap-2">
            <p class="min-w-0 text-[0.7rem] text-muted-foreground">{d.fiche_complete ? "Indices propres à ce séjour ; l'IA reçoit aussi 3 à 5 détails de la fiche complète." : 'Gardé dans carnet (fiche › Pour les journaux), repris au prochain séjour.'}</p>
            <Button size="sm" variant="outline" class="shrink-0" href={`#/fiche/${d.personne.id}?retour=recidive/${id}`}>
              <NotebookPen class="size-3.5" aria-hidden="true" />Fiche complète</Button>
          </div>
          {#if propsRumeurs.length}
            <ul class="grid gap-1" aria-label="Rumeurs proposées par l'IA">
              {#each propsRumeurs as t}
                <li><button type="button" class="w-full rounded-md px-2 py-1 text-left text-sm break-words whitespace-normal hover:bg-secondary disabled:opacity-40"
                            disabled={rumeurs.includes(t)} onclick={() => prendreRumeur(t)}>+ {t}</button></li>
              {/each}
              <li><AutresIa modele={modeles.rumeurs} {second} attente={demande === 'rumeurs'} onautres={() => proposerRumeurs(true)} /></li>
            </ul>
          {/if}
        </div>
      </section>

      {#if d.deja_paru?.length}
        <details class="min-w-0 rounded-2xl border bg-card p-4 text-sm">
          <summary class="etiquette cursor-pointer">Déjà paru dans les numéros précédents ({d.deja_paru.length})</summary>
          <p class="mt-1 text-xs text-muted-foreground">L'IA ne les repropose pas, mais peut y faire un clin d'œil.</p>
          <ul class="mt-2 grid gap-1">{#each d.deja_paru as t}<li>« {t} »</li>{/each}</ul>
        </details>
      {/if}

      <section class="min-w-0 rounded-2xl border bg-card p-4 {cadre(4)}" class:hidden={!aFaire('lettre', 'horoscope', 'mot', 'code')} aria-label="Page 4">
        {@render alerte(4)}
        <h2 class="etiquette mb-3">Page 4 · dans l'ordre de l'impression</h2>
        <h3 class="etiquette mb-2">Courrier des lecteurs ({courrier.length}/{d.lettres_maxi})</h3>
        <span class="text-[0.7rem] font-medium tracking-wide text-muted-foreground uppercase">Lettres imprimées{courrier.length && !revoir && courrier.every((_, i) => registre[`lettre:${i}`]) ? ` : ${courrier.length} validée${courrier.length > 1 ? 's' : ''}` : ''}</span>
        <ul class="mt-1 grid gap-2">
          {#each courrier as x, i}
            <li class="min-w-0">
              <Element cle="lettre:{i}" page={4} titre="Lettre {i + 1}" valeur={{ l: x.lettre, s: x.signe, r: x.reponse }} onia={() => proposerPage4('courrier')}
                       onchanger={() => changerLettre(i)} changer="Une autre lettre proposée" onrefuser={() => { courrier = courrier.filter((_, j) => j !== i); toucher() }}>
              <textarea rows="2" class="min-w-0 rounded-lg border bg-background px-2 py-1 text-sm italic" maxlength="260" bind:value={x.lettre} oninput={toucher} aria-label="Lettre {i + 1}"></textarea>
              <input class="min-w-0 rounded-lg border bg-background px-2 py-1 text-xs" maxlength="60" bind:value={x.signe} oninput={toucher} placeholder="Signature (ex. Un voisin inquiet)" aria-label="Signature {i + 1}" />
              <input class="min-w-0 rounded-lg border bg-background px-2 py-1 text-sm" maxlength="140" bind:value={x.reponse} oninput={toucher} placeholder="Réponse de la rédaction" aria-label="Réponse {i + 1}" />
              </Element>
            </li>
          {:else}<li class="text-sm text-muted-foreground">Aucune lettre : la rubrique n'est pas imprimée.</li>{/each}
        </ul>
        {#if courrier.length < d.lettres_maxi}
          <button type="button" class="mt-1 text-xs text-muted-foreground hover:text-foreground" onclick={() => { courrier = [...courrier, { lettre: '', signe: '', reponse: '' }]; toucher() }}>+ Écrire une lettre</button>
        {/if}
        <div class="mt-2 grid min-w-0 gap-1.5 rounded-lg border border-dashed p-2" class:hidden={!courrierAFaire}>
          <div class="flex flex-wrap items-center justify-between gap-2">
            <span class="text-[0.7rem] font-medium tracking-wide text-muted-foreground uppercase">Pour l'IA (non imprimé) · d'après les indices des rumeurs</span>
            <div class="flex flex-wrap gap-2">
            <Button size="sm" variant="outline" class="shrink-0" onclick={() => piocher('courrier')} disabled={demande === 'banque:courrier:une'}
                    title="4 lettres tirées de la banque d'inspiration (sans l'IA)">
              <Library class="size-3.5" aria-hidden="true" />{demande === 'banque:courrier:une' ? '…' : 'Banque'}</Button>
            <Button size="sm" variant="outline" class="shrink-0" onclick={() => proposerPage4('courrier')} disabled={demande === 'courrier'}>
              <Sparkles class="size-3.5" aria-hidden="true" />{demande === 'courrier' ? '…' : '4 lettres'}</Button>
            </div>
          </div>
          {#each propsCourrier as x}
            <button type="button" class="w-full rounded-md px-2 py-1 text-left text-sm break-words whitespace-normal hover:bg-secondary disabled:opacity-40"
                    disabled={courrier.some((y) => y.lettre === x.lettre)} onclick={() => prendreLettre(x)}>
              + « {x.lettre} » <span class="text-muted-foreground">— {x.signe}</span> <span class="text-primary">La rédaction : {x.reponse}</span></button>
          {/each}
          {#if propsCourrier.length}<AutresIa modele={modeles.courrier} {second} attente={demande === 'courrier'} onautres={() => proposerPage4('courrier', true)} />{/if}
        </div>

        <h3 class="etiquette mt-5 mb-2">Horoscope du séjour{d.signe ? ` · ${d.signe}` : ''}</h3>
        <Element cle="horoscope" page={4} titre="Horoscope imprimé (vide : pas imprimé)" valeur={horoscope} onia={d.signe ? () => proposerPage4('horoscope') : null}
                 onchanger={d.signe ? changerHoroscope : null} changer="Un autre horoscope proposé" onrefuser={horoscope.trim() ? () => { horoscope = ''; toucher() } : null}>
        <textarea rows="3" class="w-full rounded-lg border bg-background px-2 py-1 text-sm" maxlength="280" bind:value={horoscope} oninput={toucher} aria-label="Horoscope"></textarea>
        <p class="text-xs text-muted-foreground">Seul le signe est imprimé, jamais la date de naissance.</p>
        <div class="mt-2 grid min-w-0 gap-1.5 rounded-lg border border-dashed p-2">
          <div class="flex flex-wrap items-center justify-between gap-2">
            <span class="text-[0.7rem] font-medium tracking-wide text-muted-foreground uppercase">Pour l'IA (non imprimé)</span>
          </div>
          <label class="grid gap-1 text-sm">
            <span class="text-xs text-muted-foreground">Événement du séjour (facultatif) : l'horoscope brode dessus ; gardé pour les séjours suivants</span>
            <input class="w-full min-w-0 rounded-lg border bg-background px-2 py-1 text-sm" maxlength="200" bind:value={evenement} oninput={toucher}
                   placeholder="Ex. : soirée Eurovision, dort à la maison pour ne pas rentrer trop tard" aria-label="Événement du séjour" />
          </label>
          <div class="flex flex-wrap items-center justify-end gap-2">
            <Button size="sm" variant="outline" class="shrink-0" onclick={() => piocher('horoscope')} disabled={demande === 'banque:horoscope:une'}
                    title="3 horoscopes tirés de la banque d'inspiration (sans l'IA)">
              <Library class="size-3.5" aria-hidden="true" />{demande === 'banque:horoscope:une' ? '…' : 'Banque'}</Button>
            <Button size="sm" variant="outline" class="shrink-0" onclick={() => proposerPage4('horoscope')} disabled={demande === 'horoscope' || !d.signe}>
              <Sparkles class="size-3.5" aria-hidden="true" />{demande === 'horoscope' ? '…' : '3 horoscopes'}</Button>
          </div>
          {#each propsHoroscope as t}
            <button type="button" class="w-full rounded-md px-2 py-1 text-left text-sm break-words whitespace-normal hover:bg-secondary" onclick={() => { horoscope = t; toucher() }}>« {t} »</button>
          {/each}
          {#if propsHoroscope.length}<AutresIa modele={modeles.horoscope} {second} attente={demande === 'horoscope'} onautres={() => proposerPage4('horoscope', true)} />{/if}
        </div>
        </Element>

        <h3 class="etiquette mt-5 mb-2">Droit de réponse (le mot des hôtes)</h3>
        <Element cle="mot" page={4} titre="Le mot des hôtes" valeur={mot} onia={proposerMot} onchanger={() => { mot = ed.mot_defaut; toucher() }} changer="Mot par défaut">
        <textarea class="w-full rounded-lg border bg-background px-3 py-2 font-serif" rows="7" bind:value={mot} oninput={toucher} aria-label="Mot des hôtes"></textarea>
        <p class="mt-1 text-xs text-muted-foreground">Une ligne vide sépare les paragraphes. Signature : « {d.signature} » (Réglages › Le journal). Aucune date de naissance dans ce journal.</p>
        {#if motDejaParu}<p class="mt-1 text-sm text-destructive" role="alert">Ce mot a déjà paru pour {d.personne.prenom || d.personne.nom} : change-le, l'approbation le refusera.</p>{/if}
        <div class="mt-2 flex flex-wrap justify-end gap-2">
          <Button size="sm" variant="outline" onclick={() => piocher('mot')} disabled={demande === 'banque:mot:une'} title="3 mots tirés de la banque d'inspiration, jamais parus pour cette personne">
            <Library class="size-3.5" aria-hidden="true" />{demande === 'banque:mot:une' ? '…' : 'Banque'}</Button>
          <Button size="sm" variant="outline" onclick={() => proposerMot()} disabled={demande === 'mot'}>
            <Sparkles class="size-3.5" aria-hidden="true" />{demande === 'mot' ? '…' : '3 versions'}</Button>
        </div>
        {#if demande === 'mot'}<p class="text-xs text-muted-foreground">L'IA écrit…</p>{/if}
        {#if propsMot.length}
          <ul class="grid gap-1 rounded-lg border border-dashed p-1.5" aria-label="Droits de réponse proposés">
            {#each propsMot as t}
              <li><button type="button" class="w-full rounded-md px-2 py-1 text-left font-serif text-sm break-words whitespace-pre-line hover:bg-secondary" onclick={() => { mot = t; propsMot = []; toucher() }}>{t}</button></li>
            {/each}
            <li><AutresIa modele={modeles.mot} {second} attente={demande === 'mot'} onautres={() => proposerMot(true)} /></li>
          </ul>
        {/if}
        </Element>

        <div class="mt-5"></div>
        <Element cle="code" page={4} titre="Code-barres (en bas de la page 4)" valeur={codeBarres} onchanger={() => { codeBarres = ''; toucher() }} changer="Message par défaut">
        <label class="grid gap-1 text-sm"><span class="etiquette">Message caché dans le code-barres</span>
          <input class="rounded-lg border bg-background px-2 py-1" maxlength={d.code_barres_maxi} placeholder={d.code_barres_defaut} bind:value={codeBarres} oninput={toucher} /></label>
        <p class="text-xs text-muted-foreground">Un vrai code-barres, lisible par une appli de scan sur téléphone. Sans accents à la lecture ; {d.code_barres_maxi} caractères au plus. Vide : « {d.code_barres_defaut} ».</p>
        </Element>
      </section>
      </div>
    </div>

    <aside class="lg:sticky lg:top-6 lg:self-start" aria-label="Aperçu">
      <div class="mb-2 flex flex-wrap items-center justify-between gap-2">
        <h2 class="etiquette">Aperçu{modifie ? ' (enregistre pour mettre à jour)' : ''}</h2>
        <span class="flex gap-3 text-xs">
          <a class="inline-flex items-center gap-1 text-muted-foreground hover:text-foreground" href={`/api/recidives/${id}/pdf?mode=impose`}><Download class="size-3.5" aria-hidden="true" />PDF à imprimer</a>
          <a class="inline-flex items-center gap-1 text-muted-foreground hover:text-foreground" href={`/api/recidives/${id}/pdf?mode=lecture`}><Download class="size-3.5" aria-hidden="true" />PDF lecture</a>
        </span>
      </div>
      <div class="max-h-[78vh] overflow-y-auto rounded-xl border" bind:clientWidth={largeur}>
        <div style="height:{Math.round(3480 * echelle)}px;position:relative;overflow:hidden">
          <iframe title="Aperçu de La Récidive" src={`/api/recidives/${id}/apercu?mode=ecran&t=${tampon}`} scrolling="no"
                  style="position:absolute;top:0;left:0;width:600px;height:3480px;border:0;transform:scale({echelle});transform-origin:0 0"></iframe>
        </div>
      </div>
      <p class="mt-2 text-xs text-muted-foreground">Impression : A4 paysage, recto-verso bord court, puis plier en deux.</p>
    </aside>
  </div>
{:else if message}
  <p class="text-sm text-destructive" role="alert">{message}</p>
{:else}
  <p class="text-sm text-muted-foreground">Lecture…</p>
{/if}

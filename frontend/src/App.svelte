<script>
  // Navigation commune aux applis (0.2.0, revue en 0.17.0 et 0.37.0) : rail à gauche sur PC (l'icône de l'appli, son nom,
  // la version en bas), barre d'icônes collée en bas sur iPhone (lib/components/Rail.svelte). Entrées, dans cet ordre
  // (format.md § 1) : « À traiter » en premier (avec son nombre), les écrans de travail (Livrets, Archives), puis
  // « Connexion » et « Réglages » en dernier. L'appli s'ouvre sur Livrets (ECRAN_PRINCIPAL, lib/config.js) quand
  // l'adresse est vide ; une adresse précise ouvre toujours l'écran demandé (« #/a-traiter?tuile=… » : contrat 4, l'Anneau).
  // Une publication s'ouvre à #/livret/<id>, #/recidive/<id> ou #/eurovision/<id> ; son « ← » ramène à l'écran d'où l'on vient.
  import { onMount } from 'svelte'
  import { fly } from 'svelte/transition'
  import Newspaper from '@lucide/svelte/icons/newspaper'
  import Inbox from '@lucide/svelte/icons/inbox'
  import Network from '@lucide/svelte/icons/network'
  import SlidersHorizontal from '@lucide/svelte/icons/sliders-horizontal'
  import Archive from '@lucide/svelte/icons/archive'
  import TriangleAlert from '@lucide/svelte/icons/triangle-alert'
  import { api } from '$lib/api.js'
  import { NOM_APPLI, ICONE_APPLI, ECRAN_PRINCIPAL } from '$lib/config.js'
  import { filtre, fermerFiltre } from '$lib/avertissement.svelte.js'   // 0.31.5
  import { nav, ECRANS } from '$lib/navigation.svelte.js'
  import { Button } from '$lib/components/ui/button/index.js'
  import Rail from '$lib/components/Rail.svelte'
  import Changelog from '$lib/components/Changelog.svelte'
  import Connexion from './pages/Connexion.svelte'
  import EcranConnexion from './pages/EcranConnexion.svelte'
  import Livrets from './pages/Livrets.svelte'
  import Livret from './pages/Livret.svelte'
  import Recidive from './pages/Recidive.svelte'
  import ATraiter from './pages/ATraiter.svelte'
  import Reglages from './pages/Reglages.svelte'
  import Archives from './pages/Archives.svelte'
  import Fiche from './pages/Fiche.svelte'
  import Eurovision from './pages/Eurovision.svelte'

  // Menu : À traiter, puis le travail de l'appli, puis Connexion et Réglages
  const onglets = [
    { page: 'a-traiter', nom: 'À traiter', icone: Inbox },
    { page: 'livrets', nom: 'Livrets', icone: Newspaper },
    { page: 'archives', nom: 'Archives', icone: Archive },     // 0.20 : anciens numéros
    { page: 'connexion', nom: 'Connexion', icone: Network },
    { page: 'reglages', nom: 'Réglages', icone: SlidersHorizontal },
  ]
  const connues = onglets.map((o) => o.page)
  const PUBLICATIONS = ['livret', 'recidive', 'eurovision', 'fiche']

  let connecte = $state(null)
  let session = $state({ version: '', lecture_seule: false, lecture_seule_origine: '' })
  let route = $state(lireRoute())
  let compteur = $state(0)
  let changelog = $state(false)
  let retourFocus = $state(null)
  function ouvrirChangelog() { retourFocus = document.activeElement; changelog = true }

  function lireRoute() {
    const h = location.hash.replace(/^#\//, '')
    const m = h.match(/^livret\/(\d+)/)
    if (m) return { page: 'livret', id: +m[1] }
    const r = h.match(/^recidive\/(\d+)/)
    if (r) return { page: 'recidive', id: +r[1] }
    // 0.28 : « Good Evening Europe! », l'édition spéciale Eurovision (#/eurovision/<id>)
    const ev = h.match(/^eurovision\/(\d+)/)
    if (ev) return { page: 'eurovision', id: +ev[1] }
    // 0.23 : fiche complète d'une personne (#/fiche/<id>?retour=recidive/<id>)
    const f = h.match(/^fiche\/(\d+)(?:\?retour=([\w/-]+))?/)
    if (f) return { page: 'fiche', id: +f[1], retour: f[2] ?? '' }
    // 0.35 : « #/a-traiter?tuile=<id> » (l'Anneau) ouvre l'écran « À traiter » : ce qui suit « ? » est ignoré
    const page = h.split('?')[0]
    // Adresse vide : l'écran principal. Adresse inconnue : réécrite vers l'écran principal (l'adresse affichée dit vrai).
    return { page: connues.includes(page) ? page : ECRAN_PRINCIPAL }
  }

  // D'où l'on vient : le dernier écran du menu quitté pour une publication (ou sa fiche complète)
  function surChangement() {
    const avant = route.page
    route = lireRoute()
    if (ECRANS[avant] && PUBLICATIONS.includes(route.page)) nav.depuis = avant
    else if (ECRANS[route.page]) nav.depuis = ''
    compter()
  }
  if (location.hash && !connues.includes(location.hash.replace(/^#\//, '').split('?')[0]) && !PUBLICATIONS.some((p) => location.hash.startsWith('#/' + p + '/'))) {
    history.replaceState(null, '', '#/' + ECRAN_PRINCIPAL)
  }

  async function verifier() {
    try {
      const s = await api.get('/api/session')
      session = s
      connecte = s.connecte
      if (connecte) compter()
    } catch {
      connecte = false
    }
  }
  async function compter() {
    try { compteur = (await api.get('/api/a-traiter')).total } catch { /* sans gravité */ }
  }
  async function deconnecter() {
    try { await api.post('/api/deconnexion') } catch { /* déjà déconnecté */ }
    connecte = false
  }
  // L'entrée du menu qui reste allumée : l'écran d'où l'on vient pour une publication, sinon l'écran lui-même
  const actif = $derived(PUBLICATIONS.includes(route.page)
    ? (ECRANS[nav.depuis] ? nav.depuis : route.page === 'eurovision' ? 'a-traiter' : 'livrets')
    : route.page)
  const entrees = $derived(onglets.map((o) => (o.page === 'a-traiter' && compteur > 0 ? { ...o, compteur } : o)))

  onMount(verifier)
</script>

<svelte:window onhashchange={surChangement} />

{#if connecte === false}
  <Connexion onconnecte={verifier} />
{:else if connecte}
  <!-- Fenêtre des nouveautés ouverte : tout le reste est inerte -->
  <div class="md:pl-52" inert={changelog}>
    <Rail nom={NOM_APPLI} icone={ICONE_APPLI} {entrees} liens={[]} page={actif} version={session.version} onversion={ouvrirChangelog} />

    <main
      class="mx-auto max-w-6xl px-[max(1rem,env(safe-area-inset-left))] pt-[calc(1.25rem+env(safe-area-inset-top))] pb-[calc(6rem+env(safe-area-inset-bottom))] md:px-8 md:pt-8 md:pb-10"
    >
      {#if session.lecture_seule}
        <p class="mb-4 rounded-xl border border-primary/50 px-4 py-2 text-secondaire" role="status">
          Lecture seule : Gazette prépare et montre les publications, mais n'imprime rien
          ({session.lecture_seule_origine === 'maison' ? 'décidé pour toute la maison' : 'décidé pour cette appli'}).
        </p>
      {/if}
      {#if filtre.message}
        <!-- 0.31.5 : sujets interdits pas tous lus ; les propositions sont là, à relire avec soin (choix du propriétaire) -->
        <div class="mb-4 flex items-start gap-3 rounded-xl border border-relancer/60 bg-relancer/10 px-4 py-2 text-secondaire" role="alert">
          <TriangleAlert class="mt-2 size-4 shrink-0 text-relancer" aria-hidden="true" />
          <p class="min-w-0 flex-1 self-center break-words">
            <b>Filtre des sujets interdits incomplet.</b> Les propositions ont été faites sans tout vérifier : {filtre.message}.
            Relis-les avant de les garder, ou relance quand carnet répond.
          </p>
          <Button variant="outline" size="sm" class="shrink-0" onclick={fermerFiltre}>Fermer</Button>
        </div>
      {/if}
      {#key route.page + (route.id ?? '')}
        <div in:fly={{ y: 6, duration: 180 }}>
          {#if route.page === 'livret'}
            <Livret id={route.id} onchange={compter} ondeconnecte={() => (connecte = false)} />
          {:else if route.page === 'fiche'}
            <Fiche id={route.id} retour={route.retour} ondeconnecte={() => (connecte = false)} />
          {:else if route.page === 'eurovision'}
            <Eurovision id={route.id} onchange={compter} ondeconnecte={() => (connecte = false)} />
          {:else if route.page === 'recidive'}
            <Recidive id={route.id} onchange={compter} ondeconnecte={() => (connecte = false)} />
          {:else if route.page === 'a-traiter'}
            <ATraiter onchange={compter} ondeconnecte={() => (connecte = false)} />
          {:else if route.page === 'connexion'}
            <EcranConnexion lectureSeule={session.lecture_seule} ondeconnecte={() => (connecte = false)} />
          {:else if route.page === 'archives'}
            <Archives ondeconnecte={() => (connecte = false)} />
          {:else if route.page === 'reglages'}
            <Reglages {session} {deconnecter} onversion={ouvrirChangelog} />
          {:else}
            <Livrets ondeconnecte={() => (connecte = false)} />
          {/if}
        </div>
      {/key}
    </main>
  </div>
  <Changelog ouvert={changelog} retour={retourFocus} onferme={() => (changelog = false)} />
{/if}

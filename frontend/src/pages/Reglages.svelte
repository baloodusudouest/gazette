<script>
  // « Réglages » (0.37.0, I3) : par blocs, dans l'ordre commun — Les publications (une carte par publication : la Gazette,
  // La Récidive, l'édition spéciale Eurovision, puis l'IA du PC), Simuler une publication, Règles, Restaurer les réglages,
  // le Journal commun, les lignes d'état (Données, Écriture, Impression, Rendu PDF), la version et la déconnexion.
  // Banque d'inspiration, Top 5, envois vers carnet et Paperless sont dans Connexion, sous la fiche de leur service.
  // Un réglage qui a sa place sous la fiche d'un lien (`reglages` de la fiche) n'est montré que là.
  import { onMount } from 'svelte'
  import { api } from '$lib/api.js'
  import { NOM_APPLI } from '$lib/config.js'
  import { phrase } from '$lib/format.js'
  import { dateCourte } from '$lib/dates.ts'
  import { Button } from '$lib/components/ui/button/index.js'
  import Champ from '$lib/components/Champ.svelte'
  import Interrupteur from '$lib/components/Interrupteur.svelte'
  import Journal from '$lib/components/Journal.svelte'
  import Repliable from '$lib/components/Repliable.svelte'
  import BoutonMaintenu from '$lib/components/BoutonMaintenu.svelte'
  import Attente from '$lib/components/Attente.svelte'

  let { session, deconnecter, onversion = () => {} } = $props()
  let r = $state(null)
  let journal = $state(null)           // le Journal est rechargé par journal.lire(), jamais recréé
  let ailleurs = $state(new Set())      // clés de réglage montrées sous la fiche d'un lien (Connexion)

  // Noms affichés : la table du serveur (`libelles`) ; jamais le nom technique d'une clé inconnue
  const nom = (cle) => r?.libelles?.[cle] ?? r?.champs?.[cle]?.libelle ?? 'Un autre réglage'

  // ------------------------------------------------------------ les publications
  let j = $state(null)
  let ancien = $state(null)
  let messageJ = $state('')
  let envoiJ = $state(false)
  let erreursJ = $state({})
  // Le sélecteur de couleur rend « #9e1b1b » pour « #9E1B1B » : ce n'est pas un changement
  const change = (k) => (k === 'accent' ? String(j[k]).toLowerCase() !== String(ancien[k]).toLowerCase() : j[k] !== ancien[k])
  const modifie = $derived(!!j && !!ancien && Object.keys(j).some(change))
  const montre = (cle) => !ailleurs.has(cle)

  async function lire() {
    try {
      r = await api.get('/api/reglages')
      j = { ...(r.reglages ?? r.journal) }
      ancien = { ...j }
    } catch { /* déconnecté */ }
  }
  async function lireAilleurs() {
    try {
      const rep = await fetch('/api/maison/services', { credentials: 'same-origin', headers: { Accept: 'application/json' } })
      if (!rep.ok) return
      ailleurs = new Set(((await rep.json()).services ?? []).flatMap((s) => (s.reglages ?? []).map((x) => x.cle)))
    } catch { /* sans gravité : tout reste montré ici */ }
  }
  async function enregistrer(e) {
    e.preventDefault()
    envoiJ = true; messageJ = ''; erreursJ = {}
    try {
      const corps = Object.fromEntries(Object.keys(j).filter(change).map((k) => [k, j[k]]))
      await api.put('/api/reglages', corps)
      await lire()
      journal?.lire()
      messageJ = 'Enregistré : vaut aussitôt pour tous les aperçus et les PDF.'
    } catch (err) {
      if (err.champ) erreursJ = { [err.champ]: err.message }
      else messageJ = err.message
    }
    envoiJ = false
  }
  // Hauteur d'un grand texte = sa longueur : jamais de défilement dans le champ (la page défile)
  function auto(node) {
    const ajuster = () => { node.style.height = 'auto'; node.style.height = node.scrollHeight + 2 + 'px' }
    ajuster()
    node.addEventListener('input', ajuster)
    const o = new ResizeObserver(ajuster)
    o.observe(node)
    return { update: ajuster, destroy() { node.removeEventListener('input', ajuster); o.disconnect() } }
  }

  // ------------------------------------------------------------ restaurer
  let rest = $state({ ouvert: false, dates: [], le: '', diff: null, version: '', message: '', attente: false, confirmer: false })
  function valeur(v) {
    if (typeof v === 'boolean') return v ? 'oui' : 'non'
    if (v === null || v === undefined || v === '') return '(vide)'
    const s = String(v)
    return s.length > 80 ? s.slice(0, 79) + '…' : s
  }
  async function ouvrirRestaurer() {
    rest = { ouvert: true, dates: [], le: '', diff: null, version: '', message: '', attente: true, confirmer: false }
    try { rest.dates = (await api.get('/api/restaurer')).dates; rest.le = rest.dates[0] ?? ''; if (rest.le) await voirDifferences() }
    catch (err) { rest.message = err.message }
    rest.attente = false
  }
  async function voirDifferences() {
    rest.diff = null; rest.message = ''; rest.attente = true; rest.confirmer = false
    try { const v = await api.get('/api/restaurer?le=' + encodeURIComponent(rest.le)); rest.diff = v.differences; rest.version = v.version }
    catch (err) { rest.message = err.message }
    rest.attente = false
  }
  async function confirmerRestaurer() {
    rest.attente = true; rest.message = ''
    try {
      const r2 = await api.post('/api/restaurer', { le: rest.le })
      await lire()
      journal?.lire()
      rest.diff = []
      const faits = r2.appliques ?? r2.restaures ?? []
      rest.message = faits.length ? `Réglages du ${dateCourte(rest.le)} remis : ${faits.length} changé${faits.length > 1 ? 's' : ''}.` : (r2.message ?? 'Rien à restaurer.')
    } catch (err) { rest.message = err.message }
    rest.confirmer = false
    rest.attente = false
  }

  // ------------------------------------------------------------ simuler une publication (essai à part, jamais compté)
  let sim = $state({ carnet: true, personnes: [], essais: [], q: '', propositions: [], contact: null, personne: '', publication: 'recidive', message: '', attente: false })
  let minuteurSim = null
  async function lireEssais() {
    try {
      const [l, e, c2] = await Promise.all([api.get('/api/livrets'), api.get('/api/essais'), api.get('/api/carnet/suggestions')])
      sim.personnes = l.livrets.map((x) => ({ id: x.id, nom: x.nom }))
      sim.essais = e.essais
      sim.carnet = c2.actif
    } catch { /* déconnecté */ }
  }
  function chercherContact() {
    clearTimeout(minuteurSim)
    sim.contact = null
    minuteurSim = setTimeout(async () => {
      try { sim.propositions = sim.q.trim().length >= 2 ? (await api.get(`/api/carnet/suggestions?q=${encodeURIComponent(sim.q.trim())}`)).suggestions : [] }
      catch { sim.propositions = [] }
    }, 250)
  }
  function prendreContact(c2) { sim.contact = c2; sim.q = c2.nom; sim.propositions = [] }
  async function simuler() {
    sim.attente = true; sim.message = ''
    try {
      const corps = sim.carnet ? { carnet_id: sim.contact.carnet_id, journal: sim.publication } : { personne_id: +sim.personne, journal: sim.publication }
      location.hash = (await api.post('/api/essais', corps)).lien
    }
    catch (err) { sim.message = err.message }
    sim.attente = false
  }
  let simEuro = $state({ soirees: null, soiree: '', message: '', attente: false })
  async function lireSoirees() {
    try { simEuro.soirees = (await api.get('/api/eurovision/soirees')).soirees }
    catch (err) { simEuro.soirees = []; simEuro.message = err.message }
  }
  async function simulerEuro() {
    simEuro.attente = true; simEuro.message = ''
    try { location.hash = (await api.post('/api/essais', { journal: 'eurovision', soiree_id: +simEuro.soiree })).lien }
    catch (err) { simEuro.message = err.message }
    simEuro.attente = false
  }
  async function supprimerEssai(x) {
    try {
      await api.del(`/api/essais/${x.journal}/${x.id}`)
      await lireEssais()
      journal?.lire()
    } catch (err) { sim.message = err.message }
  }

  // ------------------------------------------------------------ lignes d'état (GET /api/etat)
  let etat = $state(null)
  let erreurEtat = $state(false)
  async function lireEtat() { try { etat = await api.get('/api/etat') } catch { erreurEtat = true } }
  const lectureSeule = $derived(etat ? etat.lecture_seule : session.lecture_seule)
  const origineLS = $derived(etat ? etat.origine_lecture_seule : session.lecture_seule_origine)

  onMount(() => { lire(); lireAilleurs(); lireEssais(); lireEtat() })
</script>

{#snippet texte(cle, extra = '')}
  {@const ch = r.champs[cle]}
  <Champ label={ch.libelle} aide={phrase(ch.aide)} erreur={erreursJ[cle] ?? ''} class={extra}>
    <input class="h-(--hauteur-bouton) min-w-0 rounded-lg border border-input bg-card px-3 text-courant outline-none focus:border-ring" maxlength={ch.maxi} bind:value={j[cle]} />
  </Champ>
{/snippet}

{#snippet grandTexte(cle)}
  {@const ch = r.champs[cle]}
  <Champ label={ch.libelle} aide={phrase(ch.aide)} erreur={erreursJ[cle] ?? ''} class="sm:col-span-2">
    <textarea use:auto={j[cle]} rows="3" class="w-full min-w-0 resize-none overflow-hidden rounded-lg border border-input bg-card px-3 py-2 font-serif text-courant outline-none focus:border-ring"
              maxlength={ch.maxi} bind:value={j[cle]}></textarea>
  </Champ>
{/snippet}

<header class="mb-5">
  <h1 class="titre">Réglages</h1>
</header>

<div class="flex min-w-0 flex-col gap-4">
  {#if j && r}
    <form class="flex min-w-0 flex-col gap-4 rounded-2xl border bg-card p-5" aria-label="Les publications" onsubmit={enregistrer}>
      <div>
        <h2 class="text-intertitre font-semibold">Les publications</h2>
        <p class="mt-1 text-secondaire text-muted-foreground">Ce qui est propre à chaque publication. Un mot des hôtes déjà écrit dans une publication est gardé ; les autres prennent le mot par défaut.</p>
      </div>

      <section class="flex min-w-0 flex-col gap-3 rounded-xl border bg-background p-4" aria-label="La Gazette" data-publication="gazette">
        <h3 class="text-courant font-semibold">La Gazette</h3>
        <p class="text-secondaire text-muted-foreground">Le livret d'un invité, au premier séjour : le monde tel qu'il était le jour de sa naissance.</p>
        <div class="grid gap-3 sm:grid-cols-2">
          {#each ['titre', 'sous_titre', 'lieu', 'lieu_detail', 'village', 'chez', 'signature'] as cle}{@render texte(cle)}{/each}
          {@render grandTexte('mot_modele')}
          <label class="flex items-center gap-3 text-secondaire">
            <input type="color" class="h-9 w-12 rounded border bg-background" bind:value={j.accent} />
            <span><span class="text-muted-foreground">{r.champs.accent.libelle}</span> · {j.accent}</span>
          </label>
          {#if montre('larousse')}
            <div class="flex items-center justify-between gap-3 text-secondaire">
              <span id="reglage-larousse">Utiliser Larousse, Journaux de l'année (1966 à 2003)</span>
              <Interrupteur bind:coche={j.larousse} libelleId="reglage-larousse" />
            </div>
          {/if}
        </div>
      </section>

      <section class="flex min-w-0 flex-col gap-3 rounded-xl border bg-background p-4" aria-label="La Récidive" data-publication="recidive">
        <h3 class="text-courant font-semibold">La Récidive</h3>
        <p class="text-secondaire text-muted-foreground">La publication à scandale qui remplace la Gazette à partir du deuxième séjour. Valeurs par défaut des nouvelles éditions ; chaque édition reste modifiable.</p>
        <div class="grid gap-3 sm:grid-cols-2">
          {#each ['r_titre', 'r_accroche_femme', 'r_accroche_homme', 'r_accroche_autre'] as cle}{@render texte(cle)}{/each}
          {@render grandTexte('r_mot_modele')}
        </div>
      </section>

      <section class="flex min-w-0 flex-col gap-3 rounded-xl border bg-background p-4" aria-label="Livret Eurovision" data-publication="eurovision">
        <h3 class="text-courant font-semibold">Le livret Eurovision (Douze points)</h3>
        <p class="text-secondaire text-muted-foreground">Un livret de 4 pages par soirée clôturée dans Douze points (finale ou demi-finale), relu ici avant impression. Éteint : Douze points n'est plus lu et rien n'apparaît dans À traiter.</p>
        <div class="grid gap-3 sm:grid-cols-2">
          {@render texte('e_titre')}
          {#if montre('eurovision')}
            <div class="flex items-center justify-between gap-3 self-end text-secondaire">
              <span id="reglage-eurovision">Préparer le livret après chaque soirée</span>
              <Interrupteur bind:coche={j.eurovision} libelleId="reglage-eurovision" />
            </div>
          {:else}
            <p class="self-end text-secondaire text-muted-foreground">Allumer ou éteindre : Connexion › Douze points.</p>
          {/if}
        </div>
      </section>

      {#if montre('modele_second')}
        <section class="flex min-w-0 flex-col gap-3 rounded-xl border bg-background p-4" aria-label="L'IA du PC" data-publication="ia">
          <h3 class="text-courant font-semibold">L'IA du PC</h3>
          <p class="text-secondaire text-muted-foreground">Le premier jet vient du modèle de la stack ; le bouton « Autres propositions » redemande la même chose à un second modèle. Commun à toutes les publications.</p>
          <div class="grid gap-3 sm:grid-cols-2">
            <Champ label={r.champs.modele_second.libelle} aide={phrase(r.champs.modele_second.aide)} erreur={erreursJ.modele_second ?? ''}>
              <input class="h-(--hauteur-bouton) min-w-0 rounded-lg border border-input bg-card px-3 font-mono text-courant outline-none focus:border-ring" maxlength={r.champs.modele_second.maxi}
                     bind:value={j.modele_second} placeholder="(vide : pas de bouton)" spellcheck="false" autocomplete="off" />
            </Champ>
          </div>
        </section>
      {/if}

      <div class="flex flex-wrap items-center gap-3">
        <Button type="submit" attente={!modifie} disabled={envoiJ}>{envoiJ ? 'Enregistrement…' : 'Enregistrer'}</Button>
        {#if messageJ}<span class="text-secondaire" role="status">{messageJ}</span>{/if}
      </div>
    </form>
  {:else}
    <Attente forme="liste" nombre={4} libelle="Lecture des réglages" />
  {/if}

  <section class="rounded-2xl border bg-card p-5" aria-label="Simuler une publication">
    <h2 class="text-intertitre font-semibold">Simuler une publication</h2>
    <p class="mt-1 text-secondaire text-muted-foreground">Pour essayer les réglages : une publication d'essai à part pour un contact de carnet (sa fiche de Gazette sert si elle existe ; sinon une fiche d'essai est faite d'après carnet et part avec l'essai). La Gazette demande une date de naissance complète. Elle ne compte jamais (N°, déjà paru, carnet, archives, Home Assistant) et se supprime d'un geste.</p>
    <div class="mt-3 flex flex-wrap items-center gap-2">
      {#if sim.carnet}
        <div class="relative min-w-0 flex-1 sm:max-w-xs">
          <input class="h-(--hauteur-bouton) w-full rounded-lg border border-input bg-card px-3 text-courant outline-none focus:border-ring" bind:value={sim.q} oninput={chercherContact}
                 placeholder="Chercher dans carnet…" autocomplete="off" aria-label="Contact de carnet" />
          {#if sim.propositions.length}
            <ul class="absolute z-10 mt-1 grid w-full gap-0.5 rounded-xl border bg-background p-1 shadow-lg" aria-label="Contacts de carnet">
              {#each sim.propositions as c2 (c2.carnet_id ?? c2.nom)}
                <li><Button variant="ghost" class="h-auto min-h-(--hauteur-bouton) w-full justify-start py-2 text-left font-normal whitespace-normal" onclick={() => prendreContact(c2)}>
                  {c2.nom}{#if !c2.naissance}<span class="text-muted-foreground"> · date incomplète</span>{/if}</Button></li>
              {/each}
            </ul>
          {/if}
        </div>
      {:else}
        <select class="h-(--hauteur-bouton) min-w-0 flex-1 rounded-lg border border-input bg-card px-2 text-courant sm:max-w-xs" bind:value={sim.personne} aria-label="Personne">
          <option value="">Choisir une personne…</option>
          {#each sim.personnes as p}<option value={p.id}>{p.nom}</option>{/each}
        </select>
      {/if}
      <div class="flex gap-1.5" role="radiogroup" aria-label="Publication à simuler">
        {#each [['gazette', 'La Gazette'], ['recidive', 'La Récidive']] as [cle, nomPub]}
          <Button role="radio" aria-checked={sim.publication === cle} variant={sim.publication === cle ? 'default' : 'outline'} onclick={() => (sim.publication = cle)}>{nomPub}</Button>
        {/each}
      </div>
      <Button variant="outline" onclick={simuler} disabled={(sim.carnet ? !sim.contact : !sim.personne) || sim.attente}>{sim.attente ? 'Création…' : 'Simuler'}</Button>
    </div>
    {#if sim.message}<p class="mt-2 text-secondaire text-destructive" role="alert">{sim.message}</p>{/if}
    <div class="mt-3 flex flex-wrap items-center gap-2 border-t pt-3">
      <span class="text-secondaire text-muted-foreground">Livret Eurovision :</span>
      {#if simEuro.soirees === null}
        <Button variant="outline" onclick={lireSoirees}>Lire les soirées de Douze points</Button>
      {:else if simEuro.soirees.length}
        <select class="h-(--hauteur-bouton) min-w-0 flex-1 rounded-lg border border-input bg-card px-2 text-courant sm:max-w-xs" bind:value={simEuro.soiree} aria-label="Soirée Douze points">
          <option value="">Choisir une soirée clôturée…</option>
          {#each simEuro.soirees as so (so.id)}<option value={so.id}>{so.nom} ({so.annee ?? ''})</option>{/each}
        </select>
        <Button variant="outline" onclick={simulerEuro} disabled={!simEuro.soiree || simEuro.attente}>{simEuro.attente ? 'Création…' : 'Simuler'}</Button>
      {:else if !simEuro.message}<span class="text-secondaire text-muted-foreground">Aucune soirée clôturée dans Douze points.</span>{/if}
      {#if simEuro.message}<span class="text-secondaire text-destructive" role="alert">{simEuro.message}</span>{/if}
    </div>
    {#if sim.essais.length}
      <Repliable class="mt-3" titre="Essais en cours" nombre={sim.essais.length}>
        <ul class="grid gap-1.5 p-1 text-secondaire" aria-label="Essais en cours">
          {#each sim.essais as x (x.journal + x.id)}
            <li class="flex flex-wrap items-center justify-between gap-2 rounded-lg border px-3 py-1.5">
              <a class="min-w-0 break-words hover:text-app-texte" href={x.lien}>{x.journal === 'recidive' ? `La Récidive N° ${x.numero}` : x.journal === 'eurovision' ? `Livret Eurovision ${x.numero}` : 'La Gazette'} d'essai · {x.nom}</a>
              <BoutonMaintenu forme="bouton" nom="Supprimer" onconfirme={() => supprimerEssai(x)} />
            </li>
          {/each}
        </ul>
      </Repliable>
    {/if}
  </section>

  <section class="rounded-2xl border bg-card p-5" aria-label="Règles">
    <h2 class="text-intertitre font-semibold">Règles</h2>
    <ul class="mt-2 list-disc space-y-1 pl-5 text-secondaire text-muted-foreground">
      <li>La une : le jour même, sinon la veille, la semaine, le mois ; la portée est écrite au-dessus du titre.</li>
      <li>Drames (décès, attentats, catastrophes…) : jamais choisis seuls, sur aucun bloc ; visibles à la relecture avec leur raison.</li>
      <li>Textes en anglais : proposés en repli, jamais choisis seuls.</li>
      <li>L'année est toujours affichée ; l'âge en chiffres, jamais.</li>
      <li>Anniversaire à 14 jours ou moins du séjour : phrases proposées dans À traiter.</li>
    </ul>
  </section>

  <section class="flex min-w-0 flex-col gap-4 rounded-2xl border bg-card p-5" aria-label="Restaurer les réglages">
    <div>
      <h2 class="text-intertitre font-semibold">Restaurer les réglages</h2>
      <p class="mt-1 text-secondaire text-muted-foreground">Reprendre les réglages d'un jour gardé par l'Anneau (rien d'autre : ni fiches, ni livrets, ni mot de passe). Choisis une date, vérifie ce qui changerait, puis confirme.</p>
    </div>
    {#if !rest.ouvert}
      <div><Button variant="outline" onclick={ouvrirRestaurer}>Voir les sauvegardes</Button></div>
    {:else}
      {#if rest.dates.length}
        <Champ label="Sauvegarde du">
          <select class="h-(--hauteur-bouton) min-w-0 rounded-lg border border-input bg-card px-3 text-courant outline-none focus:border-ring" bind:value={rest.le} onchange={voirDifferences} disabled={rest.attente}>
            {#each rest.dates as d}<option value={d}>{dateCourte(d)}</option>{/each}
          </select>
        </Champ>
      {/if}
      {#if rest.diff && rest.diff.length}
        <Repliable titre="Différences" nombre={rest.diff.length}>
          <ul class="grid gap-2 p-1 text-secondaire" aria-label="Différences">
            {#each rest.diff as d}
              <li class="min-w-0 rounded-lg border bg-background px-3 py-2">
                <span class="block text-muted-foreground">{nom(d.cle)}</span>
                <span class="block break-words"><span class="text-muted-foreground line-through">{valeur(d.actuel)}</span> <span aria-hidden="true">→</span><span class="sr-only">devient</span> {valeur(d.sauve)}</span>
              </li>
            {/each}
          </ul>
        </Repliable>
        {#if rest.confirmer}
          <div class="flex flex-wrap items-center gap-2" role="group" aria-label="Confirmer la restauration">
            <span class="text-secondaire">Remplacer {rest.diff.length} réglage{rest.diff.length > 1 ? 's' : ''} ?</span>
            <Button variant="valider" onclick={confirmerRestaurer} disabled={rest.attente}>Confirmer</Button>
            <Button variant="outline" onclick={() => (rest.confirmer = false)}>Annuler</Button>
          </div>
        {:else}
          <div class="flex flex-wrap items-center gap-3">
            <Button onclick={() => (rest.confirmer = true)} disabled={rest.attente}>Restaurer</Button>
            <span class="text-petit text-muted-foreground">Sauvegarde faite par Gazette {rest.version || '?'}.</span>
          </div>
        {/if}
      {:else if rest.diff && !rest.message}
        <p class="text-secondaire text-muted-foreground">Rien à restaurer : les réglages actuels sont ceux de cette sauvegarde.</p>
      {:else if !rest.dates.length && !rest.attente && !rest.message}
        <p class="text-secondaire text-muted-foreground" role="status">L'Anneau n'a encore aucune sauvegarde de cette appli.</p>
      {/if}
      {#if rest.attente}<p class="text-secondaire text-muted-foreground" role="status">Lecture chez l'Anneau…</p>{/if}
      {#if rest.message}<p class="text-secondaire" role="status">{rest.message}</p>{/if}
    {/if}
  </section>

  <div class="min-w-0"><Journal bind:this={journal} onchange={() => { lire(); lireEssais() }} /></div>

  <section class="rounded-2xl border bg-card p-5" aria-label="État">
    <h2 class="text-intertitre font-semibold">État</h2>
    <dl class="mt-3 grid gap-x-6 gap-y-2 text-secondaire sm:grid-cols-[auto_1fr]">
      <dt class="text-muted-foreground">Données</dt>
      <dd>{#if etat}{etat.donnees_ecriture ? 'écriture possible' : 'écriture refusée'}{:else if erreurEtat}état indisponible{:else}lecture…{/if}</dd>
      <dt class="text-muted-foreground">Écriture</dt>
      <dd>{lectureSeule ? 'lecture seule' : 'permise'}</dd>
      <dt class="text-muted-foreground">Impression</dt>
      <dd>{lectureSeule ? `lecture seule (${origineLS === 'maison' ? 'toute la maison' : 'cette appli'}), rien ne part à l'imprimante` : "chaque numéro se télécharge en PDF, à imprimer depuis l'ordinateur"}</dd>
      <dt class="text-muted-foreground">Rendu PDF</dt>
      <dd>{#if r}{r.rendu?.polices ? 'polices présentes' : 'polices absentes'}{:else}lecture…{/if}</dd>
    </dl>
    {#if lectureSeule}
      <p class="mt-2 text-secondaire text-muted-foreground">L'appli lit tout mais n'écrit nulle part hors de chez elle. Les réglages restent modifiables : ils sont à l'appli.</p>
    {/if}
  </section>
</div>

<p class="mt-6 flex items-center justify-between gap-3 text-secondaire text-muted-foreground">
  <Button variant="ghost" onclick={onversion} aria-haspopup="dialog" aria-label={`Nouveautés de la version ${session.version}`}>{NOM_APPLI} {session.version}</Button>
  <Button variant="outline" onclick={deconnecter}>Se déconnecter</Button>
</p>

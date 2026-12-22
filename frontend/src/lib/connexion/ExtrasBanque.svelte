<script>
  // Sous la fiche « Banque d'inspiration » de Connexion (0.37.0, ex-bloc de Réglages) : ce que la banque contient, Importer,
  // Exporter, Vider (par sorte) et Tout vider. Vider et Tout vider sont des BoutonMaintenu (appui maintenu sur PC, deux temps
  // sur écran tactile), jamais une question du navigateur. Rien ne s'imprime sans le choix du propriétaire dans l'éditeur.
  import { onMount } from 'svelte'
  import Upload from '@lucide/svelte/icons/upload'
  import Download from '@lucide/svelte/icons/download'
  import { api } from '$lib/api.js'
  import { Button } from '$lib/components/ui/button/index.js'
  import BoutonMaintenu from '$lib/components/BoutonMaintenu.svelte'

  let { lectureSeule = false } = $props()
  let comptes = $state(null)
  let noms = $state({})
  let message = $state('')
  let attente = $state(false)
  let champ = $state(null)

  async function lire() {
    try { const r = await api.get('/api/banque'); comptes = r.comptes; noms = r.noms } catch { /* déconnecté */ }
  }
  async function importer(e) {
    const fichiers = [...(e.currentTarget.files ?? [])]
    e.currentTarget.value = ''
    if (!fichiers.length) return
    attente = true; message = ''
    const lignes = []
    for (const f of fichiers) {
      try {
        const r = await api.post('/api/banque/import', { texte: await f.text(), source: f.name })
        comptes = r.comptes
        const ajout = Object.entries(r.ajoutes).filter(([, n]) => n).map(([k, n]) => `${n} ${noms[k]?.toLowerCase() ?? k}`).join(', ')
        const ecarts = Object.entries(r.ecartes).map(([k, n]) => `${n} ${k}`).join(', ')
        lignes.push(`${f.name} : ${ajout || 'rien de neuf'}${r.deja ? ` ; ${r.deja} déjà dans la banque` : ''}${ecarts ? ` ; écartés : ${ecarts}` : ''}.`)
      } catch (err) { lignes.push(`${f.name} : ${err.message}`) }
    }
    message = lignes.join(' ')
    attente = false
  }
  async function vider(sorte) {
    try {
      const r = await api.del(`/api/banque${sorte ? `?sorte=${sorte}` : ''}`)
      comptes = r.comptes
      message = `${r.retires} texte${r.retires > 1 ? 's' : ''} retiré${r.retires > 1 ? 's' : ''}${sorte ? ` (${noms[sorte]?.toLowerCase() ?? sorte})` : ''}.`
    } catch (err) { message = err.message }
  }
  const plein = $derived(!!comptes && Object.values(comptes).some(Boolean))
  onMount(lire)
</script>

<section class="mt-4 flex min-w-0 flex-col gap-3 rounded-2xl border bg-card p-5" aria-label="Banque d'inspiration : importer, exporter, vider" data-extras="banque">
  <div>
    <h2 class="text-intertitre font-semibold">Contenu de la banque</h2>
    <p class="mt-1 text-secondaire text-muted-foreground">Rumeurs, horoscopes, mots des hôtes, titres scandale et courrier des lecteurs, importés d'un fichier texte. Le bouton « Banque » des éditeurs y pioche des propositions, même sans l'IA du PC.</p>
  </div>
  {#if comptes}
    <ul class="grid grid-cols-2 gap-2 sm:grid-cols-3 lg:grid-cols-5" aria-label="Contenu de la banque">
      {#each Object.entries(comptes) as [sorte, n]}
        <li class="flex min-w-0 flex-col gap-2 rounded-xl border bg-background px-3 py-2">
          <span class="text-grand font-semibold tabular-nums">{n}</span>
          <span class="text-petit text-muted-foreground">{noms[sorte]}</span>
          {#if n}<BoutonMaintenu forme="bouton" nom="Vider" class="self-start" onconfirme={() => vider(sorte)} />{/if}
        </li>
      {/each}
    </ul>
  {/if}
  <div class="flex flex-wrap items-center gap-2" role="group" aria-label="Gestes de la banque">
    <Button variant="outline" onclick={() => champ?.click()} disabled={attente || lectureSeule}><Upload aria-hidden="true" />{attente ? 'Import…' : 'Importer'}</Button>
    <Button variant="outline" href="/api/banque/export"><Download aria-hidden="true" />Exporter</Button>
    {#if plein}<BoutonMaintenu forme="bouton" nom="Tout vider" onconfirme={() => vider('')} />{/if}
    <input bind:this={champ} type="file" accept=".txt,.md,text/plain,text/markdown" multiple class="sr-only" tabindex="-1" onchange={importer} aria-label="Fichier de la banque" />
  </div>
  <p class="text-petit text-muted-foreground">Format : sections « # RUMEURS », « # HOROSCOPES », « # MOTS », « # TITRES », « # COURRIER », puis une ligne « - texte » par élément (courrier : « lettre ::: signature ::: réponse »). Balises : {'{prenom}'}, {'{salut}'}, {'{chez}'}, {'{il}'}, {'{e}'}, {'{village}'} (Réglages › Les publications › Nom du village). Les doublons sont ignorés : tu peux réimporter sans risque. Exporte d'abord si tu veux garder une copie avant de vider.</p>
  {#if message}<p class="text-secondaire" role="status">{message}</p>{/if}
</section>

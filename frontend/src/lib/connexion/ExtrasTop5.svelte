<script>
  // Sous la fiche « Top 5 culturel » de Connexion (0.37.0, ex-bloc de Réglages) : Télécharger le fichier, Copier le prompt,
  // Importer, et « Vider » (retire le fichier importé : l'appli revient au fichier livré avec elle ; BoutonMaintenu).
  import { onMount } from 'svelte'
  import Upload from '@lucide/svelte/icons/upload'
  import Download from '@lucide/svelte/icons/download'
  import Copy from '@lucide/svelte/icons/copy'
  import { api } from '$lib/api.js'
  import { dateCourte } from '$lib/dates.ts'
  import { Button } from '$lib/components/ui/button/index.js'
  import BoutonMaintenu from '$lib/components/BoutonMaintenu.svelte'

  let { lectureSeule = false } = $props()
  let c = $state(null)
  let message = $state('')
  let copie = $state(false)
  let voirPrompt = $state(false)
  let champ = $state(null)

  async function lire() { try { c = await api.get('/api/culture') } catch { /* déconnecté */ } }
  async function importer(e) {
    const f = e.currentTarget.files?.[0]
    e.currentTarget.value = ''
    if (!f) return
    message = ''
    try {
      const etat = await api.post('/api/culture/import', { texte: await f.text() })
      message = `Fichier importé : ${etat.lignes} lignes, ${etat.annees[0]} à ${etat.annees[1]}. Les livrets déjà préparés gardent leur texte ; « Remplir depuis le top 5 » dans un livret le met à jour.`
      await lire()
    } catch (err) { message = err.message }
  }
  async function vider() {
    try {
      await api.del('/api/culture')
      message = "Fichier importé retiré : la version livrée avec l'appli est rétablie."
      await lire()
    } catch (err) { message = err.message }
  }
  async function copier() {
    try { await navigator.clipboard.writeText(c.prompt); copie = true; setTimeout(() => (copie = false), 2000) }
    catch { voirPrompt = true }
  }
  onMount(lire)
</script>

{#if c}
  <section class="mt-4 flex min-w-0 flex-col gap-3 rounded-2xl border bg-card p-5" aria-label="Top 5 culturel : importer, télécharger, vider" data-extras="top5">
    <div>
      <h2 class="text-intertitre font-semibold">Fichier du top 5</h2>
      <p class="mt-1 text-secondaire text-muted-foreground">Films, séries et musique de chaque année : la page 3 du livret (Musique, Cinéma) s'en sert. Préparé avec Claude, puis importé ici.</p>
    </div>
    <dl class="grid grid-cols-[8rem_1fr] gap-y-1 text-secondaire">
      <dt class="text-muted-foreground">Fichier</dt><dd>{c.source}{c.importe_le ? ` le ${dateCourte(c.importe_le.slice(0, 10))}` : ''}</dd>
      <dt class="text-muted-foreground">Contenu</dt><dd>{c.lignes} lignes, de {c.annees[0]} à {c.annees[1]}</dd>
      <dt class="text-muted-foreground">À surveiller</dt><dd>{c.provisoires} provisoires, {c.a_verifier} « à vérifier »</dd>
    </dl>
    <ol class="list-decimal space-y-1 pl-5 text-secondaire text-muted-foreground">
      <li>Télécharger le fichier actuel.</li>
      <li>Dans Claude, coller le prompt et joindre le fichier.</li>
      <li>Importer ici le fichier rendu par Claude (il est contrôlé avant d'être gardé).</li>
    </ol>
    <div class="flex flex-wrap items-center gap-2" role="group" aria-label="Gestes du top 5">
      <Button variant="outline" href="/api/culture/fichier"><Download aria-hidden="true" />Télécharger le fichier</Button>
      <Button variant="outline" onclick={copier}><Copy aria-hidden="true" />{copie ? 'Prompt copié' : 'Copier le prompt'}</Button>
      <Button variant="outline" onclick={() => champ?.click()} disabled={lectureSeule}><Upload aria-hidden="true" />Importer</Button>
      {#if c.source === 'importé'}<BoutonMaintenu forme="bouton" nom="Vider" onconfirme={vider} />{/if}
      <input bind:this={champ} type="file" accept=".csv,text/csv" class="sr-only" tabindex="-1" onchange={importer} aria-label="Fichier du top 5" />
    </div>
    {#if c.source === 'importé'}<p class="text-petit text-muted-foreground">« Vider » retire le fichier importé : l'appli revient au fichier livré avec elle.</p>{/if}
    {#if message}<p class="text-secondaire" role="status">{message}</p>{/if}
    <details class="text-secondaire" bind:open={voirPrompt}>
      <summary class="cursor-pointer text-muted-foreground">Voir le prompt</summary>
      <pre class="mt-2 max-h-80 overflow-auto rounded-lg border bg-background p-3 text-petit whitespace-pre-wrap">{c.prompt}</pre>
    </details>
  </section>
{/if}

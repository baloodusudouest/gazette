<script>
  import Repliable from '$lib/components/Repliable.svelte'
  import Attente from '$lib/components/Attente.svelte'
  import Vide from '$lib/components/Vide.svelte'
  import { Button } from '$lib/components/ui/button/index.js'
  // 0.20 : les anciens numéros — chaque Gazette et chaque Récidive approuvée dont le séjour est fini — rangés par
  // année, avec la lecture, les PDF et la réimpression. Ils quittent la liste Livrets.
  import { onMount } from 'svelte'
  import Download from '@lucide/svelte/icons/download'
  import { api } from '$lib/api.js'
  import { dateCourte } from '$lib/dates.ts'

  let { ondeconnecte } = $props()
  let liste = $state(null)
  let paperlessRelie = $state(false)      // 0.30 : badge « Rangé dans Paperless »
  let erreur = $state('')
  let cherche = $state('')
  let annee = $state('')
  let publication = $state('')

  onMount(async () => {
    try { const d = await api.get('/api/archives'); liste = d.archives; paperlessRelie = d.paperless_relie }
    catch (err) { if (err.statut === 401) ondeconnecte?.(); else erreur = err.message }
  })
  const plat = (t) => (t || '').normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase()
  const annees = $derived([...new Set((liste ?? []).map((a) => a.sejour.du.slice(0, 4)))])
  const vues = $derived((liste ?? []).filter((a) => (!cherche || plat(a.nom).includes(plat(cherche)))
    && (!annee || a.sejour.du.startsWith(annee)) && (!publication || a.journal === publication)))
  const parAnnee = $derived(Object.entries(vues.reduce((m, a) => ((m[a.sejour.du.slice(0, 4)] ??= []).push(a), m), {})))
</script>

<header class="mb-5">
  <h1 class="titre">Archives</h1>
  <p class="mt-1 text-secondaire text-muted-foreground">Les numéros approuvés dont le séjour est fini : Gazette du premier séjour, chaque Récidive, et chaque édition spéciale Eurovision.</p>
</header>

{#if erreur}<p class="mb-4 text-secondaire text-destructive" role="alert">{erreur}</p>{/if}

{#if liste}
  <div class="mb-5 flex flex-wrap items-center gap-2">
    <input class="h-10 min-w-0 flex-1 rounded-lg border bg-background px-3 text-secondaire sm:max-w-xs" placeholder="Chercher un nom…" bind:value={cherche} aria-label="Chercher un nom" />
    <select class="h-10 rounded-lg border bg-background px-2 text-secondaire" bind:value={annee} aria-label="Année">
      <option value="">Toutes les années</option>
      {#each annees as a}<option value={a}>{a}</option>{/each}
    </select>
    <select class="h-10 rounded-lg border bg-background px-2 text-secondaire" bind:value={publication} aria-label="Publication">
      <option value="">Toutes les publications</option><option value="gazette">La Gazette</option><option value="recidive">La Récidive</option><option value="eurovision">Édition Eurovision</option>
    </select>
  </div>
  {#if !liste.length}
    <Vide ton="calme" titre="Rien d'archivé pour l'instant." texte="Un numéro approuvé arrive ici le lendemain de la fin du séjour." />
  {:else if !vues.length}
    <Vide ton="calme" titre="Aucun numéro pour cette recherche." />
  {/if}
  {#each parAnnee as [an, items]}
    <section class="mb-6" aria-label="Archives {an}">
      <Repliable titre={an} nombre={items.length}>
      <ul class="grid gap-3 p-2 sm:grid-cols-2 lg:grid-cols-3" aria-label="Numéros de {an}">
        {#each items as a (a.journal + a.id)}
          <li class="flex h-full flex-col gap-2 rounded-2xl border bg-card p-4">
            <a href={a.lien} class="flex flex-col gap-1 hover:text-app-texte">
              <span class="flex items-start justify-between gap-2">
                <span class="font-medium">{a.nom}</span>
                <span class="shrink-0 rounded-full border px-2 py-0.5 text-petit text-muted-foreground">
                  {a.journal === 'recidive' ? `La Récidive · N° ${a.numero}` : a.journal === 'eurovision' ? 'Édition Eurovision' : 'La Gazette'}</span>
              </span>
              <span class="text-secondaire text-muted-foreground">{a.journal === 'eurovision' ? `Soirée du ${dateCourte(a.sejour.du)} · N° ${a.numero}` : `Séjour du ${dateCourte(a.sejour.du)} au ${dateCourte(a.sejour.jusqu_au)}`}{a.sejour.chambre ? ` · chambre ${a.sejour.chambre}` : ''}</span>
              {#if a.titre}<span class="line-clamp-2 font-serif text-secondaire italic">« {a.titre} »</span>{/if}
            </a>
            <span class="mt-auto flex flex-wrap items-center gap-2 text-petit">
              <Button variant="outline" size="sm" href={`${a.pdf}?mode=impose`}><Download aria-hidden="true" />PDF à imprimer</Button>
              <Button variant="outline" size="sm" href={`${a.pdf}?mode=lecture`}><Download aria-hidden="true" />PDF lecture</Button>
              {#if paperlessRelie}
                <span class="ml-auto inline-flex items-center gap-1.5 {a.paperless === 'range' ? 'text-valide' : a.paperless === 'a_verifier' || a.paperless === 'disparu' ? 'text-destructive' : 'text-muted-foreground'}">
                  <span class="inline-block size-2 rounded-full {a.paperless === 'range' ? 'bg-valide' : a.paperless === 'a_verifier' || a.paperless === 'disparu' ? 'bg-destructive' : a.paperless ? 'bg-muted-foreground' : 'border border-muted-foreground'}" aria-hidden="true"></span>
                  {a.paperless === 'range' ? 'Rangé dans Paperless' : a.paperless === 'a_verifier' ? 'Paperless : à vérifier' : a.paperless === 'disparu' ? 'Disparu de Paperless' : a.paperless ? 'En file pour Paperless' : 'Pas dans Paperless'}
                </span>
              {/if}
            </span>
          </li>
        {/each}
      </ul>
      </Repliable>
    </section>
  {/each}
{:else if !erreur}
  <Attente forme="tuiles" nombre={3} libelle="Lecture des archives…" />
{/if}

<script>
  import Repliable from '$lib/components/Repliable.svelte'
  import Attente from '$lib/components/Attente.svelte'
  import Vide from '$lib/components/Vide.svelte'
  import BoutonMaintenu from '$lib/components/BoutonMaintenu.svelte'
  // Écran d'ouverture : les séjours à venir (qui arrive, son livret est-il prêt ?) puis tous les livrets.
  // 0.9 : à partir du 2e séjour, l'invité reçoit La Récidive (journal à scandale) à la place de sa Gazette.
  // 0.24 : plus de « Nouvelle fiche » (les fiches viennent de carnet, à l'annonce de Home Assistant ou depuis
  // À traiter) ; bouton « Séjour annulé » sur un séjour pas encore commencé que Home Assistant n'a pas retiré.
  // 0.37.0 : « Séjour annulé » est un geste qui efface : appui maintenu (plus de confirm() du navigateur), format.md § 12.
  import { onMount, onDestroy } from 'svelte'
  import Cake from '@lucide/svelte/icons/cake'
  import { api } from '$lib/api.js'
  import Etat from '$lib/Etat.svelte'
  import { dateCourte } from '$lib/dates.ts'

  let { ondeconnecte } = $props()
  let d = $state(null)
  let erreur = $state('')
  let message = $state('')
  let minuteur = null

  async function lire() {
    try {
      d = await api.get('/api/livrets')
      clearTimeout(minuteur)
      if (d.livrets.some((l) => l.etat === 'en_preparation') || d.recidives.some((r) => r.etat === 'en_preparation')) minuteur = setTimeout(lire, 4000)
    } catch (err) {
      if (err.statut === 401) ondeconnecte?.()
      else erreur = err.message
    }
  }
  const t = new Date()          // 0.24.1 : annulable jusqu'au jour d'arrivée compris
  const aujourdhui = `${t.getFullYear()}-${String(t.getMonth() + 1).padStart(2, '0')}-${String(t.getDate()).padStart(2, '0')}`
  async function annuler(s) {
    message = ''
    try {
      const r = await api.del(`/api/sejours/${s.id}`)
      message = r.annules.length ? `Séjour retiré : ${r.annules.join(', ')}.` : 'Séjour retiré.'
      await lire()
    } catch (err) { message = err.message }
  }
  const parId = $derived(Object.fromEntries((d?.livrets ?? []).map((l) => [l.id, l])))
  onMount(lire)
  onDestroy(() => clearTimeout(minuteur))
</script>

<header class="mb-5">
  <h1 class="titre">Livrets</h1>
</header>

{#if erreur}<p class="mb-4 text-secondaire text-destructive" role="alert">{erreur}</p>{/if}
{#if message}<p class="mb-4 text-secondaire text-muted-foreground" role="status">{message}</p>{/if}

{#if d}
  {#if d.sejours.length}
    <section class="mb-8" aria-label="Séjours à venir">
      <Repliable titre="Séjours à venir" nombre={d.sejours.length}>
      <p class="px-2 pt-2 text-secondaire text-muted-foreground">« Séjour annulé » se maintient appuyé : le séjour est retiré, avec sa Récidive (même approuvée) ; si l'invité n'a plus de séjour, sa fiche et sa Gazette pas approuvée le sont aussi.</p>
      <ul class="grid gap-3 p-2 md:grid-cols-2">
        {#each d.sejours as s}
          <li class="rounded-2xl border bg-card p-4">
            <p class="flex items-baseline justify-between gap-2">
              <span class="font-medium capitalize">Chambre {s.chambre}</span>
              <span class="text-secondaire text-muted-foreground">{dateCourte(s.du)} → {dateCourte(s.jusqu_au)}</span>
            </p>
            <ul class="mt-2 grid gap-1.5">
              {#each s.invites as i}
                {@const l = parId[i.personne_id]}
                <li class="flex items-center justify-between gap-2 text-secondaire">
                  {#if l && i.edition}
                    <a class="underline-offset-4 hover:underline" href={'#/recidive/' + i.edition.id}>{i.nom}</a>
                    <span class="flex items-center gap-2">
                      <span class="text-petit font-semibold tracking-wide text-app-texte uppercase">La Récidive N° {i.edition.numero}</span>
                      <Etat etat={i.edition.etat} />
                    </span>
                  {:else if l}
                    <a class="underline-offset-4 hover:underline" href={'#/livret/' + l.id}>{i.nom}</a>
                    <span class="flex items-center gap-2">
                      {#if l.anniversaire}<Cake class="size-4 text-app-texte" aria-label="Anniversaire {l.anniversaire.libelle}" />{/if}
                      <Etat etat={l.etat} />
                    </span>
                  {:else}
                    <span>{i.nom}</span>
                    <a href="#/a-traiter" class="text-petit text-app-texte underline-offset-4 hover:underline">Pas de fiche</a>
                  {/if}
                </li>
              {/each}
            </ul>
            {#if s.du >= aujourdhui}
              <p class="mt-3 flex justify-end">
                <BoutonMaintenu forme="bouton" nom="Séjour annulé" onconfirme={() => annuler(s)} />
              </p>
            {/if}
          </li>
        {/each}
      </ul>
      </Repliable>
    </section>
  {/if}

  {#if d.recidives.length}
    <section class="mb-8" aria-label="La Récidive">
      <Repliable titre="La Récidive · éditions" nombre={d.recidives.length}>
      <ul class="grid gap-3 p-2 sm:grid-cols-2 lg:grid-cols-3">
        {#each d.recidives as r}
          <li>
            <a href={'#/recidive/' + r.id} class="flex h-full flex-col gap-2 rounded-2xl border bg-card p-4 transition-colors hover:border-primary">
              <span class="flex items-start justify-between gap-2"><span class="font-medium">{r.nom}</span><Etat etat={r.etat} /></span>
              <span class="text-secondaire text-muted-foreground">N° {r.numero} · séjour du {dateCourte(r.sejour_du)}</span>
              {#if r.photos}<span class="text-secondaire">{r.photos} photo{r.photos > 1 ? 's' : ''}{r.anciens ? ` dont ${r.anciens} ancien${r.anciens > 1 ? 's' : ''} scandale${r.anciens > 1 ? 's' : ''}` : ''}</span>{/if}
              {#if r.erreur}<span class="text-petit text-destructive">{r.erreur}</span>{/if}
            </a>
          </li>
        {/each}
      </ul>
      </Repliable>
    </section>
  {/if}

  <section aria-label="Tous les livrets">
    {#if d.archives}<p class="mb-3 text-secondaire text-muted-foreground">{d.archives} ancien{d.archives > 1 ? 's' : ''} numéro{d.archives > 1 ? 's' : ''} (séjour fini) rangé{d.archives > 1 ? 's' : ''} dans les <a class="underline hover:text-foreground" href="#/archives">Archives</a>.</p>{/if}
    {#if d.livrets.length === 0}
      <Vide titre="Aucune fiche pour l'instant." texte="Elles se créent d'après carnet quand un séjour est annoncé (ou depuis À traiter)." />
    {:else}
      <Repliable titre="Tous les livrets" nombre={d.livrets.length}>
      <ul class="grid gap-3 p-2 sm:grid-cols-2 lg:grid-cols-3" aria-label="Livrets">
        {#each d.livrets as l}
          <li>
            <a href={'#/livret/' + l.id} class="flex h-full flex-col gap-2 rounded-2xl border bg-card p-4 transition-colors hover:border-primary">
              <span class="flex items-start justify-between gap-2">
                <span class="font-medium">{l.nom}</span>
                <Etat etat={l.etat} />
              </span>
              <span class="text-secondaire text-muted-foreground">Né·e le {dateCourte(l.naissance)}</span>
              {#if l.une}<span class="line-clamp-2 font-serif text-secondaire italic">« {l.une} »</span>{/if}
              {#if l.erreur}<span class="text-petit text-destructive">{l.erreur}</span>{/if}
              {#if l.anniversaire}
                <span class="mt-auto flex items-center gap-1.5 text-petit text-app-texte"><Cake class="size-3.5" aria-hidden="true" />
                  Anniversaire {l.anniversaire.libelle} ({dateCourte(l.anniversaire.anniversaire)})</span>
              {/if}
            </a>
          </li>
        {/each}
      </ul>
      </Repliable>
    {/if}
  </section>
{:else if !erreur}
  <Attente forme="tuiles" nombre={3} libelle="Lecture des livrets…" />
{/if}

<script>
  // 0.34.1 : « Supprimer cette édition » — une édition de La Récidive PAS approuvée (par exemple le doublon d'un séjour
  // saisi d'abord aux mauvaises dates dans Home Assistant). Confirmation explicite sous le bouton ; une case propose de
  // retirer aussi le séjour (même passé) quand il ne porte aucun journal approuvé. Rien d'approuvé ne se supprime d'ici.
  import Trash2 from '@lucide/svelte/icons/trash-2'
  import { api } from '$lib/api.js'
  import { Button } from '$lib/components/ui/button/index.js'
  import BoutonMaintenu from '$lib/components/BoutonMaintenu.svelte'
  import { dateCourte } from '$lib/dates.ts'

  let { id, nom = '', numero = '', retirable = null, onfait, compact = false } = $props()
  let ouvert = $state(false)
  let retirer = $state(false)
  let attente = $state(false)
  let erreur = $state('')

  async function supprimer() {
    attente = true
    erreur = ''
    try {
      const r = await api.del(`/api/recidives/${id}`, { confirmation: true, retirer_sejour: retirer && !!retirable?.possible })
      ouvert = false
      onfait?.(r)
    } catch (err) { erreur = err.message } finally { attente = false }
  }
</script>

{#if !ouvert}
  <Button variant="supprimer" onclick={() => { ouvert = true; retirer = false; erreur = '' }}>
    <Trash2 aria-hidden="true" />{compact ? 'Supprimer' : 'Supprimer cette édition'}</Button>
{:else}
  <div class="basis-full rounded-xl border border-destructive/60 bg-card p-3 text-secondaire" role="alertdialog" aria-label="Supprimer cette édition">
    <p>Supprimer cette édition{nom ? ` de ${nom}` : ''}{numero ? ` (N° ${numero})` : ''} ? Elle n'est pas approuvée : rien n'a paru. Une copie de la base est faite avant.</p>
    {#if retirable}
      {#if retirable.possible}
        <label class="mt-2 flex items-start gap-2">
          <input type="checkbox" bind:checked={retirer} class="mt-1" />
          <span>Retirer aussi le séjour du {dateCourte(retirable.du)} (chambre {retirable.chambre}){retirable.noms?.length > 1 ? ` — et ses autres invités : ${retirable.noms.join(', ')}` : ''},
            même passé. Une fiche qui garde une publication approuvée n'est jamais supprimée.</span>
        </label>
      {:else}
        <p class="mt-2 text-petit text-muted-foreground">Le séjour du {dateCourte(retirable.du)} reste : {retirable.raison}.</p>
      {/if}
    {/if}
    {#if erreur}<p class="mt-2 text-destructive" role="alert">{erreur}</p>{/if}
    <div class="mt-3 flex flex-wrap items-center gap-2">
      <BoutonMaintenu forme="bouton" nom="Supprimer" disabled={attente} onconfirme={supprimer} />
      <Button variant="outline" onclick={() => { ouvert = false }} disabled={attente}>Annuler</Button>
      {#if attente}<span class="text-petit text-muted-foreground" role="status">Suppression…</span>{/if}
    </div>
  </div>
{/if}

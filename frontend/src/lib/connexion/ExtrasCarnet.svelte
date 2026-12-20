<script>
  // Sous la fiche « Carnet » de Connexion (0.37.0, ex-bloc « Envois vers carnet » de Réglages) : ce qui attend d'être envoyé
  // Un envoi raté est réessayé toutes les 10 minutes.
  import { onMount } from 'svelte'
  import { api } from '$lib/api.js'

  let { lectureSeule = false } = $props()
  let attente = $state(null)

  async function lire() { try { attente = (await api.get('/api/carnet/envois')).en_attente } catch { attente = null } }
  onMount(lire)
</script>

<section class="mt-4 flex min-w-0 flex-col gap-3 rounded-2xl border bg-card p-5" aria-label="Carnet : envois" data-extras="carnet">
  <div>
    <h2 class="text-intertitre font-semibold">Envois vers carnet</h2>
    <p class="mt-1 text-secondaire text-muted-foreground">Gazette envoie à carnet chaque séjour, chaque Gazette et chaque Récidive approuvée, et le nombre de photos « scandale » de chaque personne (toutes les 6 heures). Un envoi raté est réessayé toutes les 10 minutes.</p>
  </div>
  <div class="flex flex-wrap items-center gap-3">
    {#if attente}<span class="text-secondaire text-muted-foreground">{attente.length ? `${attente.length} envoi${attente.length > 1 ? 's' : ''} en attente` : 'Aucun envoi en attente.'}</span>{/if}
  </div>
  {#if attente?.length}
    <ul class="grid gap-1 text-petit text-muted-foreground">
      {#each attente.slice(0, 5) as e (e.id)}<li>{e.quoi} — {e.erreur} ({e.essais} essai{e.essais > 1 ? 's' : ''})</li>{/each}
    </ul>
  {/if}
</section>

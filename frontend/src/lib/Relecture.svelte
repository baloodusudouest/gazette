<script>
  // 0.17 : bandeau de la relecture (Gazette, Récidive, numéro Eurovision) — ce qui reste à valider, la file de l'IA et
  // « Montrer aussi les validés ». 0.37.0 : la même barre partout ; quand tout est validé, la carte « Tout est validé. »
  // la remplace, SANS second bouton « Approuvée » (le seul bouton plein est dans l'en-tête de la publication).
  import { Button } from '$lib/components/ui/button/index.js'
  import { fileIa } from '$lib/fileIa.svelte.js'

  let { restants, total, revoir = $bindable(false) } = $props()
  const fini = $derived(total > 0 && restants === 0)
</script>

{#if fini && !revoir}
  <div class="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-valide/60 bg-card px-4 py-4" role="status" data-validation="fini">
    <p class="text-intertitre font-medium">Tout est validé.</p>
    <Button variant="outline" onclick={() => (revoir = true)}>Revoir les éléments validés</Button>
  </div>
{:else}
  <div class="flex flex-wrap items-center justify-between gap-2 rounded-xl border px-3 py-2 text-secondaire" role="status" data-validation="en-cours">
    <span>{total ? `${restants} élément${restants > 1 ? 's' : ''} à valider sur ${total}` : 'Rien à valider'}
      {#if fileIa.enCours}<span class="text-muted-foreground"> · IA : {fileIa.enCours}{fileIa.attente.length ? `, puis ${fileIa.attente.length} en file` : ''}</span>{/if}</span>
    <label class="flex min-h-11 items-center gap-2 text-secondaire text-muted-foreground"><input type="checkbox" bind:checked={revoir} /> Montrer aussi les validés</label>
  </div>
{/if}

<script>
  // Pastille d'état d'une publication. 0.37.0 : la famille « valider » (vert) seulement pour « Approuvée » ; tout le reste est
  // neutre (la couleur de l'appli est aussi un vert : jamais deux verts voisins, format.md § 12).
  import { ETATS } from '$lib/format.js'
  let { etat } = $props()
  const e = $derived(ETATS[etat] ?? { nom: etat, ton: 'muted' })
</script>

<span class="inline-flex shrink-0 items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-petit font-medium
             {e.ton === 'valide' ? 'border-valide/60 text-valide' : 'text-muted-foreground'}" data-etat={etat}>
  <span class="size-1.5 rounded-full {e.ton === 'valide' ? 'bg-valide' : 'bg-muted-foreground/60'}
               {etat === 'en_preparation' ? 'animate-pulse' : ''}" aria-hidden="true"></span>
  {e.nom}
</span>

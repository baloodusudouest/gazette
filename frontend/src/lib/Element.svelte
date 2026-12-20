<script>
  // 0.17 : un élément à relire (paragraphe, photo, rumeur, lettre…), avec ses gestes, pareils dans la Gazette, La Récidive
  // et le numéro Eurovision : Valider (il disparaît), IA (propositions de l'IA du PC, en file si elle tourne déjà),
  // Changer (d'autres données : autre événement, autre photo, autre proposition…), Refuser (supprimé ; absent pour
  // un élément obligatoire). Un élément validé revient s'il change ou si sa page déborde à l'impression.
  // 0.37.0 : les gestes sont la rangée d'icônes du socle (`IconesLigne`, format.md § 12) : trois icônes au plus puis « ⋯ »
  // (une seule icône sous 400 px), « Refuser » en dernier, par appui maintenu (« Supprimer » puis « Valider » au toucher).
  import { getContext } from 'svelte'
  import Check from '@lucide/svelte/icons/check'
  import RefreshCw from '@lucide/svelte/icons/refresh-cw'
  import Sparkles from '@lucide/svelte/icons/sparkles'
  import IconesLigne from '$lib/components/IconesLigne.svelte'
  import { empreinte } from '$lib/validation.js'

  let { cle, page, valeur, titre, onia = null, onchanger = null, onrefuser = null, changer = 'Changer', children } = $props()
  const v = getContext('validation')
  const h = $derived(empreinte(valeur))
  const trop = $derived(v.trop(page))
  const valide = $derived(v.valides()[cle] === h && !trop)

  $effect(() => {
    v.registre[cle] = valide
    return () => { delete v.registre[cle] }
  })

  const actions = $derived([
    { id: 'valider', nom: 'Valider', icone: Check, onclick: () => v.valider(cle, h) },
    ...(onia ? [{ id: 'ia', nom: 'IA', icone: Sparkles, onclick: onia }] : []),
    ...(onchanger ? [{ id: 'changer', nom: changer, icone: RefreshCw, onclick: onchanger }] : []),
    ...(onrefuser ? [{ id: 'refuser', nom: 'Refuser', supprimer: true, onclick: onrefuser }] : []),
  ])
</script>

{#if !valide || v.revoir()}
  <div role="group" aria-label={titre}
       class="grid min-w-0 gap-1 rounded-xl border p-2 {trop ? 'border-destructive/70' : ''} {valide ? 'border-valide/50 opacity-70' : ''}">
    <div class="flex min-w-0 items-center justify-between gap-2">
      <span class="truncate text-petit font-medium tracking-wide text-muted-foreground uppercase">{titre}{trop ? ' · page trop pleine' : ''}{valide ? ' · validé' : ''}</span>
      <IconesLigne {actions} etiquette="Gestes : {titre}" />
    </div>
    {@render children()}
  </div>
{/if}

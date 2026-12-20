<script>
  // Un choix à toucher (une proposition de l'IA, un titre, une légende) : le bouton du socle, en pleine largeur, texte à la ligne.
  import { Button } from '$lib/components/ui/button/index.js'
  import { cn } from '$lib/utils.js'

  let { onclick, disabled = false, class: classe = '', children, ...reste } = $props()
</script>

<Button variant="outline" {onclick} {disabled}
        class={cn('h-auto min-h-(--hauteur-bouton) w-full justify-start py-2 text-left font-normal break-words whitespace-normal', classe)} {...reste}>
  <span class="min-w-0 flex-1">{@render children()}</span>
</Button>

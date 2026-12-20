<script>
  // « ← <écran d'où l'on vient> » (format.md § 1, « Retour ») : toujours le même dessin, en haut à gauche de l'écran ouvert.
  import ArrowLeft from '@lucide/svelte/icons/arrow-left'
  import { Button } from '$lib/components/ui/button/index.js'

  let { href, libelle, onclick = undefined } = $props()
</script>

<Button variant="ghost" size="sm" {href} {onclick} class="mb-3 -ml-3" data-retour>
  <ArrowLeft aria-hidden="true" />{libelle}
</Button>

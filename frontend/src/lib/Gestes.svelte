<script>
  // Les boutons Enregistrer et Approuver / Approuvée d'une publication, pareils pour les trois (format.md § 12) :
  //  - Enregistrer : pourtour seul tant que rien n'a changé, plein dès qu'il y a quelque chose à garder ;
  //  - Approuver : vert plein (famille Valider) quand rien n'est à enregistrer ; s'il y a des changements, c'est Enregistrer
  //    qui est plein et Approuver passe en pourtour (il enregistre d'abord) : jamais deux boutons pleins dans la rangée ;
  //  - Approuvée : la publication l'est déjà et rien n'a changé depuis : pourtour seul, sans effet.
  import { Button } from '$lib/components/ui/button/index.js'

  let { modifie = false, attente = '', etat = '', approuvable = true, onenregistrer, onapprouver } = $props()
  const approuvee = $derived(etat === 'approuve' && !modifie)
</script>

<Button variant="default" attente={!modifie} disabled={attente !== ''} onclick={onenregistrer}>
  {attente === 'enregistrer' ? 'Enregistrement…' : 'Enregistrer'}
</Button>
{#if approuvee}
  <Button variant="outline" attente={true}>Approuvée</Button>
{:else}
  <Button variant={modifie ? 'outline' : 'valider'} disabled={attente !== '' || !approuvable} onclick={onapprouver}>
    {attente === 'approuver' ? 'Contrôle…' : 'Approuver'}
  </Button>
{/if}

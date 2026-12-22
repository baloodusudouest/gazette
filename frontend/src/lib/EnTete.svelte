<script>
  // L'en-tête d'une publication : UNE SEULE disposition pour la Gazette d'un invité, La Récidive et le numéro Eurovision
  // (choix du propriétaire, 20/12/2026 : celle de La Récidive), dans cet ordre :
  //   ← l'écran d'où l'on vient · « La Récidive · N° 3 » (surtitre de contenu) · le nom, la pastille d'état à sa droite ·
  //   une ligne de sous-titre · puis, à gauche sous le titre, la rangée de boutons (IA, Fiche complète quand une fiche existe,
  //   Enregistrer, Approuver / Approuvée). Un seul bouton plein dans la rangée (voir `Gestes.svelte`).
  //   retour : { href, libelle } ; surtitre : texte ; nom ; etat ; soustitre et boutons : morceaux d'écran.
  import Retour from '$lib/Retour.svelte'
  import Etat from '$lib/Etat.svelte'

  let { retour, surtitre = '', nom, etat = '', soustitre = null, boutons = null } = $props()
</script>

<Retour href={retour.href} libelle={retour.libelle} />
<header class="mb-5 min-w-0" data-entete-publication>
  {#if surtitre}<p class="etiquette" data-surtitre>{surtitre}</p>{/if}
  <div class="flex flex-wrap items-center gap-x-4 gap-y-2" data-nom>
    <h1 class="titre min-w-0 break-words">{nom}</h1>
    {#if etat}<Etat {etat} />{/if}
  </div>
  {#if soustitre}<p class="mt-2 text-secondaire text-muted-foreground" data-soustitre>{@render soustitre()}</p>{/if}
  {#if boutons}
    <div class="mt-4 flex flex-wrap items-center gap-2" role="group" aria-label="Gestes de la publication" data-boutons>{@render boutons()}</div>
  {/if}
</header>

<script>
  // « Connexion » (0.37.0) : l'écran commun des services (Services, signé) et, SOUS la fiche du service ouvert, ce qui est
  // propre à Gazette : Banque d'inspiration et Top 5 culturel (les deux fichiers importés : Importer, Exporter ou Télécharger,
  // Vider, Tout vider), Carnet (envois), Paperless (numéros envoyés), et les réglages propres à un lien (`reglages` de la
  // fiche, avec leur « Enregistrer »). Services ne sait pas les dessiner : ils vivent juste en dessous, et suivent la tuile
  // ouverte (aria-expanded) ; avec peu de services (pas de tuiles), tout est montré.
  import { onMount } from 'svelte'
  import { api } from '$lib/api.js'
  import Services from '$lib/services/Services.svelte'
  import ExtrasBanque from '$lib/connexion/ExtrasBanque.svelte'
  import ExtrasTop5 from '$lib/connexion/ExtrasTop5.svelte'
  import ExtrasCarnet from '$lib/connexion/ExtrasCarnet.svelte'
  import ExtrasPaperless from '$lib/connexion/ExtrasPaperless.svelte'
  import ReglagesLien from '$lib/connexion/ReglagesLien.svelte'

  let { lectureSeule = false, ondeconnecte = null } = $props()
  let racine = $state(null)
  let ouvert = $state('')            // id du service dont la fiche est ouverte ; « * » : pas de tuiles, tout est montré
  let services = $state([])
  let version = $state(0)            // monte à chaque geste de fiche : les blocs du dessous se relisent

  // Les gestes qui écrivent, portés par l'appli (Services les place en bouton plein sur la fiche, grisé en lecture seule)
  async function ongeste(service, g) {
    if (g.id === 'envoyer-tout') {
      const r = await api.post('/api/carnet/envoyer-tout', {})
      version++
      return `${r.sejours} séjour(s), ${r.gazettes} Gazette(s), ${r.recidives} Récidive(s) envoyés`
        + (r.en_attente ? ` ; ${r.en_attente} envoi(s) en attente (carnet injoignable ou trop ancien).` : '.')
    }
    if (g.id === 'anciens') {
      const r = await api.post('/api/paperless/anciens', {})
      version++
      return r.mis_en_file ? `${r.mis_en_file} numéro(s) mis en file : ils partent un par un.` : 'Aucun numéro à envoyer.'
    }
    return undefined
  }

  // Quel extra va avec quel service : par l'identifiant donné par le serveur
  const est = {
    banque: (id) => /^banque/.test(id),
    top5: (id) => /^(top|culture)/.test(id),
    carnet: (id) => id === 'carnet',
    paperless: (id) => id === 'paperless',
  }
  const choisis = $derived(ouvert === '*' ? services : services.filter((s) => s.id === ouvert))
  const montrer = (quoi) => choisis.some((s) => est[quoi](s.id))
  const liens = $derived(choisis.filter((s) => s.reglages?.length))

  function suivre() {
    if (!racine) return
    const tuiles = racine.querySelectorAll('[id^="tuile-"]')
    if (!tuiles.length) { ouvert = services.length && services.length <= 3 ? '*' : ''; return }
    const t = racine.querySelector('[id^="tuile-"][aria-expanded="true"]')
    ouvert = t ? t.id.slice('tuile-'.length) : ''
  }
  async function lireServices() {
    try {
      const r = await fetch('/api/maison/services', { credentials: 'same-origin', headers: { Accept: 'application/json' } })
      if (r.status === 401) { ondeconnecte?.(); return }
      services = (await r.json()).services ?? []
      suivre()
    } catch { services = [] }
  }
  onMount(() => {
    lireServices()
    const observateur = new MutationObserver(suivre)
    observateur.observe(racine, { subtree: true, childList: true, attributes: true, attributeFilter: ['aria-expanded'] })
    suivre()
    return () => observateur.disconnect()
  })
</script>

<div bind:this={racine}>
  <Services {lectureSeule} {ondeconnecte} {ongeste} />
  <div id="extras-connexion" class="min-w-0" aria-label="Ce qui est propre à ce lien">
    {#if montrer('banque')}<ExtrasBanque {lectureSeule} />{/if}
    {#if montrer('top5')}<ExtrasTop5 {lectureSeule} />{/if}
    {#if montrer('carnet')}{#key version}<ExtrasCarnet {lectureSeule} />{/key}{/if}
    {#if montrer('paperless')}{#key version}<ExtrasPaperless />{/key}{/if}
    {#each liens as s (s.id)}<ReglagesLien reglages={s.reglages} titre="Réglages : {s.nom}" />{/each}
  </div>
</div>

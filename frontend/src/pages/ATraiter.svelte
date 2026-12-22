<script>
  import Repliable from '$lib/components/Repliable.svelte'
  import Attente from '$lib/components/Attente.svelte'
  import Vide from '$lib/components/Vide.svelte'
  // « À traiter » : une tuile par sorte de geste attendu, avec son nombre ; une tuile ouvre sa liste.
  import { onMount } from 'svelte'
  import UserPlus from '@lucide/svelte/icons/user-plus'
  import BookOpenCheck from '@lucide/svelte/icons/book-open-check'
  import Cake from '@lucide/svelte/icons/cake'
  import Database from '@lucide/svelte/icons/database'
  import TriangleAlert from '@lucide/svelte/icons/triangle-alert'
  import CalendarClock from '@lucide/svelte/icons/calendar-clock'
  import Siren from '@lucide/svelte/icons/siren'
  import ImageOff from '@lucide/svelte/icons/image-off'
  import ImagePlus from '@lucide/svelte/icons/image-plus'
  import Mic from '@lucide/svelte/icons/mic-vocal'
  import History from '@lucide/svelte/icons/history'
  import { api } from '$lib/api.js'
  import { Button } from '$lib/components/ui/button/index.js'
  import FicheForm from '$lib/FicheForm.svelte'
  import SupprimerEdition from '$lib/SupprimerEdition.svelte'
  import { dateCourte } from '$lib/dates.ts'
  import AllerALaTuile from '$lib/services/AllerALaTuile.svelte'

  let { onchange, ondeconnecte } = $props()
  let t = $state(null)
  let choisi = $state(null)
  let ficheDe = $state(null)
  let message = $state('')

  async function lire() {
    try {
      t = await api.get('/api/a-traiter')
      if (!choisi) choisi = tuileVoulue(t) ?? ['donnees', 'fiches', 'dates', 'anniversaires', 'recidives', 'eurovisions', 'eurovision_versions', 'relire', 'scandales', 'sans_scandale', 'erreurs'].find((k) => t[k]?.length) ?? null
      onchange?.()
    } catch (err) {
      if (err.statut === 401) ondeconnecte?.()
      else message = err.message
    }
  }
  // 0.35 : « #/a-traiter?tuile=<id> » ouvre la liste de cette tuile (l'id du DOM est la clé, tirets pour les soulignés)
  function tuileVoulue(d) {
    const h = window.location.hash
    const v = new URLSearchParams(h.slice(h.indexOf('?') + 1)).get('tuile')
    const cle = h.includes('?') && v ? v.replace(/-/g, '_') : ''
    return cle && d[cle]?.length ? cle : null
  }
  async function creer(f) {
    const r = await api.post('/api/personnes', f)
    ficheDe = null
    message = `Fiche créée : le livret de ${f.nom} se prépare.`
    await lire()
    return r
  }
  async function depuisCarnet(f) {
    try {
      await api.post('/api/a-traiter/creer-depuis-carnet', { nom: f.nom })
      message = `Fiche créée d'après carnet : le livret de ${f.nom} se prépare.`
      await lire()
    } catch (err) { message = err.message }
  }
  async function prendreDate(d) {
    try {
      await api.put(`/api/personnes/${d.id}`, { naissance: d.carnet })
      message = `Date de ${d.nom} corrigée d'après carnet : le livret est refait.`
      await lire()
    } catch (err) { message = err.message }
  }
  const MOIS = ['janvier', 'février', 'mars', 'avril', 'mai', 'juin', 'juillet', 'août', 'septembre', 'octobre', 'novembre', 'décembre']
  async function ignorer(sorte, cle) { try { await api.post('/api/a-traiter/ignorer', { sorte, cle }); await lire() } catch (err) { message = err.message } }
  async function ajouter(a, phrase) {
    try {
      await api.post(`/api/livrets/${a.id}/mot/ajouter`, { phrase, cle: a.cle })
      message = `Phrase ajoutée au mot des hôtes de ${a.nom}.`
      await lire()
    } catch (err) { message = err.message }
  }
  const tuiles = [
    { cle: 'donnees', nom: 'Dossier de données', icone: Database, aide: 'le dossier refuse l\'écriture' },
    { cle: 'fiches', nom: 'Invités sans fiche', icone: UserPlus, aide: 'annoncés par Home Assistant' },
    { cle: 'dates', nom: 'Dates à vérifier', icone: CalendarClock, aide: 'différentes dans carnet' },
    { cle: 'anniversaires', nom: 'Anniversaires proches', icone: Cake, aide: 'à 14 jours du séjour' },
    { cle: 'recidives', nom: 'Récidives à relire', icone: Siren, aide: 'publication à scandale, dès le 2e séjour' },
    { cle: 'eurovisions', nom: 'Good Evening Europe!', icone: Mic, aide: 'édition spéciale Eurovision à relire' },
    { cle: 'eurovision_versions', nom: 'Nouvelle version du résultat', icone: History, aide: 'Douze points a reclôturé une soirée déjà parue' },
    { cle: 'relire', nom: 'Livrets à relire', icone: BookOpenCheck, aide: 'avant d\'approuver' },
    { cle: 'scandales', nom: 'Photos « scandale » à trouver', icone: ImageOff, aide: 'à taguer dans Immich' },
    { cle: 'sans_scandale', nom: 'Aucune photo « scandale »', icone: ImagePlus, aide: 'personne sans photo taguée dans Immich' },
    { cle: 'erreurs', nom: 'Préparations en échec', icone: TriangleAlert, aide: 'sources illisibles' },
  ]
  onMount(lire)
</script>

<header class="mb-5">
  <h1 class="titre">À traiter</h1>
</header>

{#if message}<p class="mb-4 rounded-xl border px-4 py-2 text-secondaire" role="status">{message}</p>{/if}

<AllerALaTuile pret={t != null} />

{#if t}
  <div class="grid grid-cols-2 gap-3 md:grid-cols-3 lg:grid-cols-4" role="group" aria-label="Tuiles">
    {#each tuiles as tu}
      {@const Icone = tu.icone}
      {#if t[tu.cle]?.length}
        <Button variant="outline" id={tu.cle.replace(/_/g, '-')} aria-pressed={choisi === tu.cle} data-selection="propre" onclick={() => (choisi = tu.cle)}
                class="h-auto min-h-28 w-full flex-col items-stretch justify-start gap-1 rounded-2xl bg-card p-4 text-left font-normal whitespace-normal hover:bg-card aria-pressed:ring-1 aria-pressed:ring-primary">
          <span class="flex items-start justify-between"><Icone class="size-6 text-app-texte" aria-hidden="true" /><span class="chiffre text-grand">{t[tu.cle].length}</span></span>
          <span class="font-medium">{tu.nom}</span>
          <span class="text-secondaire text-muted-foreground">{tu.aide}</span>
        </Button>
      {/if}
    {/each}
  </div>

  {#if t.total === 0}
    <Vide ton="calme" titre="Rien à traiter." texte="Les livrets des invités attendus sont prêts." />
  {/if}

  {#if choisi === 'fiches' && t.fiches.length}
    <section class="mt-4" aria-label="Invités sans fiche">
      <p class="mb-2 text-secondaire text-muted-foreground">Le nom vient de la réservation. Crée la fiche avec la date de naissance, ou rattache ce nom à une fiche existante (champ « autres noms » de la fiche).</p>
      <Repliable titre="Invités sans fiche" nombre={t.fiches.length}>
        <ul class="grid gap-3 p-2">
          {#each t.fiches as f}
            <li class="rounded-xl border p-3">
              <div class="flex flex-wrap items-center justify-between gap-2">
                <span><b>{f.nom}</b> <span class="text-secondaire text-muted-foreground">· chambre {f.chambre}, {dateCourte(f.du)} → {dateCourte(f.jusqu_au)}</span>
                  {#if f.carnet?.naissance}<span class="block text-secondaire text-valide">Carnet : né·e le {dateCourte(f.carnet.naissance)}</span>
                  {:else if f.carnet?.jour}<span class="block text-secondaire text-app-texte">Carnet : le {f.carnet.jour === 1 ? '1er' : f.carnet.jour} {MOIS[f.carnet.mois - 1]}, année inconnue</span>
                  {:else if f.carnet?.plusieurs}<span class="block text-secondaire text-muted-foreground">Carnet : plusieurs contacts à ce nom</span>{/if}</span>
                <span class="flex flex-wrap gap-2">
                  {#if f.carnet?.naissance}<Button size="sm" onclick={() => depuisCarnet(f)}>Créer d'après carnet</Button>{/if}
                  <Button size="sm" variant="outline" onclick={() => (ficheDe = ficheDe === f.nom ? null : f.nom)}>Créer la fiche</Button>
                  <Button size="sm" variant="outline" onclick={() => ignorer('fiche', f.nom)}>Pas de livret</Button>
                </span>
              </div>
              {#if ficheDe === f.nom}<div class="mt-3"><FicheForm valeur={{ nom: f.nom }} onvalider={creer} onannuler={() => (ficheDe = null)} /></div>{/if}
            </li>
          {/each}
        </ul>
      </Repliable>
    </section>
  {:else if choisi === 'dates' && t.dates.length}
    <section class="mt-4" aria-label="Dates à vérifier">
      <p class="mb-2 text-secondaire text-muted-foreground">Carnet ne donne pas la même date que la fiche. Prendre celle de carnet refait le livret.</p>
      <Repliable titre="Dates de naissance à vérifier" nombre={t.dates.length}>
        <ul class="grid gap-3 p-2">
          {#each t.dates as d}
            <li class="flex flex-wrap items-center justify-between gap-2 rounded-xl border p-3">
              <span><a class="font-semibold underline-offset-4 hover:underline" href={'#/livret/' + d.id}>{d.nom}</a>
                <span class="block text-secondaire">Gazette : {dateCourte(d.gazette)} · <span class="text-app-texte">carnet : {dateCourte(d.carnet)}</span></span></span>
              <span class="flex flex-wrap gap-2">
                <Button size="sm" onclick={() => prendreDate(d)}>Prendre celle de carnet</Button>
                <Button size="sm" variant="outline" onclick={() => ignorer('date', d.cle)}>Garder la fiche</Button>
              </span>
            </li>
          {/each}
        </ul>
      </Repliable>
    </section>
  {:else if choisi === 'anniversaires' && t.anniversaires.length}
    <section class="mt-4" aria-label="Anniversaires proches">
      <Repliable titre="Anniversaires proches du séjour" nombre={t.anniversaires.length}>
        <ul class="grid gap-4 p-2">
          {#each t.anniversaires as a}
            <li class="rounded-xl border p-3">
              <p class="flex flex-wrap items-center justify-between gap-2">
                <span><a class="font-semibold underline-offset-4 hover:underline" href={'#/livret/' + a.id}>{a.nom}</a> : anniversaire <b class="text-app-texte">{a.libelle}</b>,
                  le {dateCourte(a.anniversaire)} <span class="text-secondaire text-muted-foreground">(chambre {a.sejour.chambre}, {dateCourte(a.sejour.du)} → {dateCourte(a.sejour.jusqu_au)})</span></span>
                <Button size="sm" variant="outline" onclick={() => ignorer('anniversaire', a.cle)}>Ignorer</Button>
              </p>
              <ul class="mt-2 grid gap-2">
                {#each a.phrases as p}
                  <li class="flex flex-wrap items-center justify-between gap-2 text-secondaire">
                    <span class="font-serif italic">« {p} »</span>
                    <Button size="sm" variant="outline" onclick={() => ajouter(a, p)}>Ajouter au mot des hôtes</Button>
                  </li>
                {/each}
              </ul>
            </li>
          {/each}
        </ul>
      </Repliable>
    </section>
  {:else if choisi === 'relire' && t.relire.length}
    <section class="mt-4" aria-label="Livrets à relire">
      <Repliable titre="Livrets à relire" nombre={t.relire.length}>
        <ul class="grid gap-2 p-2">
          {#each t.relire as r}
            <li class="flex items-center justify-between gap-2"><a class="underline-offset-4 hover:underline" href={'#/livret/' + r.id}>{r.nom}</a>
              {#if r.attendu}<span class="text-petit text-app-texte">invité attendu</span>{/if}</li>
          {/each}
        </ul>
      </Repliable>
    </section>
  {:else if choisi === 'recidives' && t.recidives.length}
    <section class="mt-4" aria-label="Récidives à relire">
      <p class="mb-2 text-secondaire text-muted-foreground">Relire chaque photo et sa légende, retirer ce qui pourrait gêner, puis approuver.</p>
      <Repliable titre="La Récidive : éditions à relire" nombre={t.recidives.length}>
        <ul class="grid gap-2 p-2">
          {#each t.recidives as r}
            <li class="flex items-center justify-between gap-2"><a class="underline-offset-4 hover:underline" href={'#/recidive/' + r.id}>{r.nom} · N° {r.numero}</a>
              <span class="flex flex-wrap items-center gap-3"><span class="text-petit {r.attendu ? 'text-app-texte' : 'text-muted-foreground'}">{r.attendu ? 'invité attendu le ' : 'séjour du '}{dateCourte(r.sejour_du)}</span>
                <SupprimerEdition id={r.id} nom={r.nom} numero={r.numero} retirable={r.sejour_retirable} compact onfait={lire} /></span></li>
          {/each}
        </ul>
      </Repliable>
    </section>
  {:else if choisi === 'eurovisions' && t.eurovisions?.length}
    <section class="mt-4" aria-label="Good Evening Europe! à relire">
      <p class="mb-2 text-secondaire text-muted-foreground">Un numéro par soirée clôturée dans Douze points. Relire les images, les photos des duos et les commentaires tirés au hasard, puis approuver.</p>
      <Repliable titre="Good Evening Europe! : numéros à relire" nombre={t.eurovisions.length}>
        <ul class="grid gap-2 p-2">
          {#each t.eurovisions as n (n.id)}
            <li class="flex flex-wrap items-center justify-between gap-2"><a class="underline-offset-4 hover:underline" href={'#/eurovision/' + n.id}>{n.nom} · N° {n.numero}</a>
              <span class="text-petit text-muted-foreground">{n.livret === 'qualifies' ? 'livret « qualifiés »' : 'livret « finale »'}{n.date ? ' · ' + dateCourte(n.date) : ''}</span></li>
          {/each}
        </ul>
      </Repliable>
    </section>
  {:else if choisi === 'eurovision_versions' && t.eurovision_versions?.length}
    <section class="mt-4" aria-label="Nouvelle version du résultat">
      <p class="mb-2 text-secondaire text-muted-foreground">Douze points a reclôturé une soirée dont le numéro a déjà paru. Le numéro imprimé ne change jamais seul : ouvre-le pour le refaire avec la nouvelle version, ou le garder tel quel.</p>
      <Repliable titre="Nouvelle version du résultat" nombre={t.eurovision_versions.length}>
        <ul class="grid gap-2 p-2">
          {#each t.eurovision_versions as n (n.id)}
            <li class="flex flex-wrap items-center justify-between gap-2"><a class="underline-offset-4 hover:underline" href={'#/eurovision/' + n.id}>{n.nom} · N° {n.numero}</a>
              <span class="text-petit text-muted-foreground">paru avec la version {n.version}, version {n.version_dispo} disponible</span></li>
          {/each}
        </ul>
      </Repliable>
    </section>
  {:else if choisi === 'scandales' && t.scandales.length}
    <section class="mt-4" aria-label="Photos scandale à trouver">
      <p class="mb-2 text-secondaire text-muted-foreground">Pas assez de photos récentes, et aucune photo de la personne avec le tag « scandale » dans Immich pour compléter. Tague quelques vieilles photos dans Immich, puis « Compléter » dans l'édition.</p>
      <Repliable titre="Photos « scandale » à trouver" nombre={t.scandales.length}>
        <ul class="grid gap-2 p-2">
          {#each t.scandales as s}
            <li class="flex flex-wrap items-center justify-between gap-2 rounded-xl border p-3">
              <span><a class="font-semibold underline-offset-4 hover:underline" href={'#/recidive/' + s.id}>{s.nom}</a>
                <span class="block text-secondaire text-muted-foreground">{s.photos} photo{s.photos > 1 ? 's' : ''} sur {s.places}{s.tag_absent ? ' · le tag « scandale » n\'existe pas encore dans Immich' : ''}</span></span>
              <Button size="sm" variant="outline" onclick={() => ignorer('scandale', s.cle)}>Ignorer</Button>
            </li>
          {/each}
        </ul>
      </Repliable>
    </section>
  {:else if choisi === 'sans_scandale' && t.sans_scandale?.length}
    <section class="mt-4" aria-label="Aucune photo scandale">
      <p class="mb-2 text-secondaire text-muted-foreground">Ces personnes n'ont aucune photo taguée « scandale » dans Immich : La Récidive n'aura rien pour compléter s'il manque des photos récentes. Tague quelques vieilles photos dans Immich ; le compte est refait toutes les 6 heures et envoyé à carnet.</p>
      <Repliable titre="Aucune photo « scandale »" nombre={t.sans_scandale.length}>
        <ul class="grid gap-2 p-2">
          {#each t.sans_scandale as s}
            <li class="flex flex-wrap items-center justify-between gap-2 rounded-xl border p-3">
              <span><a class="font-semibold underline-offset-4 hover:underline" href={'#/livret/' + s.id}>{s.nom}</a>
                {#if s.tag_absent}<span class="block text-secondaire text-muted-foreground">le tag « scandale » n'existe pas encore dans Immich</span>{/if}</span>
              <Button size="sm" variant="outline" onclick={() => ignorer('sans_scandale', s.cle)}>Ignorer</Button>
            </li>
          {/each}
        </ul>
      </Repliable>
    </section>
  {:else if choisi === 'donnees' && t.donnees?.length}
    <section class="mt-4 rounded-2xl border border-destructive/60 bg-card p-4" aria-label="Dossier de données">
      <p class="text-courant" role="alert">Le dossier de données refuse l'écriture : vérifier le volume du NAS (plein, en lecture seule) puis redémarrer Gazette.</p>
    </section>
  {:else if choisi === 'erreurs' && t.erreurs.length}
    <section class="mt-4" aria-label="Préparations en échec">
      <Repliable titre="Préparations en échec" nombre={t.erreurs.length} ouvert={true}>
        <ul class="grid gap-2 p-2">
          {#each t.erreurs as r}
            <li><a class="underline-offset-4 hover:underline" href={r.recidive ? '#/recidive/' + r.recidive : '#/livret/' + r.id}>{r.nom}{r.recidive ? ' · La Récidive' : ''}</a> <span class="text-secondaire text-destructive">{r.erreur}</span></li>
          {/each}
        </ul>
      </Repliable>
    </section>
  {/if}
{:else}
  <Attente forme="tuiles" nombre={4} libelle="Lecture de ce qui attend…" />
{/if}

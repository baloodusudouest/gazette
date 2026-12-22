<script>
  // 0.38 : les gros titres et les remarques de Good Evening Europe!, réécrits par l'IA du PC si on le veut. Un ton à
  // toucher, un seul bouton plein, puis pour chaque texte : le texte actuel, les propositions, « Garder l'actuel ».
  // Rien ne change sans un choix ; « Revenir au texte calculé » défait un choix. Les demandes passent par la file
  // commune de l'IA, un texte après l'autre ; les propositions non choisies restent jusqu'à la prochaine visite.
  import Sparkles from '@lucide/svelte/icons/sparkles'
  import { api } from '$lib/api.js'
  import { Button } from '$lib/components/ui/button/index.js'
  import Repliable from '$lib/components/Repliable.svelte'
  import AutresIa from '$lib/AutresIa.svelte'
  import Proposition from '$lib/Proposition.svelte'
  import { enfiler } from '$lib/fileIa.svelte.js'

  let { id, textes, tons, ia, avant, onchange } = $props()
  let ton = $state('')
  let enCours = $state('')       // clé du texte demandé à l'IA
  let erreur = $state('')
  let erreurs = $state({})       // {clé: message} : un texte pour lequel l'IA n'a rien rendu d'utilisable
  let neuves = $state({})        // {clé: {propositions, modele}} reçues depuis la lecture du numéro
  let demandes = $state(0)       // rouvre la liste à chaque demande

  const liste = $derived(textes.map((t) => ({ ...t, ...(neuves[t.cle] ?? {}) })))
  const attentes = $derived(liste.filter((t) => t.propositions.length).length)
  const pourquoi = $derived(!ia.regle ? 'IA du PC pas réglée (GAZETTE_OLLAMA_URL vide) : voir Connexion › IA du PC.'
    : !ton ? 'Choisis d’abord un ton.' : '')
  const GROUPES = [['titre', 'Les gros titres'], ['remarque', 'Les remarques']]

  async function demander(t, second = false) {
    enCours = t.cle
    const r = await enfiler(t.nom, () => api.post(`/api/eurovisions/${id}/textes/proposer`, { cle: t.cle, ton, ...(second ? { second: true } : {}) }))
    neuves = { ...neuves, [t.cle]: { propositions: r.propositions, modele: r.modele } }
  }
  async function reecrire() {
    erreur = ''; erreurs = {}; demandes += 1
    try {
      await avant()
      for (const t of textes) {
        try { await demander(t) }
        catch (err) {
          if (err.statut !== 422) throw err          // IA injoignable : on s'arrête là
          erreurs = { ...erreurs, [t.cle]: err.message }
        }
      }
    } catch (err) {
      erreur = err.message
      if (err.statut === 409) { neuves = {}; await onchange() }     // le résultat a changé : relire le numéro
    }
    enCours = ''
  }
  async function autres(t) {
    erreur = ''
    try {
      if (!ton) { erreur = 'Choisis d’abord un ton.'; return }
      await demander(t, true)
    } catch (err) { erreur = err.message }
    enCours = ''
  }
  async function choisir(t, corps) {
    erreur = ''
    try {
      await avant()
      await api.put(`/api/eurovisions/${id}/textes/${t.cle}`, corps)
      const { [t.cle]: _, ...reste } = neuves
      neuves = reste
      await onchange()
    } catch (err) { erreur = err.message }
  }
</script>

<section class="min-w-0 rounded-2xl border bg-card p-4" aria-label="Textes du livret">
  <h2 class="etiquette mb-1">Les gros titres et les remarques</h2>
  <p class="mb-3 text-petit text-muted-foreground">L’IA du PC propose d’après les scores, les chansons et les commentaires. Rien ne change sans ton choix. Relis les chiffres : elle peut se tromper.</p>
  <div class="mb-3 flex flex-wrap gap-2" role="group" aria-label="Ton des propositions">
    {#each tons as x (x.cle)}
      <Button size="sm" variant="outline" aria-pressed={ton === x.cle} onclick={() => (ton = x.cle)}>{x.nom}</Button>
    {/each}
  </div>
  <div class="flex flex-wrap items-center gap-2">
    <Button attente={!!pourquoi} {pourquoi} disabled={!!enCours} onclick={reecrire}>
      <Sparkles class="size-4" aria-hidden="true" />{enCours ? 'L’IA écrit…' : 'Réécrire avec l’IA'}
    </Button>
    {#if attentes && !enCours}<span class="text-petit text-muted-foreground">{attentes} texte{attentes > 1 ? 's' : ''} à choisir</span>{/if}
  </div>
  {#if erreur}<p class="mt-2 text-secondaire break-words text-destructive" role="alert">{erreur}</p>{/if}

  <div class="mt-3">
    {#key demandes}
      <Repliable titre="Les textes" nombre={liste.length} ouvert={demandes > 0 || attentes > 0 ? true : undefined}>
        {#each GROUPES as [sorte, nomGroupe] (sorte)}
          <h3 class="etiquette px-2 pt-2">{nomGroupe}</h3>
          <ul class="grid min-w-0 gap-2 p-2">
            {#each liste.filter((t) => t.sorte === sorte) as t (t.cle)}
              <li class="grid min-w-0 gap-1.5 rounded-xl border p-2" aria-label={t.nom}>
                <span class="text-petit font-medium tracking-wide text-muted-foreground uppercase">{t.nom}{t.choisi ? ' · réécrit' : ''}</span>
                <p class="text-secondaire break-words">{t.actuel}</p>
                {#if t.choisi}
                  <div><Button size="sm" variant="outline" onclick={() => choisir(t, { texte: null })}>Revenir au texte calculé</Button></div>
                {/if}
                {#if enCours === t.cle}<p class="text-petit text-muted-foreground" role="status">L’IA écrit…</p>{/if}
                {#if erreurs[t.cle]}<p class="text-petit break-words text-destructive">{erreurs[t.cle]}</p>{/if}
                {#if t.propositions.length}
                  <ul class="grid gap-1 rounded-lg border border-dashed p-1.5" aria-label="Propositions : {t.nom}">
                    {#each t.propositions as p (p)}
                      <li><Proposition onclick={() => choisir(t, { texte: p })}>{p}</Proposition></li>
                    {/each}
                    <li><Button size="sm" variant="outline" onclick={() => choisir(t, { garder: true })}>Garder l’actuel</Button></li>
                    <li><AutresIa modele={t.modele} second={ia.second} attente={!!enCours} onautres={() => autres(t)} /></li>
                  </ul>
                {/if}
              </li>
            {/each}
          </ul>
        {/each}
      </Repliable>
    {/key}
  </div>
</section>

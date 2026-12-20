<script>
  // Sous la fiche « Paperless » de Connexion (0.37.0, ex-bloc de Réglages) : chaque numéro approuvé y est rangé (anciens numéros
  // envoyés une fois, vérification des numéros disparus, renvoi à la main). Tant qu'un envoi est en cours, la liste se relit
  // toute seule (5 s) : un « Annuler » n'est jamais périmé.
  import { onMount } from 'svelte'
  import { api } from '$lib/api.js'
  import { Button } from '$lib/components/ui/button/index.js'
  import Repliable from '$lib/components/Repliable.svelte'
  import BoutonMaintenu from '$lib/components/BoutonMaintenu.svelte'

  // 0.30 : Paperless (chaque numéro approuvé y est rangé ; anciens numéros envoyés une fois ; renvoi à la main)
  let pl = $state({ etat: null, message: '', encours: false })
  const ETATS_PL = { attente: 'en file', parti: 'envoyé, recherche en cours', range: 'rangé', a_verifier: 'à vérifier', abandon: 'abandonné' }
  // 0.31.3 : tant qu'un envoi est en cours, la liste se relit toute seule (5 s) : un « Annuler » n'est jamais périmé
  let suiviPl = null
  async function lirePaperless() {
    try { pl.etat = await api.get('/api/paperless') } catch { pl.etat = null }
    clearTimeout(suiviPl)
    if (pl.etat?.elements?.some((x) => x.etat === 'attente' || x.etat === 'parti')) suiviPl = setTimeout(lirePaperless, 5000)
  }
  $effect(() => () => clearTimeout(suiviPl))
  function depart(s) {
    return s >= 60 ? `part dans ${Math.floor(s / 60)} min ${String(s % 60).padStart(2, '0')}` : `part dans ${s} s`
  }
  // 0.32.0 (socle 0.12.4) : numéros supprimés dans Paperless : vérifier, puis renvoyer avec le geste de confirmation du socle ; jamais seul
  async function verifierPaperless() {
    pl.encours = true; pl.message = ''
    try {
      const r2 = await api.post('/api/paperless/verifier', {})
      pl.message = r2.disparus
        ? `${r2.disparus} numéro(s) sur ${r2.verifies} n'existent plus dans Paperless : ${r2.a_renvoyer} à renvoyer, ${r2.a_retirer} sans objet (un double effacé, ou une autre copie est encore là).`
        : `Les ${r2.verifies} numéros rangés sont bien dans Paperless.`
      if (r2.erreurs) pl.message += ` ${r2.erreurs} pas vérifié(s) : Paperless n'a pas répondu.`
      await lirePaperless()
    } catch (err) { pl.message = err.message } finally { pl.encours = false }
  }
  async function renvoyerDisparus() {
    pl.encours = true; pl.message = ''
    try {
      const r2 = await api.post('/api/paperless/disparus/renvoyer', {})
      pl.message = `${r2.remis} numéro(s) remis en file, ${r2.retires} retiré(s) de la liste.`
      await lirePaperless()
    } catch (err) { pl.message = err.message } finally { pl.encours = false }
  }
  // 0.31.2 : « Renvoyer » crée un second document : geste de confirmation du socle (BoutonMaintenu), un seul geste à la fois
  let geste = $state('')
  async function gestePaperless(e, quoi) {
    if (geste) return
    geste = e.cle; pl.message = ''
    try {
      await api.post(`/api/paperless/${encodeURIComponent(e.cle)}/${quoi}`, {})
      pl.message = quoi === 'renvoyer' ? `« ${e.titre} » renvoyé : il part dans 2 minutes (« Annuler » d'ici là), puis un second document sera créé dans Paperless.`
        : quoi === 'annuler' ? `« ${e.titre} » retiré de la file : rien ne partira.` : 'Nouvelle recherche lancée.'
      await lirePaperless()
    } catch (err) { pl.message = err.message } finally { geste = '' }
  }
  onMount(lirePaperless)
</script>

  <section class="mt-4 flex min-w-0 flex-col gap-2 rounded-2xl border bg-card p-5" aria-label="Paperless : numéros envoyés" data-extras="paperless">
    <h2 class="text-intertitre font-semibold">Numéros envoyés à Paperless</h2>
    <p class="mt-1 text-secondaire text-muted-foreground">Chaque numéro approuvé (Gazette, La Récidive, Good Evening Europe!) est rangé dans Paperless en PDF de lecture, avec l'étiquette de la publication et celle de la personne ou de la soirée. Un numéro n'y part qu'une fois : le réapprouver ne le renvoie pas. Les numéros déjà rangés reçoivent aussi l'étiquette de la publication : inutile de les renvoyer ; « Renvoyer » crée un second document (pour un numéro corrigé).</p>
    {#if pl.etat && !pl.etat.relie}
      <p class="mt-2 text-secondaire">Pas relié : il manque le jeton du compte « gazette » de Paperless (variable de la stack).</p>
    {:else if pl.etat}
      <div class="mt-3 flex flex-wrap items-center gap-3">
        <span class="text-secondaire text-muted-foreground">{pl.etat.anciens ? `${pl.etat.anciens} numéro(s) pas encore dans Paperless` : 'Tous les numéros approuvés sont en file ou rangés.'}</span>
        <Button variant="outline" disabled={pl.encours} onclick={verifierPaperless}>Vérifier dans Paperless</Button>
      </div>
      {#if pl.etat.resume.disparus && !pl.etat.lecture_seule}
        <div class="mt-3 flex flex-wrap items-center gap-3 text-secondaire" data-bloc="disparus">
          <span class="text-destructive">{pl.etat.resume.disparus} numéro(s) rangé(s) n'existent plus dans Paperless{pl.etat.a_renvoyer ? ` : ${pl.etat.a_renvoyer} à renvoyer (aucune autre copie)` : ''}. Videz d'abord la corbeille de Paperless.</span>
          <BoutonMaintenu forme="bouton" nom={pl.etat.a_renvoyer ? `Renvoyer ${pl.etat.a_renvoyer} numéro(s)` : 'Nettoyer la liste'} disabled={pl.encours} onconfirme={renvoyerDisparus} />
        </div>
      {/if}
      {#if pl.etat.resume.en_attente}<p class="mt-2 text-secondaire text-muted-foreground">{pl.etat.resume.en_attente} envoi(s) en cours{pl.etat.resume.a_signaler ? ', dont un depuis plus de 24 h' : ''}.</p>{/if}
      {#if pl.etat.elements.length}
        <Repliable class="mt-3" titre="Les derniers numéros" nombre={Math.min(pl.etat.elements.length, 12)}>
        <ul class="grid gap-1.5 p-1 text-secondaire" aria-label="Numéros envoyés à Paperless">
          {#each pl.etat.elements.slice(0, 12) as e (e.cle)}
            <li class="flex flex-wrap items-center gap-x-3 gap-y-1 rounded-lg border bg-background px-3 py-2">
              <span class="inline-block size-2 shrink-0 rounded-full {e.etat === 'range' && e.disparu ? 'bg-destructive' : e.etat === 'range' ? 'bg-valide' : e.etat === 'a_verifier' ? 'bg-destructive' : 'bg-muted-foreground'}" aria-hidden="true"></span>
              <span class="min-w-0 flex-1 break-words">{e.titre}</span>
              <span class="text-petit text-muted-foreground">{e.etat === 'range' && e.disparu ? 'disparu de Paperless' : ETATS_PL[e.etat] ?? e.etat}{e.etat === 'attente' && e.part_dans ? ` · ${depart(e.part_dans)}` : ''}{e.document_id ? ` · n° ${e.document_id}` : ''}</span>
              {#if e.etat === 'attente'}
                <Button variant="outline" disabled={!!geste} onclick={() => gestePaperless(e, 'annuler')}>Annuler</Button>
              {:else if e.etat === 'a_verifier'}
                <Button variant="outline" onclick={() => gestePaperless(e, 'rechercher')}>Chercher à nouveau</Button>
              {:else if e.etat === 'range' && !e.disparu && !e.cle.includes('-renvoi-')}
                <BoutonMaintenu forme="bouton" nom="Renvoyer" disabled={!!geste} onconfirme={() => gestePaperless(e, 'renvoyer')} />
              {/if}
              {#if e.erreur}<span class="basis-full text-petit text-muted-foreground">{e.erreur}</span>{/if}
            </li>
          {/each}
        </ul>
        </Repliable>
      {/if}
    {/if}
    {#if pl.message}<p class="mt-2 text-secondaire" role="status">{pl.message}</p>{/if}
  </section>


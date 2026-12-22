// 0.31.5 : avertissement du filtre des sujets interdits.
// Le serveur pose l'en-tête `X-Gazette-Filtre-Incomplet` quand des sujets interdits n'ont pas pu être lus
// (carnet injoignable sans fiche gardée, liste de carnet absente) : les propositions sont rendues quand même
// (choix du propriétaire, 28/11/2026) et App.svelte affiche un bandeau orange jusqu'à ce qu'on le ferme.
export const ENTETE_FILTRE = 'X-Gazette-Filtre-Incomplet'

export const filtre = $state({ message: '', le: null })

export function noterFiltre(reponse) {
  const brut = reponse?.headers?.get?.(ENTETE_FILTRE)
  if (!brut) return
  let message = brut
  try { message = decodeURIComponent(brut) } catch { /* en-tête mal encodé : affiché tel quel */ }
  filtre.message = message
  filtre.le = new Date()
}

export function fermerFiltre() {
  filtre.message = ''
  filtre.le = null
}

// D'où l'on vient (format.md § 1, « Retour ») : un écran ouvert depuis un autre porte en haut « ← <écran d'où l'on vient> ».
// Une publication (Gazette d'un invité, La Récidive, numéro Eurovision) s'ouvre depuis Livrets, À traiter ou Archives ;
// la fiche complète d'une personne s'ouvre depuis la publication. `depuis` est mis à jour par App.svelte à chaque
// changement d'adresse, jamais gardé d'une visite à l'autre.
export const ECRANS = { livrets: 'Livrets', 'a-traiter': 'À traiter', archives: 'Archives' }

export const nav = $state({ depuis: '' })

/** L'écran de retour d'une publication : celui d'où l'on vient, sinon Livrets (À traiter pour un numéro Eurovision). */
export function retourDe(defaut = 'livrets') {
  const cle = ECRANS[nav.depuis] ? nav.depuis : defaut
  return { href: '#/' + cle, libelle: ECRANS[cle] }
}

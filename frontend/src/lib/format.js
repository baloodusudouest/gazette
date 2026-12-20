// Petites mises en forme communes aux écrans. Les dates viennent de dates.ts (socle 0.17.0) : « 20 déc. 2026 », jamais
// une autre forme.
// 0.37.0 : « Approuvée » (une publication) ; l'état « à relire » est neutre (la couleur de l'appli n'est pas celle d'un état).
export const ETATS = {
  a_preparer: { nom: 'À préparer', ton: 'muted' },
  en_preparation: { nom: 'En préparation…', ton: 'muted' },
  a_relire: { nom: 'À relire', ton: 'muted' },
  approuve: { nom: 'Approuvée', ton: 'valide' },
  vide: { nom: 'Sans photo : la Gazette sert', ton: 'muted' },
}
export const PORTEES = { jour: 'le jour même', veille: 'la veille', semaine: 'la semaine', mois: 'le mois', autour: 'autour', annee: "l'année", vide: 'aucune' }
// 0.22 : nom court d'un modèle de l'IA pour un bouton : « qwen2.5:14b » → « qwen », « mistral-nemo » → « mistral »
export function nomCourt(modele) {
  const m = String(modele || '').split(':')[0]
  return m.match(/^[a-z]+/i)?.[0] || m
}
// Une aide de réglage : majuscule au début, point à la fin (0.37.0 ; le serveur peut déjà l'écrire ainsi).
export function phrase(texte) {
  const t = String(texte || '').trim()
  if (!t) return ''
  const m = t[0].toLocaleUpperCase('fr') + t.slice(1)
  return /[.!?…»)]$/.test(m) ? m : m + '.'
}

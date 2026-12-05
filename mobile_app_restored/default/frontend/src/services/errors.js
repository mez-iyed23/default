/** Lecture des corps d'erreur de l'API (module pur, teste par `npm test`). */

/**
 * Message lisible d'une erreur. Enveloppe P1 :
 * `{ error: { code, message, details, request_id } }` ; pour une erreur de
 * validation, le premier message de champ est plus parlant que le message
 * generique (les autres codes, ex. `conflict`, gardent `message`).
 */
export function extraireMessage(data, fallback) {
  if (!data) return fallback;
  if (typeof data === "string") return data;
  if (data.error && typeof data.error === "object") {
    const { code, message, details } = data.error;
    if (code === "validation_error" && details && typeof details === "object") {
      const premier = Object.values(details)[0];
      const texte = Array.isArray(premier) ? premier[0] : premier;
      if (typeof texte === "string") return texte;
    }
    if (typeof message === "string" && message) return message;
  }
  if (typeof data.detail === "string") return data.detail;
  if (typeof data.message === "string") return data.message;
  if (typeof data === "object") {
    const premiere = Object.entries(data)[0];
    if (premiere) {
      const [, valeur] = premiere;
      const texte = Array.isArray(valeur) ? valeur[0] : valeur;
      if (typeof texte === "string") return `${premiere[0]} : ${texte}`;
    }
  }
  return fallback;
}

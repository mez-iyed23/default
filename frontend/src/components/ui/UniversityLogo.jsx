/**
 * UniversityLogo — blason institutionnel (livre ouvert, flamme du savoir,
 * rameaux de laurier dorés) utilisé dans la barre latérale et l'écran de
 * connexion. Dessiné en SVG pour rester net à toute taille et respecter la
 * palette teal/or de la charte.
 */
export default function UniversityLogo({ className = "size-9" }) {
  return (
    <svg
      viewBox="0 0 64 64"
      role="img"
      aria-label="Université Badji Mokhtar"
      className={className}
    >
      <circle cx="32" cy="32" r="31" fill="var(--color-brand-900, #083d39)" />
      <circle cx="32" cy="32" r="31" fill="none" stroke="var(--color-gold-400, #d4b668)" strokeWidth="1.25" />

      {/* Rameaux de laurier */}
      <g stroke="var(--color-gold-400, #d4b668)" strokeWidth="1.1" fill="none" strokeLinecap="round">
        <path d="M14 46c-3-8-3-18 2-26" />
        <path d="M16 36c-2 .5-4.5 0-6-1.5M17 30c-2 .3-4.3-.5-5.5-2M19 24c-1.7 0-3.7-1-4.6-2.6M22 19c-1.5-.5-3-1.7-3.6-3.4" />
        <path d="M50 46c3-8 3-18-2-26" />
        <path d="M48 36c2 .5 4.5 0 6-1.5M47 30c2 .3 4.3-.5 5.5-2M45 24c1.7 0 3.7-1 4.6-2.6M42 19c1.5-.5 3-1.7 3.6-3.4" />
      </g>

      {/* Livre ouvert */}
      <g fill="var(--color-gold-400, #d4b668)">
        <path d="M32 24c-3.6-2.6-8.6-3.4-13-2.2v16.4c4.4-1.2 9.4-.4 13 2.2z" />
        <path d="M32 24c3.6-2.6 8.6-3.4 13-2.2v16.4c-4.4-1.2-9.4-.4-13 2.2z" />
      </g>
      <path d="M32 24v16.6" stroke="var(--color-brand-900, #083d39)" strokeWidth="0.9" />

      {/* Flamme du savoir */}
      <path
        d="M32 10.5c1.8 2.2 2.8 4 2.8 5.9 0 1.7-1.2 2.6-2.8 2.6s-2.8-.9-2.8-2.6c0-1.9 1-3.7 2.8-5.9z"
        fill="var(--color-gold-400, #d4b668)"
      />
    </svg>
  );
}

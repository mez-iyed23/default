import logo from "../../assets/logos/badji-mokhtar-annaba.jpg";

/**
 * UniversityLogo — blason officiel de l'Université Badji Mokhtar - Annaba,
 * utilisé dans la barre latérale et l'écran de connexion.
 */
export default function UniversityLogo({ className = "size-9" }) {
  return (
    <img
      src={logo}
      alt="Université Badji Mokhtar — Annaba"
      className={`rounded-full object-cover ${className}`}
    />
  );
}

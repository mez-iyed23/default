/** Etat lisible d'une salle M1 (module pur, teste par `npm test`). */

const formatDate = (iso) => {
  const [year, month, day] = String(iso).slice(0, 10).split("-");
  return `${day}/${month}/${year}`;
};

export function roomState(room) {
  if (!room.is_active) return "Desactivee";
  if (room.under_maintenance_today) return "En maintenance";
  if (room.maintenance_start) {
    const end = room.maintenance_end ? ` au ${formatDate(room.maintenance_end)}` : "";
    return `Maintenance prevue du ${formatDate(room.maintenance_start)}${end}`;
  }
  return "Active";
}

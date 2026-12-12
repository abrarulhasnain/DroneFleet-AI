// Hex colors used inside the SVG map (Tailwind classes cannot be used there).
export const COLORS = {
  accent: "#6f9bf2",
  ok: "#5fb98a",
  warn: "#d4a24c",
  bad: "#d8706a",
  violet: "#a595e0",
  teal: "#7fb7c9",
  road: "#3a4554",
  label: "#a9b3c1",
  canvas: "#0e1116",
  ink: "#e7eaee",
};

// Drone status colors and names (used by the map and the drone cards)
export const STATUS_STYLE = {
  available: { color: COLORS.ok, label: "Available" },
  assigned: { color: COLORS.violet, label: "Assigned" },
  delivering: { color: COLORS.accent, label: "Delivering" },
  returning: { color: COLORS.warn, label: "Returning" },
  charging: { color: COLORS.teal, label: "Charging" },
  unavailable: { color: COLORS.bad, label: "Unavailable" },
};

// Map location types: color and display name (also used by the legend)
export const NODE_STYLE = {
  depot: { color: COLORS.accent, label: "Depot" },
  waypoint: { color: "#6b7686", label: "Waypoint" },
  hospital: { color: COLORS.bad, label: "Hospital" },
  clinic: { color: COLORS.violet, label: "Clinic" },
  emergency_center: { color: COLORS.warn, label: "Emergency center" },
  rural_health_center: { color: COLORS.ok, label: "Rural health center" },
  restricted: { color: COLORS.bad, label: "Restricted zone" },
};

// Missions in these states are "in the air" (their route is drawn on the map)
export const ACTIVE_MISSION_STATES = ["dispatching", "delivering", "returning"];
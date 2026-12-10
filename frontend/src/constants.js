// Drone status ke rang aur naam (map aur cards dono yehi use karte hain)
export const STATUS_STYLE = {
  available: { color: "#34d399", label: "Available" },
  assigned: { color: "#a78bfa", label: "Assigned" },
  delivering: { color: "#22d3ee", label: "Delivering" },
  returning: { color: "#fbbf24", label: "Returning" },
  charging: { color: "#60a5fa", label: "Charging" },
  unavailable: { color: "#ef4444", label: "Unavailable" },
};

// Mission ki yeh states "chal rahi" maani jati hain (inka route map par dikhta hai)
export const ACTIVE_MISSION_STATES = ["dispatching", "delivering", "returning"];
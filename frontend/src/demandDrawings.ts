export const DRAWING_IDS = ["ev-cutaway", "crate", "cu-networks", "cu-solar", "cu-wind"] as const;

export type DrawingId = (typeof DRAWING_IDS)[number];

export const DRAWING_ALT: Record<DrawingId, string> = {
  "ev-cutaway":
    "General illustration, not to scale: an electric car drawn in section. A battery pack lies under the floor, not marked as copper. Gold cables run from it to an electric motor at each axle, and arrows show the current flowing out to the motors. Two magnified circles above: on the left a motor cut open, its windings gold; on the right a cable cut through, its core gold.",
  crate: "General illustration: a closed crate with a blank tag; the sheet does not list what this row holds.",
  "cu-networks":
    "General illustration: a transformer cut open to its two windings, and a buried cable cut through to its core. The windings and the core are gold.",
  "cu-solar":
    "General illustration: a tilted solar panel; its gold cable runs to an inverter cut open to a gold coil, and on along a gold line.",
  "cu-wind":
    "General illustration: a wind turbine with its nacelle cut open to a gold generator; a gold cable runs down the tower and under the ground.",
};

// The data-part names of the gold elements in each drawing; the rest of a drawing carries no gold.
export const GOLD_PARTS: Record<DrawingId, readonly string[]> = {
  "ev-cutaway": ["motor-windings", "cable-core"],
  crate: [],
  "cu-networks": ["transformer-windings", "cable-core"],
  "cu-solar": ["cable", "inverter-coil"],
  "cu-wind": ["generator", "cable"],
};

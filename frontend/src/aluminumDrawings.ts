// The drawings the demand block may name. URL imports live in aluminumDrawingUrls.ts so node tests need no Vite.
export const AL_DRAWING_IDS = ["al-transport", "al-can", "al-building", "al-power-line", "al-durables", "al-machinery", "crate"] as const;
export type AlDrawingId = typeof AL_DRAWING_IDS[number];

export const AL_DRAWING_ALT: Record<AlDrawingId, string> = {
  "al-transport":
    "General illustration, not to scale: a car whose body, doors and chassis are ruled as aluminium, and an aircraft whose fuselage and wings are ruled; wheels, glass and lamps are not marked.",
  "al-can": "General illustration: two ruled cans, with a loop from one to the other.",
  "al-building":
    "General illustration: a building whose window frames are ruled; which parts hold aluminium is the assistant's reading.",
  "al-power-line":
    "General illustration: an overhead line between two towers, its conductor cut through with ruled strands.",
  "al-durables":
    "General illustration: a refrigerator and, magnified, a ruled cooling tube; that such tube counts as a consumer durable is the assistant's reading.",
  "al-machinery": "General illustration: a machine on its bed; no part is ruled, since no retained source names one.",
  // The crate's own words (the approved board's): copper's alt speaks of "the sheet", which aluminium has none of.
  crate: "General illustration: a closed crate with a blank tag; nothing is drawn inside it.",
};

// The data-part names of the ruled (aluminium) elements in each drawing; the rest carries no ruling.
export const AL_RULED_PARTS: Record<AlDrawingId, string[]> = {
  "al-transport": ["body", "chassis", "fuselage", "wings"],
  "al-can": ["can"],
  "al-building": ["window-frames"],
  "al-power-line": ["conductor"],
  "al-durables": ["tube"],
  "al-machinery": [],
  crate: [],
};

// Each drawing is served as a file of its own (`?no-inline`), never inlined as a data URI: a data URI is the drawing's
// whole text in the img's src (the SVG namespace "…/2000/svg" among it), and the aluminium page's leak scans read every
// attribute the page holds.
import alBuilding from "./assets/demand/al-building.svg?no-inline";
import alCan from "./assets/demand/al-can.svg?no-inline";
import alDurables from "./assets/demand/al-durables.svg?no-inline";
import alMachinery from "./assets/demand/al-machinery.svg?no-inline";
import alPowerLine from "./assets/demand/al-power-line.svg?no-inline";
import alTransport from "./assets/demand/al-transport.svg?no-inline";
import crate from "./assets/demand/crate.svg?no-inline";
import type { AlDrawingId } from "./aluminumDrawings";

export const AL_DRAWING_URL: Record<AlDrawingId, string> = {
  "al-transport": alTransport,
  "al-can": alCan,
  "al-building": alBuilding,
  "al-power-line": alPowerLine,
  "al-durables": alDurables,
  "al-machinery": alMachinery,
  crate,
};

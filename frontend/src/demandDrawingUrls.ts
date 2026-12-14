import crate from "./assets/demand/crate.svg";
import cuNetworks from "./assets/demand/cu-networks.svg";
import cuSolar from "./assets/demand/cu-solar.svg";
import cuWind from "./assets/demand/cu-wind.svg";
import evCutaway from "./assets/demand/ev-cutaway.svg";
import type { DrawingId } from "./demandDrawings";

export const DRAWING_URL: Record<DrawingId, string> = {
  "ev-cutaway": evCutaway,
  crate,
  "cu-networks": cuNetworks,
  "cu-solar": cuSolar,
  "cu-wind": cuWind,
};

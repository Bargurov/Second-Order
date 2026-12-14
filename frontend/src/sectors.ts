// The Sectors page's catalogue: one record per destination, each laid out in the same card. A new sector is one record
// here, beside its item in the top bar's Sectors row (routes.ts, SECTIONS). A card enters wherever that item enters, so
// the card and the bar never point to different pages: when the Companies item moves to /companies with the company
// index, the card follows with no change here. Fixed words: nothing is read or fetched.
import { SECTIONS } from "./routes.ts";

export type Sector = {
  /** The label of the sector's item in the Sectors row; the card enters at that item's path. */
  row: string;
  name: string;
  /** One sentence: what can be researched there. */
  line: string;
  /** The words of the card's one link. */
  action: string;
};

export type SectorCard = Sector & { path: string };

export const SECTORS: readonly Sector[] = [
  { row: "Metals", name: "Metals",
    line: "Where each metal is produced, who holds the known reserves and how concentrated both are; the copper "
      + "research opens from there.",
    action: "Open Metals" },
  { row: "Fuels", name: "Energy / Fuels",
    line: "Explore EIA spot prices for crude oil and fuels, refinery activity, and U.S. fuel inventories.",
    action: "Open Fuels" },
  { row: "Companies", name: "Companies",
    line: "Company pages built from SEC filings: the reported figures, the mechanisms behind them and the questions "
      + "they leave open.",
    action: "Open Companies" },
];

/** The cards, in catalogue order, each with its item's path. A record whose item is not in the row has no way in and is
 * left out. */
export function sectorCards(sectors: readonly Sector[] = SECTORS): SectorCard[] {
  const items = SECTIONS.find((section) => section.id === "sectors")?.items ?? [];
  return sectors.flatMap((sector) => {
    const item = items.find((entry) => entry.label === sector.row);
    return item ? [{ ...sector, path: item.path }] : [];
  });
}

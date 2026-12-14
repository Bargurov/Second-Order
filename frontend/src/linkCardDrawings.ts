// Small drawings made for one card version, outside the card file so its bytes and SHA-256 stay as published. A drawn
// chain names the things a run of passage steps connects, in order. It is bound to the SHA-256 of the version it was
// drawn for, as the index lists it and the review reply serves it (binding.card_sha256): the page shows the names only
// on that version (linkCardLayout.ts, chainNames), and on any other, even with the same words, shows the steps as the
// card words them, until someone draws the new version. A card nobody drew lays out without one.
export type DrawnChain = { card_sha256: string; steps: string[]; names: string[] };

export const DRAWN_CHAINS: Record<string, DrawnChain> = {
  "hormuz-nitrogen-fertilizer": {
    card_sha256: "279f75f6fa7d2b6a5262016c1b70a60b55f90fc9ca28c78a479d713750ed9e80",
    steps: ["hormuz-nitrogen-step-gas-to-ammonia", "hormuz-nitrogen-step-ammonia-to-urea"],
    names: ["Natural gas", "Ammonia", "Urea"],
  },
};

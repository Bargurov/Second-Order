// The deep research the Metals page opens. Copper and aluminum are the metals whose research is built; another is added
// here only once its pages exist. Fixed words: nothing is read or fetched.

export type ResearchPage = { label: string; path: string; line: string };

export const ALUMINUM_RESEARCH = {
  name: "Aluminum",
  path: "/metals/aluminum",
  line: "From bauxite to metal: the three stages, electricity at the smelter and one documented case.",
  /** "What drives demand" on that page, reached from Metals › By metal › Aluminum. */
  demand: "/metals/aluminum#demand",
} as const;

export const COPPER_RESEARCH: { name: string; path: string; line: string; only: string; pages: readonly ResearchPage[] } = {
  name: "Copper",
  path: "/copper",
  line: "Mine supply, recycling and demand for copper in power grids and electric vehicles.",
  only: "Copper and aluminum have deep research. The comparison on this page covers every metal in the picker.",
  pages: [
    { label: "Copper", path: "/copper",
      line: "Supply and demand, company research, publication comparisons and your notes." },
    { label: "Thesis", path: "/theses/copper", line: "The physical balance, its reasons and risks, with their sources." },
    { label: "Tools", path: "/theses/copper/tools", line: "The coverage calculator and the producer comparison." },
    { label: "Event chains", path: "/theses/copper/events",
      line: "Past events, the sources' own words, and your reviews and readings." },
  ],
};

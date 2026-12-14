// Asking before the app leaves unsaved work. A page registers a check; the router asks every check before it
// changes the page, for links and for Back and Forward. The browser's own unload is guarded separately.
//
// A page may also leave a note of its place: the router tells every registered note the address it is about to show,
// once every check has let it go, for the app's own navigations (links and navigate), never for Back and Forward or a
// link opened in a new tab. A note never stops the app.

/** Given the path the app would show next: a question to confirm, or null to let it go. */
export type LeaveCheck = (pathname: string) => string | null;

const checks = new Set<LeaveCheck>();

/** Register a check; returns the function that removes it (an effect's cleanup). */
export function guardLeaving(check: LeaveCheck): () => void {
  checks.add(check);
  return () => {
    checks.delete(check);
  };
}

/** Whether the app may go to `pathname`. Each check's question is asked; one "no" keeps the page. */
export function mayLeave(pathname: string, confirm: (question: string) => boolean): boolean {
  for (const check of checks) {
    const question = check(pathname);
    if (question !== null && !confirm(question)) return false;
  }
  return true;
}

/** Given the address the app is about to show: note whatever the page needs to come back to. */
export type LeaveNote = (to: URL) => void;

const notes = new Set<LeaveNote>();

/** Register a note; returns the function that removes it (an effect's cleanup). */
export function noteLeaving(note: LeaveNote): () => void {
  notes.add(note);
  return () => {
    notes.delete(note);
  };
}

/** The app is going to `to` (every check let it go): each registered note hears it. */
export function leaving(to: URL): void {
  for (const note of notes) note(to);
}

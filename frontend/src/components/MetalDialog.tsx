import { useLayoutEffect, useRef, type ReactNode } from "react";
import "../metalDialog.css";

/** A native modal leaves the surrounding grid in place and makes the page behind it inert. */
export function MetalDialog({ title, children, onClose }: {
  title: string; children: ReactNode; onClose: () => void;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  useLayoutEffect(() => {
    const dialog = ref.current!;
    const opener = document.activeElement;
    const root = document.documentElement;
    const { overflow, scrollbarGutter } = root.style;
    if (window.innerWidth > root.clientWidth) root.style.scrollbarGutter = "stable";
    root.style.overflow = "hidden";
    dialog.showModal();
    return () => {
      dialog.close();
      root.style.overflow = overflow;
      root.style.scrollbarGutter = scrollbarGutter;
      if (opener instanceof HTMLElement && opener.isConnected) opener.focus({ preventScroll: true });
    };
  }, []);
  return (
    <dialog ref={ref} className="metal-dialog" aria-label={title}
            onCancel={(event) => { event.preventDefault(); onClose(); }}
            onClick={(event) => {
              if (event.target !== event.currentTarget) return;
              const b = event.currentTarget.getBoundingClientRect();
              if (event.clientX < b.left || event.clientX > b.right ||
                  event.clientY < b.top || event.clientY > b.bottom) onClose();
            }}>
      <button type="button" className="metal-dismiss" aria-label="Close" onClick={onClose}>
        <svg width="18" height="18" viewBox="0 0 18 18" aria-hidden="true">
          <path d="M3 3L15 15M3 15L15 3" stroke="currentColor" strokeWidth="1.6" />
        </svg>
      </button>
      <div className="metal-content">{children}</div>
    </dialog>
  );
}

import { useState, type ReactNode } from "react";
import { MetalDialog } from "./MetalDialog";

interface Props {
  title: string;
  drawing: string | null;
  sentence: string;
  closer: string;
  qualification: ReactNode;
  children: () => ReactNode;
}

/** Reuse the card's subject and illustration above the evidence, without duplicating its IDs or controls. */
export function DemandOpener({ title, drawing, sentence, closer, qualification, children }: Props) {
  const [open, setOpen] = useState(false);
  return (
    <>
      <button type="button" className="dm-opener" data-demand-opener="" aria-haspopup="dialog"
              aria-label={`View details for ${title}`} onClick={(event) => {
                event.currentTarget.focus({ preventScroll: true });
                setOpen(true);
              }}>View details <span aria-hidden="true">↗</span></button>
      {open && (
        <MetalDialog title={title} onClose={() => setOpen(false)}>
          <header className="dm-dialog-intro">
            {drawing && <img src={drawing} alt="" />}
            <div>
              <h3>{title}</h3>
              {sentence && <p>{sentence}</p>}
            </div>
          </header>
          {qualification}
          <div className="dm-opened" data-demand-opened="">
            <p className="dm-detail-line">{closer}</p>
            {children()}
          </div>
        </MetalDialog>)}
    </>
  );
}

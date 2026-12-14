// The analogues page alone, for the isolated browser check (analogues-isolated-check.mjs): the site's tokens and the
// page, with no router, shell or other page. The week comes from ?week=, as /fuels/analogues will read it.
import { createRoot } from "react-dom/client";
import "../../src/styles.css";
import { analoguesLocation } from "../../src/analogues.ts";
import { AnaloguesPage } from "../../src/pages/AnaloguesPage";

const place = analoguesLocation("/fuels/analogues", window.location.search);
createRoot(document.getElementById("root")!).render(
  <main className="an-isolated">{place === "not-found" ? <p>Not found</p>
    : <AnaloguesPage week={place?.week ?? null} />}</main>);

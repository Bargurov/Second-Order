"""A chain's computed link, filled from one verified fuels snapshot exactly as the fuels analysis note fills its prose,
or withheld with a fixed reason. Reads only; the figures come from fuels_view.figures_for."""
from . import fuels_notes

NOT_HELD = "Withheld: this snapshot is not on this machine, or the snapshots do not verify"
NOT_COMPUTED = ("Withheld: a series this sentence needs is not verified in this snapshot, or is behind the others")


def fill(text: str, figures: tuple[dict, dict] | None) -> dict:
    """{"text", "problem"}: the sentence filled from the (barrel, Situation Now) of one snapshot, or text None and the
    reason. Never raises."""
    if figures is None:
        return {"text": None, "problem": NOT_HELD}
    barrel, situation = figures
    if barrel is None or barrel.get("state") != "computed":
        return {"text": None, "problem": NOT_COMPUTED}
    try:
        return {"text": fuels_notes.fill(text, barrel, situation), "problem": None}
    except fuels_notes.Unfillable:
        return {"text": None, "problem": NOT_COMPUTED}

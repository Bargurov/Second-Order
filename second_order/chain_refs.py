"""What a general chain's links point at: the fuels drivers and channels (content/fuels) and the metals mechanism list.

Reads only. A reference is "drivers:<id>" or "transmission:<id>" (fuels) or a metals mechanism id. Both fuels files are
checked strictly by their own loaders on first use; a fuels file that cannot be read raises ChainRefused(500,
UNREADABLE), a metals list that cannot be read its loader's ChainRefused. Loading a chain never reads them
(chain_schema): the pin checks a version against them (chain_links.check_content) and the comparison reads them
(chain_compare), where content that cannot be read makes the chain cannot be verified (readable says which).
"""
from pathlib import Path

from . import fuels_mechanisms
from .event_chain_schema import ChainRefused, load_mechanisms, mechanisms_dir
from .fuels_sources import FuelsRefused

UNREADABLE = "content: the fuels mechanism files cannot be read"


class Refs:
    def __init__(self, fuels_content: Path, metals: Path):
        self.fuels_content = Path(fuels_content)
        self.metals = Path(metals)
        self._files: dict[str, dict | None] | None = None
        self._latest: dict[str, str] | None = None

    def _fuels(self) -> dict[str, dict | None]:
        if self._files is None:
            try:
                self._files = {"drivers": fuels_mechanisms.load_drivers(self.fuels_content),
                               "transmission": fuels_mechanisms.load_transmission(self.fuels_content)}
            except FuelsRefused:
                raise ChainRefused(500, UNREADABLE) from None
        return self._files

    def item(self, ref: str) -> dict | None:
        """The driver or channel a "drivers:<id>" or "transmission:<id>" reference names, or None."""
        kind, _, ident = ref.partition(":")
        file = self._fuels().get(kind)
        if file is None:
            return None
        return next((item for item in file["items"] if item["id"] == ident), None)

    def metals_text(self, id: str) -> str | None:
        """The text of a metals mechanism in the latest published version of the list, or None."""
        if self._latest is None:
            versions = load_mechanisms(mechanisms_dir(self.metals))
            self._latest = versions[max(versions)]["entries"]
        return self._latest.get(id)

    def readable(self, ref: str) -> bool:
        """Whether the content a reference points into can be read: the metals mechanism list for a "metals:" reference,
        else the fuels drivers and transmission files (read together), of which the reference's own file must be held.
        An absent file is content this machine cannot read, as an unreadable one is, never an item that is not held."""
        try:
            if ref.startswith("metals:"):
                self.metals_text("")
                return True
            return self._fuels().get(ref.partition(":")[0]) is not None
        except (ChainRefused, OSError):
            return False

    def state(self, ref: str) -> dict:
        """The author and review of the file the reference's item is in."""
        file = self._fuels().get(ref.partition(":")[0])
        if file is None or self.item(ref) is None:
            raise ChainRefused(500, UNREADABLE)
        return {"author": file["author"], "review": dict(file["review"])}

    def title(self, ref: str) -> str:
        item = self.item(ref)
        if item is None:
            raise ChainRefused(500, UNREADABLE)
        return item["title"] if ref.startswith("drivers:") else item["sector"]


def sentence_of(text: str, claim: str) -> str:
    """The sentence of text (split after ". ") that holds claim; the whole text when no one sentence does."""
    parts = text.split(". ")
    sentences = [part + ". " if number < len(parts) - 1 else part for number, part in enumerate(parts)]
    for sentence in sentences:
        if claim in sentence:
            return sentence.strip()
    return text

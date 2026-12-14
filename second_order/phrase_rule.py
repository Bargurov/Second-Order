"""The one causal and forecast phrase rule: the phrases a page's own words may not use, shared by the fuels notes and
mechanism files and by the company pages. It imports nothing from second_order."""
import re

REFUSED_PHRASES = ("caused", "causes", "drove", "driven by", "due to", "because of", "as a result of", "led to",
                   "triggered", "will rise", "will fall", "will increase", "will decrease", "forecast", "expect",
                   "expects", "expected")
_PHRASE = re.compile(r"(?<!\w)(?:" + "|".join(r"\s+".join(map(re.escape, p.split())) for p in REFUSED_PHRASES)
                     + r")(?!\w)", re.IGNORECASE)


def refused_phrase(text: str) -> bool:
    """Whether the text holds a refused causal or forecast phrase: any case, word-bounded, any whitespace (a line break
    or a non-breaking space too) inside a phrase. The one rule for the notes' prose and the mechanism files."""
    return bool(_PHRASE.search(text))

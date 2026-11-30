"""Build common character windows for the two fixed BERT tokenizers."""
from dataclasses import dataclass

from contract import MAX_LENGTH, OVERLAP

CONTEXT = ("section", "title", "previous_same_section", "next_same_section")


@dataclass(frozen=True)
class Window:
    start: int
    end: int
    ids: tuple
    target_ends: tuple
    context_lengths: tuple


class WindowBuilder:
    def __init__(self, tokenizers, max_length=MAX_LENGTH, overlap=OVERLAP):
        self.tokenizers = tuple(tokenizers)
        self.max_length = max_length
        self.overlap = overlap
        if not 0 < overlap < max_length - 2:
            raise ValueError("invalid window budget")
        for tok in self.tokenizers:
            if not tok.is_fast or any(x is None for x in (tok.cls_token_id, tok.sep_token_id, tok.pad_token_id)):
                raise ValueError("require a fast BERT tokenizer with CLS, SEP and PAD")

    def _tokens(self, text):
        return [tuple(tok.encode(text, add_special_tokens=False, verbose=False))
                for tok in self.tokenizers]

    def _boundaries(self, text, limit=None):
        cuts = {0, len(text)}
        for tok in self.tokenizers:
            offsets = tok(text, add_special_tokens=False, return_offsets_mapping=True,
                          verbose=False)["offset_mapping"]
            # Candidate cuts near the budget are sufficient for long prefixes.
            for start, end in (offsets if limit is None else offsets[:limit + 2]):
                cuts.update((start, end))
        return sorted(cuts)

    def _fitting_prefix(self, text, budgets):
        tokens = self._tokens(text)
        if all(len(ids) <= budget for ids, budget in zip(tokens, budgets, strict=True)):
            return len(text), tokens
        cuts = self._boundaries(text, limit=max(budgets))
        low, high = 0, len(cuts)
        best = (0, self._tokens(""))
        while low < high:
            middle = (low + high) // 2
            cut = cuts[middle]
            candidate = self._tokens(text[:cut])
            if all(len(ids) <= budget for ids, budget in zip(candidate, budgets, strict=True)):
                best = cut, candidate
                low = middle + 1
            else:
                high = middle
        return best

    def _overlap_start(self, text):
        cuts = self._boundaries(text)
        low, high = 0, len(cuts) - 1
        while low < high:
            middle = (low + high) // 2
            if max(map(len, self._tokens(text[cuts[middle]:]))) > self.overlap:
                low = middle + 1
            else:
                high = middle
        return cuts[low]

    def _context(self, text, budgets, suffix):
        if not suffix:
            length, ids = self._fitting_prefix(text, budgets)
            return length, ids
        ids = self._tokens(text)
        if all(len(tokens) <= budget for tokens, budget in zip(ids, budgets, strict=True)):
            return len(text), ids
        cuts = self._boundaries(text)
        low, high = 0, len(cuts) - 1
        while low < high:
            middle = (low + high) // 2
            candidate = self._tokens(text[cuts[middle]:])
            if any(len(ids) > budget for ids, budget in zip(candidate, budgets, strict=True)):
                low = middle + 1
            else:
                high = middle
        kept = text[cuts[low]:]
        return len(kept), self._tokens(kept)

    def encode(self, row):
        text = row["target_text"]
        start, windows = 0, []
        while start < len(text):
            length, targets = self._fitting_prefix(
                text[start:], [self.max_length - 2] * len(self.tokenizers))
            if length == 0 or any(not ids for ids in targets):
                raise ValueError("target window has no encodable tokens in one of the vocabularies")
            end = start + length
            inputs = [[tok.cls_token_id, *ids, tok.sep_token_id]
                      for tok, ids in zip(self.tokenizers, targets, strict=True)]
            target_ends = tuple(map(len, inputs))
            context_lengths = []
            for key in CONTEXT:
                context = row[key] or ""
                remaining = [self.max_length - len(ids) - 1 for ids in inputs]
                kept = 0
                if context and min(remaining) > 0:
                    kept, encoded = self._context(context, remaining, key == "previous_same_section")
                    if any(encoded):
                        for ids, extra, tok in zip(inputs, encoded, self.tokenizers, strict=True):
                            if extra:
                                ids.extend([*extra, tok.sep_token_id])
                    else:
                        kept = 0
                context_lengths.append(kept)
            windows.append(Window(start, end, tuple(map(tuple, inputs)),
                                  target_ends, tuple(context_lengths)))
            if end == len(text):
                return tuple(windows)
            next_start = start + self._overlap_start(text[start:end])
            if next_start <= start:
                raise ValueError("window overlap does not advance past the start")
            start = next_start
        raise ValueError("empty target")

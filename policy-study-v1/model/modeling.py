"""Shared scoring and the four matched POLICY-STUDY/1.0 objectives."""
import torch
from torch import nn
from torch.nn import functional as F

from contract import ARMS, SCALE


class WorkingModel(nn.Module):
    def __init__(self, encoder, arm):
        super().__init__()
        if arm not in ARMS:
            raise ValueError(f"unknown method: {arm}")
        self.encoder = encoder
        self.arm = arm
        self.classifier = None
        if arm in ("B", "M"):
            self.classifier = nn.Linear(encoder.config.hidden_size, 4)
            nn.init.normal_(self.classifier.weight, std=encoder.config.initializer_range)
            nn.init.zeros_(self.classifier.bias)

    @staticmethod
    def pool(hidden, keep):
        weights = keep.unsqueeze(-1)
        pooled = (hidden.float() * weights).sum(dim=1) / weights.sum(dim=1).clamp_min(1)
        return F.normalize(pooled, p=2, dim=-1)

    def embed(self, inputs, keep=None):
        hidden = self.encoder(**inputs).last_hidden_state
        if keep is None:
            return self.classifier(hidden[:, 0, :]).float()
        return self.pool(hidden, keep)

    def forward(self, inputs, keep=None, anchors=None):
        if self.classifier is not None:
            return self.embed(inputs)
        if anchors is None:
            raise ValueError("sentence-pair models need four definition anchors")
        target_vectors = self.embed(inputs, keep)
        anchor_vectors = self.embed(*anchors)
        return (target_vectors @ anchor_vectors.T).clamp(-1, 1)


def pad(tokenizer, ids, target_ends, device):
    size = max(map(len, ids))
    padded = torch.full((len(ids), size), tokenizer.pad_token_id, dtype=torch.long)
    attention = torch.zeros_like(padded)
    segments = torch.zeros_like(padded)
    for i, (tokens, end) in enumerate(zip(ids, target_ends, strict=True)):
        padded[i, :len(tokens)] = torch.tensor(tokens, dtype=torch.long)
        attention[i, :len(tokens)] = 1
        segments[i, end:len(tokens)] = 1
    keep = attention.bool()
    for special in tokenizer.all_special_ids:
        keep &= padded.ne(special)
    return {name: value.to(device) for name, value in
            dict(input_ids=padded, attention_mask=attention, token_type_ids=segments).items()}, keep.to(device)


def reduce_windows(scores, counts):
    if not counts or min(counts) < 1 or sum(counts) != len(scores):
        raise ValueError("every segment must have at least one window")
    return torch.stack([part.amax(dim=0) for part in torch.split(scores, counts)])


def score_segments(model, tokenizer, rows, vocabulary_index, anchors, device):
    counts = [len(row) for row in rows]
    windows = [w for row in rows for w in row]
    inputs, keep = pad(tokenizer, [w.ids[vocabulary_index] for w in windows],
                       [w.target_ends[vocabulary_index] for w in windows], device)
    return reduce_windows(model(inputs, keep, anchors), counts)


def objective(arm, scores, pairs):
    losses = []
    for dim, (pos, neg) in enumerate(pairs):
        if not pos or not neg:
            continue
        positive = scores[list(pos), dim]
        negative = scores[list(neg), dim]
        if arm == "S-rank":
            differences = SCALE * (negative[:, None] - positive[None, :])
            losses.append(F.softplus(torch.logsumexp(differences.flatten(), dim=0)))
        else:
            logits = torch.cat((positive, negative))
            labels = torch.cat((torch.ones_like(positive), torch.zeros_like(negative)))
            losses.append(F.binary_cross_entropy_with_logits(
                logits * (SCALE if arm == "S-bce" else 1), labels))
    return torch.stack(losses).mean() if losses else None


def working_scores(arm, scores):
    if arm in ("B", "M"):
        return scores.sigmoid()
    return (1 + scores) / 2

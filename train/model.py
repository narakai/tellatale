"""The network, written so that training ends on exactly the integers the 6502 will see.

State h: HIDDEN values of -REACH..REACH. For each input symbol x and each unit i:

    keep[i] = sigmoid(gate_w[i] . h + gate_e[x][i] + gate_c[i]) in thirds: 0, 1/3, 2/3 or 1
    cand[i] = round((cand_w[i] . h + cand_e[x][i] + cand_c[i]) / 16), clamped to the range
    h[i]    = round(keep[i] * h[i] + (1 - keep[i]) * cand[i])
    score   = out_w . h + out_b                          largest score (plus noise) wins

The gist c is what lets him stay on the subject: when a question ends, its last state goes
through one more ternary matrix, once, and the result is added at every letter of the
reply.

    gate_c, cand_c = story + gist_w . h, both clamped to a signed byte

The story is a vector for each of the four cards dealt and for the stage, summed: it is
there while he listens, too, and costs nothing per letter.

No multiplication on the 6502: ternary weights add, subtract or skip, dividing is a few
comparisons, and keep (2 bits), h (3 bits) and cand (3 bits) index a 256-byte table that
holds the new h. The export shifts the state to 0..2*REACH, which adds one constant to
every sum.

Training starts smooth and hardens in two moves: first the activations are rounded, with
the gradient of the smooth version; then the weights are nailed to -1, 0 or 1 a few at a
time, nearest first, while the others keep learning around them.
"""
import torch
from torch import nn

E_SCALE = 16.0                      # embeddings and biases are stored /16
CAND = 1 / 16                       # sum -> state
GATE = 0.14                         # sum -> sigmoid
THIRDS = 3


class Cell(torch.autograd.Function):
    """The update rule, "hard" (0..1) of the way from smooth to rounded.
    The gradient is always that of the smooth version."""

    @staticmethod
    def forward(ctx, a, h, reach, hard):
        g, c = a.chunk(2, 1)
        soft_g, c = torch.sigmoid(g * GATE), c * CAND
        keep, cand = soft_g, c.clamp(-reach, reach)
        if hard:
            keep = torch.lerp(keep, (keep * THIRDS).round() / THIRDS, hard)
            cand = torch.lerp(cand, cand.round(), hard)
        new = torch.lerp(cand, h, keep)
        if hard:
            new = torch.lerp(new, new.round(), hard)
        ctx.save_for_backward(soft_g, c, keep, h - cand)
        ctx.reach = reach
        return new

    @staticmethod
    def backward(ctx, grad):
        s, c, keep, diff = ctx.saved_tensors
        inside = (c.abs() < ctx.reach + 0.5) * 0.95 + 0.05               # saturated units still learn
        kept = grad * keep
        return (torch.cat((grad * diff * s * (1 - s) * GATE, (grad - kept) * inside * CAND), 1),
                kept, None, None)


class OldMan(nn.Module):
    def __init__(self, symbols, cards, hidden=224, reach=3):
        super().__init__()
        self.hidden, self.reach = hidden, reach
        self.hard = 1.0                                     # how rounded the activations are
        w = lambda *s: nn.Parameter(torch.empty(*s).uniform_(-1, 1))
        self.state_w = w(hidden, 2 * hidden)                # columns: gates, then candidates
        self.gist_w = w(hidden, 2 * hidden)
        self.out_w = w(hidden, symbols)
        self.state_e = nn.Parameter(torch.randn(symbols, 2 * hidden) * 0.5)
        self.story_e = nn.Parameter(torch.randn(cards, 2 * hidden) * 0.25)
        self.out_b = nn.Parameter(torch.zeros(symbols))
        self.pair = nn.Parameter(torch.zeros(symbols, symbols, symbols))      # what tends to follow two letters
        self.out_s = nn.Parameter(torch.tensor(-1.5))       # log scale: score -> logit

    def ternary_weights(self):
        return self.state_w, self.gist_w, self.out_w

    def integer(self, e):
        e = e * E_SCALE
        return e + (e.round().clamp(-127, 127) - e).detach()

    def forward(self, xs, keep, talk, story, carry=None):
        """xs: (time, batch) symbols. keep: 0 where a conversation starts afresh.
        talk: 1 on the letters of a reply; the step before the first one makes the gist.
        story: (time, batch, cards) with a 1 for each card he knows."""
        w = torch.cat((self.state_w, self.gist_w), 1)      # one product for both
        table, n = self.integer(self.state_e)[xs], 2 * self.hidden
        if carry is None:
            zero = torch.zeros(xs.shape[1], self.hidden, device=xs.device)
            carry = zero, torch.cat((zero, zero), 1), zero[:, :1], xs[0] * 0
        h, gist, said, last = carry
        known = (story @ self.integer(self.story_e)).clamp(-127, 127)
        hs = []
        for e, k, t, s0 in zip(table.unbind(0), keep.unbind(0), talk.unbind(0), known.unbind(0)):
            # the first letter of a reply: the state is still that of the finished question
            h = h * k
            s, g = (h @ w).split(n, 1)
            gist = t * torch.lerp(g, gist, said)
            h = Cell.apply(s + e + (s0 + gist).clamp(-127, 127), h, self.reach, self.hard)
            said = t
            hs.append(h)
        scores = torch.stack(hs) @ self.out_w + self.integer(self.out_b)
        before = torch.cat((last[None], xs[:-1])) * (keep[..., 0] > 0)
        scores = scores + self.integer(self.pair)[before, xs]
        return scores * self.out_s.exp(), (h, gist, said, xs[-1])

    def ternary_count(self):
        ws = self.ternary_weights()
        total = sum(w.numel() for w in ws)
        return total, sum((w.clamp(-1, 1).round() == 0).sum().item() for w in ws) / total


class Nails:
    """Pins weights to their ternary values, nearest first."""

    def __init__(self, weights):
        self.weights = [(w, torch.zeros_like(w, dtype=torch.bool)) for w in weights]

    @torch.no_grad()
    def drive(self, share):
        for w, done in self.weights:
            gap = (w - w.clamp(-1, 1).round()).abs().masked_fill(done, -1)
            count = min(w.numel(), int(share * w.numel()))
            if count:
                limit = gap.flatten().kthvalue(count).values if w.device.type == "cpu" else \
                    gap.flatten().sort().values[count - 1]
                done |= gap <= limit
        self.hold()

    @torch.no_grad()
    def release(self, share):
        """Pull out a random share of the nails."""
        for w, done in self.weights:
            done.copy_(torch.rand_like(w) >= share)

    @torch.no_grad()
    def hold(self):
        """Undo what the optimiser did to pinned weights."""
        for w, done in self.weights:
            free = w.clamp(-1, 1)
            w.copy_(torch.where(done, free.round(), free))

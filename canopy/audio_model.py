"""Audio species model as plain numpy arrays: Perch 2.0 outputs in, species, bucket and timed events out.

Built by scripts/build_predictor.py; needs numpy only. Two opinions are added together: our own species head on Perch
embeddings (trained on clean clips and real Western Ghats forest recordings) and Perch's own scores for our species.
Perch also knows about 10,000 species outside our list, so a better match there is evidence of an unlisted species.
"""
from __future__ import annotations

import numpy as np

from .heads import energy, l2n


KNOWN_CONFIDENCE = 0.6  # below this the best species is reported as uncertain, not known
BEST_WINDOWS = 6        # a recording is judged on its clearest 30 s, and only on windows nearly as clear as the best
NEARLY = 2.0            # (Perch score units), so one call in a long quiet file is not averaged away
# Chance that a species is audible, from our score and Perch's score. Fitted on 85 overlapping pairs and 275 single clips
# by recordists the model was not trained on. Right for close-up clips; far too generous on whole forest recordings,
# where it needs SURE and only backs up the stricter forest rule in presence().
HEARD, SURE = (0.843, 0.261, -12.40), 0.95


def smooth(S, w: float = 0.5):
    """Mix each window with its neighbours and with the best score anywhere in the recording: birds call repeatedly."""
    prev, nxt = np.vstack([S[:1], S[:-1]]), np.vstack([S[1:], S[-1:]])
    return (1 - w) * S + w / 4 * (prev + nxt) + w / 2 * S.max(0)


def softmax(z):
    p = np.exp(z - z.max(1, keepdims=True))
    return p / p.sum(1, keepdims=True)


def event_features(S, own, T):
    """What decides whether a species calls in a window: (windows, species, 5) for one recording."""
    own = own.astype(np.float32)
    logp = lambda s: np.log(softmax(s / T) + 1e-6)
    return np.stack([logp(smooth(S)), logp(S), smooth(own), np.broadcast_to(own.max(0), S.shape),
                     np.broadcast_to(S.max(0), S.shape)], 2)


class AudioModel:
    def __init__(self, weights: dict):
        self.w = dict(weights)

    @classmethod
    def load(cls, path):
        with np.load(path, allow_pickle=False) as z:
            return cls({k: z[k] for k in z.files})

    def head(self, X):
        return l2n(X) @ self.w["coef"].T + self.w["intercept"]

    def logits(self, X, Z):
        """X: Perch embeddings, Z: Perch's own label scores, both one row per window (or averaged over a clip)."""
        return self.head(X) + float(self.w["blend"]) * Z[:, self.w["perch_idx"]].astype(np.float32)

    def gap(self, Z):
        """How much better Perch's best species outside our list scores than its best species on our list."""
        return Z[:, self.w["perch_out"]].max(1).astype(np.float64) - Z[:, self.w["perch_idx"]].max(1)

    def ood_parts(self, X, k: int = 10, block: int = 2048) -> np.ndarray:
        """3 rows (kNN distance, relative Mahalanobis, energy), higher = less like anything it was trained on."""
        w, Q = self.w, l2n(X).astype(np.float32)
        bank = w["bank"].astype(np.float32)
        knn = np.concatenate([1 + np.partition(-(Q[s:s + block] @ bank.T), k - 1, axis=1)[:, k - 1]
                              for s in range(0, len(Q), block)])
        q = l2n((Q - w["pca_mean"]) @ w["pca"].T)  # same normalisation as heads.RelMahalanobisOOD
        d = q - w["mu0"]
        qP, mP = q @ w["P"], w["mu"] @ w["P"]
        best = ((qP * q).sum(1)[:, None] - 2 * qP @ w["mu"].T + (mP * w["mu"]).sum(1)[None]).min(1)
        return np.stack([knn, best - ((d @ w["P0"]) * d).sum(1), energy(self.head(X))])

    def ood_raw(self, X, Z):
        own = ((self.ood_parts(X) - self.w["ref_mean"][:, None]) / (self.w["ref_std"][:, None] + 1e-9)).mean(0)
        return np.stack([own, self.gap(Z)])

    def ood(self, X, Z):
        return ((self.ood_raw(X, Z) - self.w["ood_mean"][:, None]) / (self.w["ood_std"][:, None] + 1e-9)).mean(0)

    def predict(self, X, Z) -> dict:
        w = self.w
        p = softmax(self.logits(X, Z) / float(w["T"]))
        noise = 1 / (1 + np.exp(-(l2n(X) @ w["noise_coef"] + w["noise_intercept"])))
        ood, conf, top = self.ood(X, Z), p.max(1), p.argmax(1)
        inset = (1 - p) <= w["qhat"]
        n = inset.sum(1)
        bucket = np.select([noise > 0.5, (n == 0) | (ood > w["t_ood"]), conf < KNOWN_CONFIDENCE],
                           ["noise", "possibly_new", "uncertain"], "known")
        return dict(label=w["classes"][top], common=w["common"][top], confidence=conf, probs=p, bucket=bucket,
                    unfamiliarity=ood, noise_score=noise,
                    set=[list(w["classes"][np.flatnonzero(r)]) for r in inset])

    def presence(self, X, Z):
        """Chance that each species is calling in each 5 s window of one recording (fitted on forest recordings)."""
        A = event_features(self.logits(X, Z), Z[:, self.w["perch_idx"]], float(self.w["T"]))
        return 1 / (1 + np.exp(-(A @ self.w["event"][:-1] + self.w["event"][-1])))

    def heard(self, X, Z):
        own = Z[:, self.w["perch_idx"]].astype(np.float32)
        return 1 / (1 + np.exp(-(HEARD[0] * self.logits(X, Z) + HEARD[1] * own + HEARD[2])))

    def recording(self, X, Z, starts) -> tuple[dict, list[dict]]:
        """One row for the whole recording, plus a list of (species, start, end) events."""
        w = self.w
        best = Z[:, np.r_[w["perch_idx"], w["perch_out"]]].max(1).astype(np.float32)
        clear = np.argsort(-best)[:BEST_WINDOWS]
        clear = clear[best[clear] >= best.max() - NEARLY]
        x, z = X[clear].mean(0, keepdims=True), Z[clear].astype(np.float32).mean(0, keepdims=True)
        r = self.predict(x, z)
        top = np.argsort(-r["probs"][0])[:5]
        bucket = str(r["bucket"][0])
        events = []
        forest, heard = self.presence(X, Z), self.heard(X, Z)
        long = len(X) > BEST_WINDOWS
        if long and bucket in ("known", "uncertain"):
            # Whole forest recordings are mostly faint, distant birds, where the clip rules are overconfident: only 24%
            # of "known" answers were right on unseen days. Trust the forest rule first, and ask for more before "known".
            k = forest.max(0).argmax()
            if forest[:, k].max() >= w["event_min"]:
                top, bucket = np.r_[k, top[top != k]][:5], "known"
            elif self.heard(x, z)[0, top[0]] < SURE:
                bucket = "uncertain"
        if bucket != "noise":
            need = np.full(heard.shape[1], np.inf if long else 0.5)
            if bucket == "known":
                need[top[0]] = 0.5
            yes = (forest >= w["event_min"]) | (heard >= need)
            P = np.where(forest >= w["event_min"], np.maximum(forest, heard), heard)
            for k in np.flatnonzero(yes.any(0)):
                on = np.flatnonzero(yes[:, k])
                for run in np.split(on, np.flatnonzero(np.diff(on) > 1) + 1):
                    events.append(dict(start_s=float(starts[run[0]]), end_s=float(starts[run[-1]] + 5),
                                       species=str(w["classes"][k]), common_name=str(w["common"][k]),
                                       confidence=float(P[run, k].max())))
        events.sort(key=lambda e: (e["start_s"], -e["confidence"]))
        named = {}
        for e in events:
            named[e["species"]] = max(named.get(e["species"], 0), e["confidence"])
        if bucket == "known":
            named[str(w["classes"][top[0]])] = 1.0
        conf = r["probs"][0, top[0]]
        if long and bucket == "known":
            conf = max(conf, forest[:, top[0]].max())
        out = w["perch_out"][z[0, w["perch_out"]].argmax()]
        row = dict(bucket=bucket, species=str(w["classes"][top[0]]), common_name=str(w["common"][top[0]]),
                   confidence=float(conf), top5=";".join(w["classes"][top]),
                   top5_confidence=";".join(f"{r['probs'][0, k]:.4f}" for k in top),
                   prediction_set_90=";".join(r["set"][0]), all_species=";".join(sorted(named, key=lambda s: -named[s])),
                   unlisted_guess=str(w["perch_names"][out]) if bucket == "possibly_new" else "",
                   unfamiliarity=float(r["unfamiliarity"][0]), noise_score=float(r["noise_score"][0]))
        return row, events

"""Score the light detectors of docs/light_prereg.md (logistic regression, Gaussian naive Bayes, a small
neural network) with NumPy only, as TreeJSON scores the tree models; runs in the controller's Python 3.8.

    m = LightJSON(path); m.predict_proba(X)   # (n, 2), column 1 = P(attack)
"""
import json

import numpy as np


def prep(X):
    """The light models' input: log1p of the (non-negative) features."""
    return np.log1p(np.maximum(np.asarray(X, np.float64), 0.0))


class LightJSON:
    """kind "lr": sigmoid(b + w . z); "nb": Gaussian naive Bayes on prep(X); "nn": 17-H-1 ReLU network on z.
    z = (prep(X) - mean) / std."""

    def __init__(self, path_or_dict):
        m = path_or_dict if isinstance(path_or_dict, dict) else json.load(open(path_or_dict))
        self.kind = m["kind"]
        self.p = {k: np.asarray(v, np.float64) for k, v in m.items() if k != "kind"}

    def margin(self, X):
        p = self.p
        if self.kind == "nb":
            x = prep(X)
            ll = [p["logprior"][c] - 0.5 * (np.log(2 * np.pi * p["var"][c]).sum()
                                            + (((x - p["mean"][c]) ** 2) / p["var"][c]).sum(1)) for c in (0, 1)]
            return ll[1] - ll[0]
        z = (prep(X) - p["mu"]) / p["sd"]
        if self.kind == "lr":
            return p["b"] + z @ p["w"]
        h = np.maximum(z @ p["W1"] + p["b1"], 0.0)
        return (h @ p["W2"])[:, 0] + p["b2"][0]

    def predict_proba(self, X):
        if len(X) == 0:
            return np.zeros((0, 2))
        q = 1.0 / (1.0 + np.exp(-np.clip(self.margin(X), -500, 500)))
        return np.column_stack([1 - q, q])

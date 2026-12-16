"""Normalized social regularization plus explicit training-only cold-user propagation."""
import numpy as np
from .recommend import SocialMF, ItemKNN


class SocialImproved(SocialMF):
    def fit(self, R, W):
        W = np.asarray(W, dtype=float).copy()
        np.fill_diagonal(W, 0)
        degree = W.sum(axis=1)
        scale = 1 / np.sqrt(np.maximum(degree, 1e-9))
        normalized = W * scale[:, None] * scale[None, :]
        super().fit(R, normalized)
        self.friend_ = W / np.maximum(W.sum(axis=1, keepdims=True), 1e-9)
        self.knn_ = ItemKNN(topk=30).fit(R)
        self.count_ = (R > 0).sum(axis=1)
        return self

    def score(self, R):
        mf = super().score(R)
        knn = self.knn_.score(R)
        friend = self.friend_ @ R
        pop = R.sum(axis=0)[None, :].repeat(len(R), axis=0)
        def norm(x):
            return (x - x.min(axis=1, keepdims=True)) / np.maximum(np.ptp(x, axis=1, keepdims=True), 1e-9)
        warm = .5 * norm(knn) + .3 * norm(mf) + .2 * norm(friend)
        cold = .6 * norm(friend) + .4 * norm(pop)
        return np.where((self.count_ < 3)[:, None], cold, warm)

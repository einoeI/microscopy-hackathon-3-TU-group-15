"""#79. Spatial groups of the visible mask and local support on fresh probes."""

import numpy as np
from scipy import ndimage
from scipy.cluster.hierarchy import cut_tree, linkage
from scipy.sparse import csr_array
from scipy.sparse.csgraph import connected_components

from examples import nearprobe_masks, regionweight

LIMIT = 8
LENGTHS = (48, 16)


def components(mask):
    """Connect gap pixels at strictly less than 8 px, including transitive links."""
    # The 8-neighbour components of a two-pixel square dilation link precisely
    # the pairs with max(|dy|, |dx|) <= 5. All are closer than 8, even diagonally.
    labels, count = nearprobe_masks.labels(
        ndimage.maximum_filter(mask, size=5, mode="constant")
    )
    labels[~mask] = 0
    if count <= 1:
        return labels, count

    # Only offsets of 6 or 7 along one axis remain. Keep image edges disjoint.
    edges = []
    for grid in (labels, labels.T):
        for dy, radius in ((6, 5), (7, 3)):
            for dx in range(-radius, radius + 1):
                if abs(dx) >= grid.shape[1]:
                    continue
                a = grid[:-dy, max(-dx, 0) : grid.shape[1] - max(dx, 0)]
                b = grid[dy:, max(dx, 0) : grid.shape[1] - max(-dx, 0)]
                pair = (a != 0) & (b != 0) & (a != b)
                if pair.any():
                    edges.append((a[pair], b[pair]))
    if not edges:
        return labels, count
    left, right = np.concatenate(edges, axis=1) - 1
    graph = csr_array(
        (np.ones(len(left), dtype=bool), (left, right)), shape=(count, count)
    )
    count, group = connected_components(graph, directed=False)
    labels[mask] = group[labels[mask] - 1] + 1
    return labels, count


def groups(x):
    """One integer per missing pixel. Never split a component or scan end."""
    if x.mask_kind == "cutoff":
        return x.mask.astype(np.int32), int(x.mask.any())
    labels, count = components(x.mask)
    if count > LIMIT:
        centres = ndimage.center_of_mass(x.mask, labels, np.arange(1, count + 1))
        tree = linkage(centres, method="average")
        group = cut_tree(tree, n_clusters=LIMIT).ravel()
        labels[x.mask] = group[labels[x.mask] - 1] + 1
        count = LIMIT
    return labels, count


def bands(x, pixels):
    return regionweight.membership(x.mask_kind, 3, regionweight.depth(x, pixels))


def proximity(labels, j, children):
    """Distance to the whole spatial group on the parent, never on a child."""
    distance = ndimage.distance_transform_edt(labels != j)
    return [distance[inner] for inner, _ in children]


def local_mass(distances, memberships, length):
    """Equal votes for supported probes as in #76/#77. Rows are depth bands."""
    masses = []
    for d, pi in zip(distances, memberships, strict=True):
        w = pi * np.exp(-d / length)
        totals = w.sum(axis=1, keepdims=True)
        np.divide(w, totals, out=w, where=totals > 0)
        masses.append(w)
    return masses


def effective(masses):
    """Kish counts per row after unit-mass normalization of each probe."""
    total = sum(w.sum(axis=1) for w in masses)
    squares = sum((w * w).sum(axis=1) for w in masses)
    return np.divide(total**2, squares, out=np.zeros_like(total), where=squares > 0)

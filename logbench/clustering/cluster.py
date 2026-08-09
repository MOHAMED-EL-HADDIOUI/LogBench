"""Clustering engine — KMeans, HDBSCAN, Agglomerative with UMAP."""

from __future__ import annotations

import logging

import numpy as np
from sklearn.cluster import AgglomerativeClustering, KMeans
from sklearn.metrics import silhouette_score

from logbench.config import ClusterConfig
from logbench.models import Cluster, Trace, EdgeCaseType

logger = logging.getLogger(__name__)

# Cluster label emitted by HDBSCAN for noise / non-assigned points.
NOISE_LABEL = -1


def _normalize_rows(X: np.ndarray) -> np.ndarray:
    """L2-normalize rows to unit length for cosine affinity.

    Used before KMeans / HDBSCAN so that euclidean distance on the
    normalized vectors is equivalent to cosine similarity (which is the
    intended semantic distance for text embeddings). Handles zero rows.
    """
    norms = np.linalg.norm(X, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    return X / norms


class ClusteringEngine:
    """Cluster trace embeddings using configurable algorithms."""

    def __init__(self, config: ClusterConfig) -> None:
        self.config = config

    def cluster(
        self,
        traces: list[Trace],
        embeddings: list[list[float]],
    ) -> list[Cluster]:
        """Cluster traces by their embeddings."""
        if len(traces) < 2:
            return [
                Cluster(
                    cluster_id=0,
                    trace_ids=[t.trace_id for t in traces],
                    size=len(traces),
                    centroid=embeddings[0] if embeddings else [],
                    representative_samples=[t.user_query[:200] for t in traces[:5]],
                )
            ]

        X = np.array(embeddings, dtype=np.float32)
        X = _normalize_rows(X)  # cosine affinity needs unit-norm inputs

        # Optional UMAP dimensionality reduction
        if self.config.use_umap and X.shape[1] > self.config.umap_n_components:
            X = self._reduce_umap(X)

        # Run clustering
        labels = self._run_clustering(X)

        # Build Cluster objects
        clusters = self._build_clusters(traces, embeddings, labels)

        logger.info(
            "Created %d clusters from %d traces (algorithm=%s)",
            len(clusters),
            len(traces),
            self.config.algorithm,
        )
        return clusters

    def _reduce_umap(self, X: np.ndarray) -> np.ndarray:
        """Apply UMAP dimensionality reduction (seeded for reproducibility)."""
        try:
            import umap

            reducer = umap.UMAP(
                n_neighbors=min(self.config.umap_n_neighbors, len(X) - 1),
                n_components=self.config.umap_n_components,
                metric="cosine",
                random_state=self.config.random_state,
            )
            return reducer.fit_transform(X)
        except ImportError:
            logger.warning("UMAP not installed, skipping dimensionality reduction")
            return X

    def _run_clustering(self, X: np.ndarray) -> np.ndarray:
        """Run the configured clustering algorithm."""
        if self.config.algorithm == "kmeans":
            return self._kmeans(X)
        elif self.config.algorithm == "hdbscan":
            return self._hdbscan(X)
        elif self.config.algorithm == "agglomerative":
            return self._agglomerative(X)
        else:
            raise ValueError(f"Unknown algorithm: {self.config.algorithm}")

    def _kmeans(self, X: np.ndarray) -> np.ndarray:
        """KMeans clustering."""
        n_clusters = self.config.n_clusters
        if n_clusters is None:
            # Estimate k using silhouette score
            best_k = min(10, len(X) // 5)
            best_score = -1
            for k in range(max(2, best_k - 5), best_k + 5):
                if k >= len(X):
                    break
                km = KMeans(n_clusters=k, random_state=42, n_init=10)
                labels = km.fit_predict(X)
                score = silhouette_score(X, labels)
                if score > best_score:
                    best_score = score
                    best_k = k
            n_clusters = best_k

        km = KMeans(n_clusters=n_clusters, random_state=42, n_init=10)
        return km.fit_predict(X)

    def _hdbscan(self, X: np.ndarray) -> np.ndarray:
        """HDBSCAN clustering (cosine — matches the UMAP reduction space)."""
        try:
            import hdbscan

            clusterer = hdbscan.HDBSCAN(
                min_cluster_size=min(self.config.min_cluster_size, len(X)),
                min_samples=self.config.min_samples,
                metric="cosine",
                cluster_selection_method="eom",
            )
            return clusterer.fit_predict(X)
        except ImportError:
            logger.warning("HDBSCAN not installed, falling back to KMeans")
            return self._kmeans(X)

    def _agglomerative(self, X: np.ndarray) -> np.ndarray:
        """Agglomerative clustering."""
        n_clusters = self.config.n_clusters or min(10, len(X) // 5)
        n_clusters = max(2, min(n_clusters, len(X)))
        model = AgglomerativeClustering(n_clusters=n_clusters)
        return model.fit_predict(X)

    def _build_clusters(
        self,
        traces: list[Trace],
        embeddings: list[list[float]],
        labels: np.ndarray,
    ) -> list[Cluster]:
        """Build Cluster objects from labels, excluding noise (NOISE_LABEL).

        HDBSCAN emits -1 for points it cannot assign. Previously those points
        became a spurious "cluster" of everything-else that polluted reports.
        """
        cluster_map: dict[int, list[int]] = {}
        noise_indices: list[int] = []
        for i, label in enumerate(labels):
            label_int = int(label)
            if label_int == NOISE_LABEL:
                noise_indices.append(i)
                continue
            cluster_map.setdefault(label_int, []).append(i)

        if noise_indices:
            logger.info(
                "Excluded %d unassigned (noise) traces from clustering output",
                len(noise_indices),
            )

        clusters = []
        for cid, indices in sorted(cluster_map.items()):
            cluster_traces = [traces[i] for i in indices]
            cluster_embeddings = [embeddings[i] for i in indices]

            # Compute centroid
            centroid = np.mean(cluster_embeddings, axis=0).tolist()

            # Representative samples (first 5)
            representative = [t.user_query[:200] for t in cluster_traces[:5]]

            cluster = Cluster(
                cluster_id=cid,
                trace_ids=[t.trace_id for t in cluster_traces],
                centroid=centroid,
                size=len(indices),
                representative_samples=representative,
                is_edge_case=bool(cid == NOISE_LABEL),  # safety net (unused today)
            )
            clusters.append(cluster)

        return clusters

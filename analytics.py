"""Site-graph modelling and simplified PageRank calculation.

Provides :class:`SiteGraph` for building a directed graph of crawled
pages, and :func:`calculate_pagerank` to rank pages by importance.
"""

from typing import Dict, List, Tuple, Optional


class SiteGraph:
    """Directed graph representing the site's inter-page link structure.

    Nodes are page URLs; edges represent hyperlinks between pages.
    """

    def __init__(self) -> None:
        self.graph: Dict[str, List[str]] = {}

    def from_dict(self, graph: Dict[str, List[str]]) -> Dict[str, List[str]]:
        """Populate the graph from an existing adjacency dictionary."""
        self.graph = {key: list(value) for key, value in graph.items()}
        return self.graph

    def build(self, pages: List) -> Dict[str, List[str]]:
        """Build the graph from a list of :class:`WebPage` objects."""
        for page in pages:
            self.graph[page.url] = list(page.links)
        return self.graph

    def to_dict(self) -> Dict[str, List[str]]:
        """Return the raw adjacency dictionary."""
        return self.graph

    def nodes(self) -> List[str]:
        """Return all node (URL) names in the graph."""
        return list(self.graph.keys())

    def edges(self) -> List[Tuple[str, str]]:
        """Return all edges as ``(source, target)`` tuples."""
        result: List[Tuple[str, str]] = []
        for source, targets in self.graph.items():
            for target in targets:
                result.append((source, target))
        return result


def calculate_pagerank(
    graph: Dict[str, List[str]],
    damping: float = 0.85,
    iterations: int = 10,
) -> List[Tuple[str, float]]:
    """Run a simplified PageRank algorithm over *graph*.

    Parameters
        graph: Adjacency list mapping node -> [outgoing neighbours].
        damping: Probability a random surfer clicks a link (0 < *d* < 1).
        iterations: Number of power-iteration rounds (default 10).

    Returns
        ``[(url, score), …]`` sorted descending by score.

    Raises
        ValueError if *damping* is not in the open interval (0, 1).
    """
    if not 0 < damping < 1:
        raise ValueError(f"damping must be between 0 and 1; got {damping}")

    nodes: List[str] = list(graph.keys())
    node_count: int = len(nodes)

    if node_count == 0:
        return []

    node_set: set = set(nodes)
    score: Dict[str, float] = {node: 1.0 / node_count for node in nodes}

    for _ in range(iterations):
        new_score: Dict[str, float] = {
            node: (1.0 - damping) / node_count for node in nodes
        }
        dangling_score: float = 0.0

        for node in nodes:
            out_links: List[str] = [
                target for target in graph[node] if target in node_set
            ]
            if not out_links:
                dangling_score += score[node]
            else:
                share: float = damping * score[node] / len(out_links)
                for target in out_links:
                    new_score[target] += share

        if dangling_score > 0.0:
            redistribution: float = damping * dangling_score / node_count
            for node in nodes:
                new_score[node] += redistribution

        score = new_score

    ranked: List[Tuple[str, float]] = sorted(
        score.items(), key=lambda item: item[1], reverse=True
    )
    return ranked

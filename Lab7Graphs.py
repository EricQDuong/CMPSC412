"""
CMPSC 412 - Lab 7: Graph Basics
Exercise 1 - A Graph class built on an adjacency-list dictionary.

The graph is stored as   {vertex: [list of neighbouring vertices]}
The test graphs are undirected, so an edge u-v appears in BOTH
u's list and v's list.
"""


class Graph:

    def __init__(self, graph_dict=None):
        # start with an empty graph if no dictionary is given
        if graph_dict is None:
            graph_dict = {}
        self.graph_dict = graph_dict

    def vertices(self):
        return list(self.graph_dict.keys())

    # ------------------------------------------------------------------
    # 1. List of all edges
    # ------------------------------------------------------------------
    @staticmethod
    def generate_edges(graph):
        edges = []
        for vertex in graph:
            for neighbour in graph[vertex]:
                # an undirected edge u-v is stored twice (in u's list and
                # in v's list), so only keep the first copy we see
                if (vertex, neighbour) not in edges and (neighbour, vertex) not in edges:
                    edges.append((vertex, neighbour))
        return edges

    # ------------------------------------------------------------------
    # 2. Isolated nodes (vertices with no edges at all)
    # ------------------------------------------------------------------
    @staticmethod
    def find_isolated_nodes(graph):
        isolated = []
        for vertex in graph:
            if not graph[vertex]:          # empty neighbour list
                isolated.append(vertex)
        return isolated

    # ------------------------------------------------------------------
    # 3. Find ONE path from start_vertex to end_vertex
    # ------------------------------------------------------------------
    def find_path(self, start_vertex, end_vertex, path=None):
        if path is None:
            path = []
        graph = self.graph_dict
        path = path + [start_vertex]       # add the current vertex to the path
        if start_vertex == end_vertex:     # reached the goal
            return path
        if start_vertex not in graph:
            return None
        for vertex in graph[start_vertex]:
            if vertex not in path:         # never revisit a vertex (no cycles)
                extended_path = self.find_path(vertex, end_vertex, path)
                if extended_path:          # first path that works is returned
                    return extended_path
        return None                        # no path exists

    # ------------------------------------------------------------------
    # 4. Find ALL simple paths from start_vertex to end_vertex
    # ------------------------------------------------------------------
    def find_all_paths(self, start_vertex, end_vertex, path=[]):
        graph = self.graph_dict
        # "path + [...]" builds a NEW list, so the default [] is never changed
        path = path + [start_vertex]
        if start_vertex == end_vertex:     # one complete path found
            return [path]
        if start_vertex not in graph:
            return []
        paths = []
        for vertex in graph[start_vertex]:
            if vertex not in path:
                # every path from this neighbour to the end is also a
                # path from start_vertex to the end
                extended_paths = self.find_all_paths(vertex, end_vertex, path)
                for p in extended_paths:
                    paths.append(p)
        return paths

    # ------------------------------------------------------------------
    # 5. Is the graph connected?
    # ------------------------------------------------------------------
    def is_connected(self, vertices_encountered=None, start_vertex=None):
        if vertices_encountered is None:
            vertices_encountered = set()
        graph = self.graph_dict
        vertices = list(graph.keys())
        if not vertices:                   # an empty graph counts as connected
            return True
        if start_vertex is None:           # begin at the first vertex
            start_vertex = vertices[0]
        vertices_encountered.add(start_vertex)
        if len(vertices_encountered) != len(vertices):
            for vertex in graph[start_vertex]:
                if vertex not in vertices_encountered:
                    if self.is_connected(vertices_encountered, vertex):
                        return True
        else:
            return True                    # every vertex has been reached
        return False


# ======================================================================
# Test examples
# ======================================================================
def run_tests(name, graph_dict, path_queries):
    g = Graph(graph_dict)
    print("=" * 62)
    print(name)
    print("=" * 62)
    print("Graph:", graph_dict)
    print("Vertices:", g.vertices())
    print()
    print("1. generate_edges:     ", Graph.generate_edges(graph_dict))
    print("2. find_isolated_nodes:", Graph.find_isolated_nodes(graph_dict))
    for start, end in path_queries:
        print(f"3. find_path({start!r}, {end!r}):     ", g.find_path(start, end))
    for start, end in path_queries:
        all_paths = g.find_all_paths(start, end)
        print(f"4. find_all_paths({start!r}, {end!r}): {len(all_paths)} path(s)")
        for p in all_paths:
            print("      ", p)
    print("5. is_connected:       ", g.is_connected())
    print()


if __name__ == "__main__":
    # Test 1: one vertex (F) has no edges -> isolated, graph NOT connected
    graph1 = {
        "A": ["B", "C"],
        "B": ["A", "D"],
        "C": ["A", "D"],
        "D": ["B", "C", "E"],
        "E": ["D"],
        "F": [],
    }

    # Test 2: every vertex can reach every other -> connected, many paths
    graph2 = {
        1: [2, 3, 4],
        2: [1, 3],
        3: [1, 2, 4, 5],
        4: [1, 3, 5],
        5: [3, 4],
    }

    # Test 3: two separate pieces plus two isolated vertices -> no path P..U
    graph3 = {
        "P": ["Q"],
        "Q": ["P", "R"],
        "R": ["Q"],
        "S": [],
        "T": ["U"],
        "U": ["T"],
        "V": [],
    }

    run_tests("Test 1", graph1, [("A", "E"), ("A", "F")])
    run_tests("Test 2", graph2, [(1, 5)])
    run_tests("Test 3", graph3, [("P", "R"), ("P", "U")])
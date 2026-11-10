"""
CMPSC 412 - Lab 7: Graph Basics

Exercise 1 - A Graph class with the functions from graph_ds
             (generate_edges, find_isolated_nodes, find_path,
              find_all_paths, is_connected). Every function takes
             the graph as a parameter, and each one is tested on
             graph, graph1 and graph2.
Exercise 3 - A directed, weighted graph built from the edge list,
             then BFS, DFS and Dijkstra's algorithm.
(Exercise 2 was drawn by hand.)

Run:  python lab7_graph.py
"""
import heapq
from collections import deque


# ######################################################################
#                              EXERCISE 1
# ######################################################################
# A graph is stored as a dictionary:  {vertex: [list of neighbours]}
# These are the three graphs from the graph_ds starter file.

graph = {"a": ["b", "c"],
         "b": ["c", "d"],
         "c": ["d"],
         "d": ["c"],
         "e": ["f"],
         "f": []
         }

graph1 = {"a": ["d", "f"],
          "b": ["c"],
          "c": ["b", "c", "d", "e"],
          "d": ["a", "c"],
          "e": ["c"],
          "f": ["a"]
          }

graph2 = {"a": ["d", "f"],
          "b": ["c", "b"],
          "c": ["b", "c", "d", "e"],
          "d": ["a", "c"],
          "e": ["c"],
          "f": ["a"]
          }


class Graph:
    """Graph data structure functions.

    In the starter file, find_path, find_all_paths and is_connected used
    the global variable `graph`, so they only worked on that one graph.
    Here EVERY function takes the graph as its first parameter, so the
    same function can be used on graph, graph1, graph2 or any other graph.
    They are static methods because the graph is passed in each time.
    """

    # ------------------------------------------------------------------
    # 1. Generate the list of all edges
    # ------------------------------------------------------------------
    @staticmethod
    def generate_edges(graph):
        edges = []
        for node in graph:
            for neighbour in graph[node]:
                edges.append((node, neighbour))   # one edge: node -> neighbour
        return edges

    # ------------------------------------------------------------------
    # 2. Isolated nodes (vertices with no neighbours)
    # ------------------------------------------------------------------
    @staticmethod
    def find_isolated_nodes(graph):
        """ returns a list of isolated nodes. """
        isolated = []
        for node in graph:
            if not graph[node]:                   # empty neighbour list
                isolated.append(node)             # append keeps the whole name
        return isolated

    # ------------------------------------------------------------------
    # 3. Find a path from start_vertex to end_vertex
    # ------------------------------------------------------------------
    @staticmethod
    def find_path(graph, start_vertex, end_vertex, path=None):
        """ find a path from start_vertex to end_vertex in graph """
        if path is None:
            path = []
        path = path + [start_vertex]              # add the current vertex
        if start_vertex == end_vertex:            # reached the goal
            return path
        if start_vertex not in graph:
            return None
        for vertex in graph[start_vertex]:
            if vertex not in path:                # never revisit a vertex
                extended_path = Graph.find_path(graph, vertex, end_vertex, path)
                if extended_path:                 # first path that works
                    return extended_path
        return None                               # dead end -> backtrack

    # ------------------------------------------------------------------
    # 4. Find ALL the paths from start_vertex to end_vertex
    # ------------------------------------------------------------------
    @staticmethod
    def find_all_paths(graph, start_vertex, end_vertex, path=[]):
        """ find all paths from start_vertex to end_vertex in graph """
        # "path + [...]" builds a NEW list, so the default [] is never changed
        path = path + [start_vertex]
        if start_vertex == end_vertex:            # one complete path found
            return [path]
        if start_vertex not in graph:
            return []
        paths = []
        for vertex in graph[start_vertex]:
            if vertex not in path:
                # every path from this neighbour to the end vertex is also
                # a path from start_vertex to the end vertex
                extended_paths = Graph.find_all_paths(graph, vertex, end_vertex, path)
                for p in extended_paths:
                    paths.append(p)
        return paths

    # ------------------------------------------------------------------
    # 5. Check if the graph is connected
    # ------------------------------------------------------------------
    @staticmethod
    def is_connected(graph, vertices_encountered=None, start_vertex=None):
        """ determines if the graph is connected """
        if vertices_encountered is None:
            vertices_encountered = set()
        vertices = list(graph.keys())
        if not vertices:                          # an empty graph counts as connected
            return True
        if start_vertex is None:                  # choose a starting vertex
            start_vertex = vertices[0]
        vertices_encountered.add(start_vertex)
        if len(vertices_encountered) != len(vertices):
            for vertex in graph[start_vertex]:
                if vertex not in vertices_encountered:
                    if Graph.is_connected(graph, vertices_encountered, vertex):
                        return True
        else:
            return True                           # every vertex was reached
        return False


# ======================================================================
# Test examples
# ======================================================================
def run_tests(name, g, path_queries):
    print("=" * 62)
    print(name)
    print("=" * 62)
    print("Graph:")
    for vertex in g:
        print(f"   {vertex}: {g[vertex]}")
    print()
    edges = Graph.generate_edges(g)
    print(f"1. generate_edges: {len(edges)} edge(s)")
    for i in range(0, len(edges), 6):             # 6 edges per line
        print("      ", ", ".join(str(e) for e in edges[i:i + 6]))
    print("2. find_isolated_nodes:", Graph.find_isolated_nodes(g))
    for start, end in path_queries:
        print(f"3. find_path({start!r}, {end!r}):     ", Graph.find_path(g, start, end))
    for start, end in path_queries:
        all_paths = Graph.find_all_paths(g, start, end)
        print(f"4. find_all_paths({start!r}, {end!r}): {len(all_paths)} path(s)")
        for p in all_paths:
            print("      ", p)
    print("5. is_connected:       ", Graph.is_connected(g))
    print()


def exercise1():
    run_tests("Test 1: graph", graph, [("a", "d"), ("a", "f")])
    run_tests("Test 2: graph1", graph1, [("a", "e"), ("b", "f")])
    run_tests("Test 3: graph2", graph2, [("b", "f"), ("f", "e")])


# ######################################################################
#                              EXERCISE 3
# ######################################################################
# The edge table has "from" and "to" columns, so each row is a DIRECTED
# edge with a cost (weight). The graph is stored as
#     {vertex: {neighbour: cost, ...}, ...}

# (from, to, cost) - copied from the edge table
EDGES = [
    (1, 2, 10),
    (1, 3, 15),
    (1, 6, 5),
    (2, 3, 7),
    (3, 4, 7),
    (3, 6, 10),
    (4, 5, 7),
    (6, 4, 5),
    (5, 6, 13),
]


def build_graph(edges):
    """Make an adjacency list {vertex: {neighbour: cost}} from (u, v, cost) rows."""
    graph = {}
    for u, v, cost in edges:
        graph.setdefault(u, {})
        graph.setdefault(v, {})        # make sure vertices with no out-edges exist
        graph[u][v] = cost
    return graph


# ----------------------------------------------------------------------
# 1. Breadth First Search (weights ignored)
# ----------------------------------------------------------------------
def bfs(graph, start, show_steps=False):
    visited = {start}
    order = []
    queue = deque([start])             # FIFO queue
    while queue:
        vertex = queue.popleft()       # take the OLDEST vertex in the queue
        order.append(vertex)
        for neighbour in graph[vertex]:
            if neighbour not in visited:
                visited.add(neighbour)     # mark when it is put in the queue
                queue.append(neighbour)
        if show_steps:
            print(f"   visit {vertex}  ->  queue now {list(queue)}")
    return order


# ----------------------------------------------------------------------
# 2. Depth First Search (recursive, weights ignored)
# ----------------------------------------------------------------------
def dfs(graph, start, visited=None, show_steps=False, depth=0):
    if visited is None:
        visited = []
    visited.append(start)
    if show_steps:
        print("   " + "    " * depth + f"visit {start}")
    for neighbour in graph[start]:
        if neighbour not in visited:
            # go as DEEP as possible before trying the next neighbour
            dfs(graph, neighbour, visited, show_steps, depth + 1)
    return visited


# ----------------------------------------------------------------------
# 3. Dijkstra's shortest-path algorithm (uses the weights)
# ----------------------------------------------------------------------
def dijkstra(graph, source, show_steps=False):
    dist = {v: float("inf") for v in graph}    # best known distance
    prev = {v: None for v in graph}            # previous vertex on that path
    dist[source] = 0
    pq = [(0, source)]                         # min-heap of (distance, vertex)
    done = set()

    while pq:
        d, u = heapq.heappop(pq)               # closest vertex not finished yet
        if u in done:
            continue                           # old, out-of-date heap entry
        done.add(u)
        if show_steps:
            print(f"   pick {u} (distance {d})")
        for v, cost in graph[u].items():
            if v not in done and d + cost < dist[v]:   # "relax" edge u->v
                if show_steps:
                    old = "inf" if dist[v] == float("inf") else dist[v]
                    print(f"      update {v}: {old} -> {d + cost}  (via {u})")
                dist[v] = d + cost
                prev[v] = u
                heapq.heappush(pq, (dist[v], v))
    return dist, prev


def get_path(prev, target):
    """Walk the prev links backwards from target to rebuild the path."""
    path = []
    while target is not None:
        path.append(target)
        target = prev[target]
    return path[::-1]


def print_dijkstra_table(graph, source, dist, prev):
    print(f"   {'vertex':<8}{'distance':<10}path")
    for v in sorted(graph):
        if dist[v] == float("inf"):
            print(f"   {str(v):<8}{'inf':<10}unreachable from {source}")
        else:
            path = " -> ".join(str(x) for x in get_path(prev, v))
            print(f"   {str(v):<8}{dist[v]:<10}{path}")


def draw_graph(graph, filename):
    """Draw the Exercise 3 graph (optional - needs: pip install networkx matplotlib)."""
    try:
        import matplotlib.pyplot as plt
        import networkx as nx
    except ImportError:
        print("\n(networkx/matplotlib not installed - skipping the drawing)")
        return

    G = nx.DiGraph()
    for u in graph:
        for v, cost in graph[u].items():
            G.add_edge(u, v, weight=cost)
    pos = {1: (0, 0), 2: (1.2, 1.2), 3: (2.4, 0), 6: (1.2, -1.2),
           4: (3.6, -1.2), 5: (2.4, -2.4)}
    node_size = 1300
    plt.figure(figsize=(7, 6))
    nx.draw_networkx_nodes(G, pos, node_size=node_size, node_color="#d9ead3",
                           edgecolors="#274e13", linewidths=2)
    nx.draw_networkx_labels(G, pos, font_size=16, font_weight="bold")
    nx.draw_networkx_edges(G, pos, node_size=node_size, arrowstyle="-|>",
                           arrowsize=22, width=1.6, edge_color="#444444")
    nx.draw_networkx_edge_labels(G, pos,
                                 edge_labels=nx.get_edge_attributes(G, "weight"),
                                 font_size=12, font_color="#b30000",
                                 bbox=dict(boxstyle="round,pad=0.15",
                                           fc="white", ec="none"))
    plt.title("Exercise 3 - Directed weighted graph from the edge list", fontsize=13)
    plt.axis("off")
    plt.tight_layout()
    plt.savefig(filename, dpi=150)
    plt.show()


def exercise3():
    graph = build_graph(EDGES)

    print("Exercise 3 graph (vertex: {neighbour: cost}):")
    for vertex in sorted(graph):
        print(f"   {vertex}: {graph[vertex]}")

    # --- BFS -----------------------------------------------------------
    print("\n1) BFS from vertex 1 (weights ignored)")
    order = bfs(graph, 1, show_steps=True)
    print("   BFS order:", order)

    # --- DFS -----------------------------------------------------------
    print("\n2) DFS from vertex 1 (weights ignored)")
    order = dfs(graph, 1, show_steps=True)
    print("   DFS order:", order)

    # --- Dijkstra --------------------------------------------------------
    print("\n3) Dijkstra from vertex 1")
    dist, prev = dijkstra(graph, 1, show_steps=True)
    print()
    print_dijkstra_table(graph, 1, dist, prev)

    # --- Extra test examples ----------------------------------------------
    print("\n" + "=" * 60)
    print("Extra test 1: same graph, starting from vertex 3")
    print("=" * 60)
    print("   BFS order:", bfs(graph, 3))
    print("   DFS order:", dfs(graph, 3))
    dist, prev = dijkstra(graph, 3)
    print_dijkstra_table(graph, 3, dist, prev)

    print("\n" + "=" * 60)
    print("Extra test 2: Exercise 2 graph (adjacency matrix), from A")
    print("=" * 60)
    # the Exercise 2 graph, read from its adjacency matrix (row = from, column = to)
    graph2 = {
        "A": {"B": 7, "C": 5, "F": 1},
        "B": {"A": 2, "D": 7, "E": 3},
        "C": {"B": 2, "F": 8},
        "D": {"A": 1, "E": 2, "F": 4},
        "E": {"A": 6, "D": 5},
        "F": {"B": 1, "E": 8},
    }
    print("   BFS order:", bfs(graph2, "A"))
    print("   DFS order:", dfs(graph2, "A"))
    dist, prev = dijkstra(graph2, "A")
    print_dijkstra_table(graph2, "A", dist, prev)

    draw_graph(graph, "ex3_graph.png")


if __name__ == "__main__":
    print("#" * 62)
    print("#  EXERCISE 1 - Graph class functions")
    print("#" * 62)
    exercise1()

    print("#" * 62)
    print("#  EXERCISE 3 - BFS, DFS and Dijkstra")
    print("#" * 62)
    exercise3()
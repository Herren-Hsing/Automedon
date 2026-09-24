from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple
from enum import Enum

class ExecutionStatus(Enum):
    SUCCESS = "success"
    FAILURE = "failure"

@dataclass
class PageNode:
    """Page node"""
    id: str
    summary: str
    url: str
    is_dead: bool = False

@dataclass
class ActionEdge:
    """Action edge"""
    action: str
    status: ExecutionStatus
    target_id: str

class ExecutionDAG:
    """Execution history DAG - simplified version"""
    
    def __init__(self, root_summary: str = None, root_url: str = None):
        self.nodes: Dict[str, PageNode] = {}
        self.edges: Dict[str, List[ActionEdge]] = {}
        self._node_counter = 0
        self.root_id: Optional[str] = None
        if root_summary is not None and root_url is not None:
            self.root_id = self.add_node(root_summary, root_url)
        self._edge_history: List[Tuple[str, ActionEdge]] = []  # Use a list to record the full edge addition history
    
    def is_empty(self) -> bool:
        """
        Check if the DAG is empty (no root node).

        Returns:
            bool: True if the DAG is empty, False otherwise.
        """
        return self.root_id is None
   
    def set_root(self, summary: str, url: str = "") -> str:
        """
        Set the root node (used after empty initialization to set the root).

        Args:
            summary: Page summary
            url: Page URL

        Returns:
            str: Root node ID

        Raises:
            ValueError: If the root node already exists
        """
        if self.root_id is not None:
            raise ValueError(f"Root node already exists with ID: {self.root_id}")
        
        self.root_id = self.add_node(summary, url)
        return self.root_id
    def get_print2_no_status(self, show_dead: bool = True) -> str:
        """
        Get compact format string (without showing edge success/failure status).
        Suitable for graphs with cycles; only shows nodes and actions.

        Args:
            show_dead: Whether to annotate dead nodes.

        Returns:
            str: Formatted string without edge status information.
        """
        return self._format_compact2_no_status(show_dead)

    def _format_compact2_no_status(self, show_dead: bool) -> str:
        """Generate compact format string (no-status version)."""
        if not self.edges or all(len(edges) == 0 for edges in self.edges.values()):
            return "Empty DAG"
        
        lines = []
        
        for node_id, edges in self.edges.items():
            if not edges:  # Skip nodes with no outgoing edges
                continue
                
            node = self.nodes[node_id]
            dead_mark = "†" if (show_dead and node.is_dead) else ""
            
            for edge in edges:
                target = self.nodes[edge.target_id]
                target_dead_mark = "†" if (show_dead and target.is_dead) else ""
                
                lines.append(
                    f"{node.id}{dead_mark}[URL: {node.url}] "
                    f"-{edge.action}-> "
                    f"{target.id}{target_dead_mark}[URL: {target.url}]"
                )
        
        return "\n".join(lines)

    def get_paths_with_cycles(self, max_depth: int = 100, show_details: bool = False) -> str:
        """
        Get all paths (supports graphs with cycles).
        Uses a depth limit to avoid infinite loops.

        Args:
            max_depth: Maximum path depth to prevent infinite loops caused by cycles.
            show_details: Whether to display detailed information (does not include edge status).

        Returns:
            str: Formatted path string.
        """
        return self._format_paths_with_cycles(max_depth, show_details)

    def _format_paths_with_cycles(self, max_depth: int, show_details: bool) -> str:
        """Generate path format string (supports cycles)."""
        if not self.root_id:
            return "No root node"
        
        paths = []
        
        def dfs(node_id: str, path: List[str], visited_in_path: set, depth: int):
            """
            DFS traversal (with cycle detection).
            visited_in_path: nodes visited in the current path (used to detect cycles).
            """
            if depth > max_depth:
                return
            
            path.append(node_id)
            visited_in_path.add(node_id)
            
            # Check whether there are outgoing edges
            if node_id not in self.edges or not self.edges[node_id]:
                # Leaf node, record path
                paths.append(path.copy())
            else:
                has_unvisited_edge = False
                for edge in self.edges[node_id]:
                    target_id = edge.target_id

                    if target_id in visited_in_path:
                        # Cycle detected; record current path and annotate
                        cycle_path = path.copy()
                        cycle_path.append(f"{target_id}(CYCLE)")
                        paths.append(cycle_path)
                    else:
                        has_unvisited_edge = True
                        dfs(target_id, path, visited_in_path.copy(), depth + 1)

                # If all edges point to already-visited nodes (all cycles), record current path too
                if not has_unvisited_edge:
                    paths.append(path.copy())
            
            path.pop()
        
        dfs(self.root_id, [], set(), 0)
        
        if not paths:
            return "No paths found"
        
        lines = []
        
        for i, path in enumerate(paths, 1):
            # Build path string
            path_nodes = []
            for node_str in path:
                if "(CYCLE)" in node_str:
                    # Cycle marker
                    path_nodes.append(node_str)
                else:
                    node = self.nodes[node_str]
                    dead_mark = "(DEAD NODE)" if node.is_dead else ""
                    path_nodes.append(f"{node_str}{dead_mark}")
            
            path_str = " -> ".join(path_nodes)
            lines.append(f"Path {i}: {path_str}")
            
            # Optional: show detailed information (without status)
            if show_details:
                details = []
                for j, node_str in enumerate(path):
                    if "(CYCLE)" in node_str:
                        details.append(f"  {node_str}")
                        continue

                    node = self.nodes[node_str]
                    dead_mark = " [Dead Node]" if node.is_dead else ""
                    details.append(f"  {node_str}: {node.summary}{dead_mark}")

                    # Show actions (except for the last node and cycle markers)
                    if j < len(path) - 1 and "(CYCLE)" not in path[j + 1]:
                        next_id = path[j + 1]
                        # Find the edge connecting to next_id
                        for edge in self.edges[node_str]:
                            if edge.target_id == next_id:
                                details.append(f"    └─> Action: {edge.action}")
                                break

                lines.extend(details)
                lines.append("")  # blank line separator
        
        return "\n".join(lines)

    def print_paths_with_cycles(self, max_depth: int = 100, show_details: bool = False):
        """
        Print all paths (supports graphs with cycles).

        Args:
            max_depth: Maximum path depth.
            show_details: Whether to show detailed information.
        """
        print(self._format_paths_with_cycles(max_depth, show_details))

    def add_node(self, summary: str, url: str) -> str:
        """Add a node and return the auto-generated node ID."""
        node_id = f"N{self._node_counter}"
        self._node_counter += 1
        
        node = PageNode(node_id, summary, url)
        self.nodes[node_id] = node

        # Ensure every node has a corresponding edge list
        if node_id not in self.edges:
            self.edges[node_id] = []
        
        if self.root_id is None:
            self.root_id = node_id
        
        return node_id

    
    def add_edge(self, source_id: str, action: str,
         target_summary: str, target_url: str,
         success: bool = True) -> str:
        """Add an edge and create the target node; return the target node ID."""

        # Check if the source node exists
        if source_id not in self.nodes:
            raise ValueError(f"Source node {source_id} does not exist")

        # If the source node is a dead node, unmark it
        if self.nodes[source_id].is_dead:
            self.nodes[source_id].is_dead = False

        # Ensure the source node has a corresponding list in the edges dictionary
        if source_id not in self.edges:
            self.edges[source_id] = []

        # Create the target node
        target_id = self.add_node(target_summary, target_url)

        # Create the edge
        edge = ActionEdge(
            action=action,
            status=ExecutionStatus.SUCCESS if success else ExecutionStatus.FAILURE,
            target_id=target_id
        )

        self.edges[source_id].append(edge)

        # Add to history record
        self._edge_history.append((source_id, edge))

        return target_id

    def add_edge_between_existing_nodes(self, source_id: str, target_id: str,
                                    action: str, success: bool = True) -> bool:
        """
        Create an edge between two existing nodes.

        Args:
            source_id: Source node ID (must already exist)
            target_id: Target node ID (must already exist)
            action: Action description for the edge
            success: Whether the action succeeded (default True)

        Returns:
            bool: True if the edge was created successfully; False if either node does not exist.

        Raises:
            ValueError: If either the source or target node does not exist.

        Note:
            - Both nodes must already exist in the DAG.
            - Does not create new nodes; only adds an edge.
            - Can create edges between any two nodes, including creating cycles.
        """
        # Check if the source node exists
        if source_id not in self.nodes:
            raise ValueError(f"Source node {source_id} does not exist")

        # Check if the target node exists
        if target_id not in self.nodes:
            raise ValueError(f"Target node {target_id} does not exist")

        # If the source node is a dead node, unmark it
        if self.nodes[source_id].is_dead:
            self.nodes[source_id].is_dead = False

        # Ensure the source node has a corresponding list in the edges dictionary
        if source_id not in self.edges:
            self.edges[source_id] = []

        # Create the edge
        edge = ActionEdge(
            action=action,
            status=ExecutionStatus.SUCCESS if success else ExecutionStatus.FAILURE,
            target_id=target_id
        )

        self.edges[source_id].append(edge)

        # Add to history record
        self._edge_history.append((source_id, edge))

        return True


    def remove_root(self) -> bool:
        """
        Delete the root node and clear the entire DAG.

        Returns:
            bool: True if deletion succeeded; False if there is no root node.
        """
        if self.root_id is None:
            return False
        
        # Clear all data
        self.nodes.clear()
        self.edges.clear()
        self.root_id = None
        self._edge_history.clear()  # Clear history record
        
        return True
    
    def append_to_edge_action(self, source_id: str, append_text: str,
                         target_id: str = None, action: str = None) -> int:
        """
        Append a string to the action field of specific edges.

        Args:
            source_id: Source node ID (required)
            append_text: Text to append
            target_id: Target node ID (optional, for precise matching)
            action: Action description (optional, fuzzy match)

        Returns:
            int: Number of edges modified.

        Note:
            - source_id is required.
            - target_id and action can be combined for precise targeting.
            - If only source_id is provided, all outgoing edges of that node are modified.
            - Action matching is case-insensitive.
        """
        if source_id not in self.edges:
            return 0
        
        modified_count = 0

        # Iterate over all outgoing edges of this source node
        for edge in self.edges[source_id]:
            should_modify = True

            # Check target_id condition
            if target_id is not None and edge.target_id != target_id:
                should_modify = False

            # Check action condition (fuzzy match)
            if action is not None:
                action_lower = action.lower()
                if action_lower not in edge.action.lower():
                    should_modify = False
            
            if should_modify:
                edge.action = edge.action + append_text
                modified_count += 1
        
        return modified_count

    def get_last_edge(self) -> Optional[Tuple[str, ActionEdge]]:
        """
        Get the most recently added edge.

        Returns:
            Optional[Tuple[str, ActionEdge]]: (source node ID, edge object), or None if there are no edges.
        """
        # Retrieve from the end of the history record
        if not self._edge_history:
            return None
        return self._edge_history[-1]
        
    def remove_edge(self, source_id: str, target_id: str = None,
                action: str = None, remove_orphans: bool = True) -> int:
        """
        Delete edges, optionally removing orphan nodes.
        """
        if source_id not in self.edges:
            return 0
        
        removed_count = 0
        edges_to_keep = []
        removed_targets = []
        removed_edges = []

        # Filter edges to remove
        for edge in self.edges[source_id]:
            should_remove = True

            # Check target_id condition
            if target_id is not None and edge.target_id != target_id:
                should_remove = False

            # Check action condition (fuzzy match)
            if action is not None:
                action_lower = action.lower()
                if action_lower not in edge.action.lower():
                    should_remove = False
            
            if should_remove:
                removed_count += 1
                removed_targets.append(edge.target_id)
                removed_edges.append(edge)
            else:
                edges_to_keep.append(edge)
        
        # Update edge list
        self.edges[source_id] = edges_to_keep

        # Remove matching edges from history record
        self._edge_history = [
            (src, e) for src, e in self._edge_history
            if not (src == source_id and any(
                e.target_id == removed_edge.target_id and 
                e.action == removed_edge.action 
                for removed_edge in removed_edges
            ))
        ]
        
        # If orphan nodes should be removed
        if remove_orphans and removed_targets:
            self._remove_orphan_nodes(removed_targets)
        
        return removed_count

    
    def has_only_one_edge(self) -> bool:
        """
        Check whether the DAG contains exactly one edge.

        Returns:
            bool: True if there is exactly one edge; False otherwise.

        Note:
            - An empty DAG (no edges) returns False.
            - Multiple edges return False.
            - Only counts edges that actually exist; empty edge lists are not counted.
        """
        total_edges = sum(len(edges) for edges in self.edges.values())
        return total_edges == 1

    def _remove_orphan_nodes(self, candidate_nodes: List[str]):
        """
        Remove orphan nodes (nodes with no incoming edges that are not the root).

        Args:
            candidate_nodes: List of candidate orphan node IDs.
        """
        for node_id in candidate_nodes:
            if node_id == self.root_id:
                continue  # Do not delete the root node

            # Check whether there are incoming edges
            has_incoming = False
            for src_id, edges in self.edges.items():
                for edge in edges:
                    if edge.target_id == node_id:
                        has_incoming = True
                        break
                if has_incoming:
                    break
            
            # If there are no incoming edges, delete this node
            if not has_incoming:
                # Recursively delete all nodes pointed to by outgoing edges of this node
                outgoing_targets = [edge.target_id for edge in self.edges.get(node_id, [])]

                # Remove related edges from history record
                self._edge_history = [
                    (src, e) for src, e in self._edge_history
                    if src != node_id and e.target_id != node_id
                ]
                
                # Delete node
                if node_id in self.nodes:
                    del self.nodes[node_id]
                if node_id in self.edges:
                    del self.edges[node_id]

                # Recursively process nodes pointed to by outgoing edges
                if outgoing_targets:
                    self._remove_orphan_nodes(outgoing_targets)
    
    def mark_as_dead(self, node_id: str):
        """Mark a node as a dead node."""
        if node_id in self.nodes:
            self.nodes[node_id].is_dead = True
    
    def find_node(self, node_id: str = None, summary: str = None, url: str = None) -> Optional[PageNode]:
        """
        Find a node (return the first match).

        Args:
            node_id: Node ID (exact match)
            summary: Page summary (fuzzy match, case-insensitive)
            url: Page URL (fuzzy match, case-insensitive)

        Returns:
            PageNode: The found node, or None if not found.

        Note:
            - Priority: node_id > summary > url
            - If node_id is provided, search only by node_id.
            - summary and url support partial matching.
        """
        # Search by node_id (exact match)
        if node_id is not None:
            return self.nodes.get(node_id)

        # Search by summary (fuzzy match)
        if summary is not None:
            summary_lower = summary.lower()
            for node in self.nodes.values():
                if summary_lower in node.summary.lower():
                    return node
            return None

        # Search by url (fuzzy match)
        if url is not None:
            url_lower = url.lower()
            for node in self.nodes.values():
                if url_lower in node.url.lower():
                    return node
            return None

        return None
    
    def find_nodes(self, node_id: str = None, summary: str = None, url: str = None) -> List[PageNode]:
        """
        Find all matching nodes (return a list).

        Args:
            node_id: Node ID (exact match)
            summary: Page summary (fuzzy match, case-insensitive)
            url: Page URL (fuzzy match, case-insensitive)

        Returns:
            List[PageNode]: List of all found nodes.

        Note:
            - Priority: node_id > summary > url
            - If node_id is provided, returns a list containing only the single matching node.
            - summary and url support partial matching and return all matching nodes.
        """
        results = []

        # Search by node_id (exact match)
        if node_id is not None:
            node = self.nodes.get(node_id)
            if node:
                results.append(node)
            return results

        # Search by summary (fuzzy match)
        if summary is not None:
            summary_lower = summary.lower()
            for node in self.nodes.values():
                if summary_lower in node.summary.lower():
                    results.append(node)
            return results

        # Search by url (fuzzy match)
        if url is not None:
            url_lower = url.lower()
            for node in self.nodes.values():
                if url_lower in node.url.lower():
                    results.append(node)
            return results

        return results
    
    def find_edges(self, source_id: str = None, target_id: str = None,
                   action: str = None) -> List[Tuple[str, ActionEdge]]:
        """
        Find all matching edges.

        Args:
            source_id: Source node ID (exact match)
            target_id: Target node ID (exact match)
            action: Action description (fuzzy match, case-insensitive)

        Returns:
            List[Tuple[str, ActionEdge]]: List of found edges; each element is (source node ID, edge object).

        Note:
            - Multiple conditions can be combined.
            - action supports partial matching.
            - If no conditions are provided, all edges are returned.
        """
        results = []

        # Iterate over all edges
        for src_id, edges in self.edges.items():
            # If source_id is specified, only search edges from that source node
            if source_id is not None and src_id != source_id:
                continue

            for edge in edges:
                # Check target_id condition
                if target_id is not None and edge.target_id != target_id:
                    continue

                # Check action condition (fuzzy match)
                if action is not None:
                    action_lower = action.lower()
                    if action_lower not in edge.action.lower():
                        continue

                # All conditions satisfied; add to results
                results.append((src_id, edge))

        return results
    
    def get_all_paths(self) -> List[List[str]]:
        """Get all paths from the root node to leaf nodes (node IDs only)."""
        if not self.root_id:
            return []
        
        paths = []
        
        def dfs(node_id: str, path: List[str]):
            path.append(node_id)
            
            if node_id not in self.edges or not self.edges[node_id]:  # Leaf node
                paths.append(path.copy())
            else:
                for edge in self.edges[node_id]:
                    dfs(edge.target_id, path)
            
            path.pop()
        
        dfs(self.root_id, [])
        return paths
    
    def get_last_action_status(self) -> str:
        """
        Get the status description of the last action.

        Returns:
            str: A string like "Last Action {action} finish successfully/failed".
                 Returns "No action history" if there is no action history.
        """
        last_edge = self.get_last_edge()
        if not last_edge:
            return "No action history"
        
        src_id, edge = last_edge
        if edge.status == ExecutionStatus.SUCCESS:
            return f"Last Action '{edge.action}' finished successfully."
        return f"Last Action '{edge.action}' failed."
    def set_path_edges_failed(self, source_id: str, target_id: str) -> int:
        """
        Set all edges on all paths from the source node to the target node to FAILURE.

        Args:
            source_id: Source node ID
            target_id: Target node ID

        Returns:
            int: Number of edges modified.

        Raises:
            ValueError: If the source or target node does not exist.

        Note:
            - Finds all paths from source_id to target_id.
            - Marks all edges on those paths as FAILURE.
            - Returns 0 if there is no path between the two nodes.

        Example:
            # Assuming paths: N0 -> N1 -> N2 and N0 -> N3 -> N2
            dag.set_path_edges_failed("N0", "N2")
            # Marks N0->N1, N1->N2, N0->N3, N3->N2 all as failed
        """
        # Check if the source node exists
        if source_id not in self.nodes:
            raise ValueError(f"Source node {source_id} does not exist")

        # Check if the target node exists
        if target_id not in self.nodes:
            raise ValueError(f"Target node {target_id} does not exist")

        # Use DFS to find all paths from source to target
        all_paths = []

        def dfs(current_id: str, target: str, path: List[Tuple[str, str]], visited: set):
            """
            DFS to find all paths.
            path stores (from_node, to_node) edge tuples.
            """
            if current_id == target:
                all_paths.append(path.copy())
                return
            
            if current_id in visited:
                return
            
            visited.add(current_id)
            
            # Iterate over all outgoing edges of the current node
            if current_id in self.edges:
                for edge in self.edges[current_id]:
                    next_id = edge.target_id
                    path.append((current_id, next_id))
                    dfs(next_id, target, path, visited)
                    path.pop()
            
            visited.remove(current_id)
        
        # Find all paths
        dfs(source_id, target_id, [], set())

        # If no path was found, return 0
        if not all_paths:
            return 0

        # Collect all edges that need to be modified (deduplicated)
        edges_to_modify = set()
        for path in all_paths:
            for from_node, to_node in path:
                edges_to_modify.add((from_node, to_node))
        
        # Modify edge statuses
        modified_count = 0
        for from_node, to_node in edges_to_modify:
            if from_node in self.edges:
                for edge in self.edges[from_node]:
                    if edge.target_id == to_node:
                        edge.status = ExecutionStatus.FAILURE
                        modified_count += 1
        
        return modified_count

    def set_edges_failed(self, source_id: str, target_id: str) -> int:
        """
        Set the status of all edges between two nodes to FAILURE.

        Args:
            source_id: Source node ID
            target_id: Target node ID

        Returns:
            int: Number of edges modified.

        Raises:
            ValueError: If the source or target node does not exist.

        Note:
            - Only modifies the edge status; does not delete edges.
            - Only affects edges pointing from source_id to target_id.
            - Returns 0 if there are no edges between the two nodes.

        Example:
            dag.set_edges_failed("N0", "N1")  # Mark all N0->N1 edges as failed
        """
        # Check if the source node exists
        if source_id not in self.nodes:
            raise ValueError(f"Source node {source_id} does not exist")

        # Check if the target node exists
        if target_id not in self.nodes:
            raise ValueError(f"Target node {target_id} does not exist")

        # If the source node has no outgoing edges, return 0
        if source_id not in self.edges:
            return 0

        modified_count = 0

        # Iterate over all outgoing edges of the source node
        for edge in self.edges[source_id]:
            # Find edges pointing to the target node
            if edge.target_id == target_id:
                # Set status to FAILURE
                edge.status = ExecutionStatus.FAILURE
                modified_count += 1

        return modified_count


    def get_last_edge_action(self) -> Optional[str]:
        last_edge = self.get_last_edge()
        if last_edge is None:
            return None
        
        src_id, edge = last_edge
        return edge.action    
    
    def get_last_edge_target_url(self) -> Optional[str]:
        """
        Get the URL of the target node (end node) of the last edge.

        Returns:
            Optional[str]: URL of the target node, or None if there are no edges or the node does not exist.
        """
        last_edge = self.get_last_edge()
        if last_edge is None:
            return None
        
        src_id, edge = last_edge
        target_id = edge.target_id
        
        if target_id in self.nodes:
            return self.nodes[target_id].url
        
        return None

    def print_compact2(self, show_dead: bool = True, use_emoji: bool = False):
        """
        Print compact format.

        Args:
            show_dead: Whether to annotate dead nodes.
            use_emoji: Whether to use emoji symbols.
        """
        print(self._format_compact2(show_dead, use_emoji))
    
    def get_all_node_ids(self) -> List[str]:
        """
        Return the list of all node IDs (in insertion order).

        Returns:
            List[str]: List of all node IDs, sorted by creation order.
        """
        return sorted(self.nodes.keys(), key=lambda x: int(x[1:]))

    def print_compact(self, show_dead: bool = True, use_emoji: bool = False):
        """
        Print compact format.

        Args:
            show_dead: Whether to annotate dead nodes.
            use_emoji: Whether to use emoji symbols.
        """
        print(self._format_compact(show_dead, use_emoji))
    
    def get_print2(self, show_dead: bool = True, use_emoji: bool = False) -> str:
        return self._format_compact2(show_dead, use_emoji)
    
    def get_print(self, show_dead: bool = True, use_emoji: bool = False) -> str:
        return self._format_compact(show_dead, use_emoji)
    
    def get_paths(self, show_details: bool = False) -> str:
        return self._format_paths(show_details)
    
    def print_paths(self, show_details: bool = False):
        """
        Print all execution paths.

        Args:
            show_details: Whether to display the summary of each node.
        """
        print(self._format_paths(show_details))
    
    def _format_compact(self, show_dead: bool, use_emoji: bool) -> str:
        """Generate compact format string."""
        if not self.edges or all(len(edges) == 0 for edges in self.edges.values()):
            return "Empty DAG"
        
        lines = []
        success_icon = "✓" if use_emoji else "SUCCESS"
        failure_icon = "✗" if use_emoji else "FAILURE"
        
        for node_id, edges in self.edges.items():
            if not edges:  # Skip nodes with no outgoing edges
                continue
                
            node = self.nodes[node_id]
            dead_mark = "†" if (show_dead and node.is_dead) else ""
            
            for edge in edges:
                target = self.nodes[edge.target_id]
                target_dead_mark = "†" if (show_dead and target.is_dead) else ""
                status = success_icon if edge.status == ExecutionStatus.SUCCESS else failure_icon
                
                lines.append(
                    f"{node.id}{dead_mark}[{node.summary} URL: {node.url}] "
                    f"-{edge.action}({status})-> "
                    f"{target.id}{target_dead_mark}[{target.summary} URL: {target.url}]"
                )
        
        return "\n".join(lines)
    
    def _format_compact2(self, show_dead: bool, use_emoji: bool) -> str:
        """Generate compact format string."""
        if not self.edges or all(len(edges) == 0 for edges in self.edges.values()):
            return "Empty DAG"
        
        lines = []
        success_icon = "✓" if use_emoji else "SUCCESS"
        failure_icon = "✗" if use_emoji else "FAILURE"
        
        for node_id, edges in self.edges.items():
            if not edges:  # Skip nodes with no outgoing edges
                continue
                
            node = self.nodes[node_id]
            dead_mark = "†" if (show_dead and node.is_dead) else ""
            
            for edge in edges:
                target = self.nodes[edge.target_id]
                target_dead_mark = "†" if (show_dead and target.is_dead) else ""
                status = success_icon if edge.status == ExecutionStatus.SUCCESS else failure_icon
                
                lines.append(
                    f"{node.id}{dead_mark}[URL: {node.url}] "
                    f"-{edge.action}({status})-> "
                    f"{target.id}{target_dead_mark}[URL: {target.url}]"
                )
        
        return "\n".join(lines)
    
    def _format_paths(self, show_details: bool) -> str:
        """Generate path format string."""
        paths = self.get_all_paths()
        
        if not paths:
            return "No paths found"
        
        lines = []
        
        for i, path in enumerate(paths, 1):
            # Add dead-node marker after each node ID
            path_nodes = []
            for node_id in path:
                node = self.nodes[node_id]
                dead_mark = "(DEAD NODE)" if node.is_dead else ""
                path_nodes.append(f"{node_id}{dead_mark}")
            
            path_str = " -> ".join(path_nodes)
            lines.append(f"Execution Path {i}: {path_str}")
            
            # Optional: show detailed information
            if show_details:
                details = []
                for j, node_id in enumerate(path):
                    node = self.nodes[node_id]
                    dead_mark = " [Dead Node]" if node.is_dead else ""
                    details.append(f"  {node_id}: {node.summary}{dead_mark}")

                    # Show actions (except for the last node)
                    if j < len(path) - 1:
                        next_id = path[j + 1]
                        # Find the edge connecting to next_id
                        for edge in self.edges[node_id]:
                            if edge.target_id == next_id:
                                status = "Success" if edge.status == ExecutionStatus.SUCCESS else "Failure"
                                details.append(f"    └─> Action: {edge.action} [{status}]")
                                break

                lines.extend(details)
                lines.append("")  # blank line separator
        
        return "\n".join(lines)

    def remove_retry_chain(self, target_node_id: str, action_for_new_edge: str = None, string='[BACK]') -> Optional[str]:
        """
        Delete the chain of edges containing '[BACK]' pointing to the target node,
        and create a new edge between the start and end points.
        """
        if target_node_id not in self.nodes:
            return None

        # Save the complete information of the final target node
        final_target_node = self.nodes[target_node_id]
        target_info = {
            'id': final_target_node.id,
            'summary': final_target_node.summary,
            'url': final_target_node.url,
            'is_dead': final_target_node.is_dead
        }

        current_target = target_node_id
        last_source = None
        deleted_count = 0

        while True:
            # Find all edges pointing to the current target node that contain the specified string
            back_edges = []

            for src_id, edges in self.edges.items():
                for edge in edges:
                    if edge.target_id == current_target and string.lower() in edge.action.lower():
                        back_edges.append((src_id, edge))

            # If no back edge was found, stop
            if not back_edges:
                break

            # If multiple back edges are found, select the most recent one from history
            if len(back_edges) > 1:
                back_edges_with_index = []
                for src, edge in back_edges:
                    for idx, (h_src, h_edge) in enumerate(self._edge_history):
                        if (h_src == src and
                            h_edge.target_id == edge.target_id and
                            h_edge.action == edge.action):
                            back_edges_with_index.append((idx, src, edge))
                            break

                if back_edges_with_index:
                    back_edges_with_index.sort(key=lambda x: x[0], reverse=True)
                    _, source_id, edge_to_remove = back_edges_with_index[0]
                else:
                    source_id, edge_to_remove = back_edges[0]
            else:
                source_id, edge_to_remove = back_edges[0]

            # Delete this edge
            removed = self.remove_edge(
                source_id,
                target_id=edge_to_remove.target_id,
                action=edge_to_remove.action,
                remove_orphans=True
            )

            if removed > 0:
                deleted_count += 1
                last_source = source_id
                current_target = source_id
            else:
                break

        # If edges were deleted, rebuild the target node and create a new edge
        if deleted_count > 0 and last_source is not None:
            # If the target node was deleted, recreate it
            if target_node_id not in self.nodes:
                self.nodes[target_node_id] = PageNode(
                    id=target_info['id'],
                    summary=target_info['summary'],
                    url=target_info['url'],
                    is_dead=target_info['is_dead']
                )
                # Ensure there is a corresponding edge list
                if target_node_id not in self.edges:
                    self.edges[target_node_id] = []
    
            # Determine the action description for the new edge
            if action_for_new_edge is None:
                action_for_new_edge = f"navigate to {target_info['summary']}"
    
            # Create a new edge between the two nodes
            self.add_edge_between_existing_nodes(
                source_id=last_source,
                target_id=target_node_id,
                action=action_for_new_edge,
                success=True
            )
    
        return last_source if deleted_count > 0 else None

    def remove_back_chain(self, target_node_id: str, string='[BACK]') -> Optional[str]:
        """
        Delete the chain of edges containing '[BACK]' pointing to the target node.

        Starting from the target node, search backwards and delete all consecutive edges
        containing '[BACK]' (case-insensitive) until the first edge that does not
        contain '[BACK]' is encountered.

        Args:
            target_node_id: Target node ID

        Returns:
            Optional[str]: The source node ID of the last deleted edge, or None if no edges were deleted.

        Note:
            - '[BACK]' matching is case-insensitive.
            - If multiple back edges point to the same node, the most recent one in the history record is selected.
            - Orphan nodes are automatically removed during deletion (if remove_orphans=True).

        Example:
            N0 --click--> N1 --back--> N2 --back--> N3
            Call remove_back_chain("N3")
            Result: removes the N1->N2 and N2->N3 edges, returns "N1"
        """
        if target_node_id not in self.nodes:
            return None
        
        current_target = target_node_id
        last_source = None
        deleted_count = 0
        
        while True:
            # Look for all back edges pointing to the current target node
            back_edges = []
            
            for src_id, edges in self.edges.items():
                for edge in edges:
                    if edge.target_id == current_target and string.lower() in edge.action.lower():
                        back_edges.append((src_id, edge))
            
            # If no back edge was found, stop
            if not back_edges:
                break

            # If multiple back edges are found, select the most recent one from history
            if len(back_edges) > 1:
                # Sort by history record order, select the most recent one
                back_edges_with_index = []
                for src, edge in back_edges:
                    # Find the index of this edge in the history record
                    for idx, (h_src, h_edge) in enumerate(self._edge_history):
                        if (h_src == src and
                            h_edge.target_id == edge.target_id and
                            h_edge.action == edge.action):
                            back_edges_with_index.append((idx, src, edge))
                            break

                # Select the edge with the largest index (most recent)
                if back_edges_with_index:
                    back_edges_with_index.sort(key=lambda x: x[0], reverse=True)
                    _, source_id, edge_to_remove = back_edges_with_index[0]
                else:
                    # If not found in history (should not happen in theory), use the first one
                    source_id, edge_to_remove = back_edges[0]
            else:
                source_id, edge_to_remove = back_edges[0]

            # Delete this edge
            removed = self.remove_edge(
                source_id,
                target_id=edge_to_remove.target_id,
                action=edge_to_remove.action,
                remove_orphans=True
            )

            if removed > 0:
                deleted_count += 1
                last_source = source_id
                # Continue searching forwards; the new target becomes the former source node
                current_target = source_id
            else:
                break
        
        return last_source if deleted_count > 0 else None

    def print(self):
        """Default print: compact format + paths."""
        print("="*70)
        print("[Execution History - Compact Format]")
        print("="*70)
        self.print_compact()

        print("\n" + "="*70)
        print("[Execution Paths - Node IDs]")
        print("="*70)
        self.print_paths()
    
    def to_prompt(self, include_paths: bool = True, path_details: bool = False) -> str:
        """
        Generate a string suitable for use as a prompt.

        Args:
            include_paths: Whether to include path information.
            path_details: Whether paths include detailed information.
        """
        result = self._format_compact(show_dead=True, use_emoji=True)
        
        if include_paths:
            result += "\n\n" + self._format_paths(show_details=path_details)
        
        return result
    
    def __str__(self) -> str:
        """Default string representation."""
        return self.to_prompt(include_paths=True, path_details=False)
if __name__ == "__main__":
    # Test remove_back_chain
    print("=== Testing remove_back_chain ===\n")

    dag = ExecutionDAG("Root", "http://root.com")

    # Build test scenario: N0 -> N1 -> N2 -> N3
    # N0 --click--> N1
    dag.add_edge("N0", "click button", "Page1", "http://page1.com")

    # N1 --back--> N2
    dag.add_edge("N1", "[back] to previous", "Page2", "http://page2.com")

    # N2 --back--> N3
    dag.add_edge("N2", "[BACK] again", "Page3", "http://page3.com")

    # N3 --click--> N4 (non-back edge, should stop)
    dag.add_edge("N3", "click link", "Page4", "http://page4.com")

    print("Initial DAG state:")
    dag.print_compact()
    print("\n" + "="*70 + "\n")

    # Delete back chain starting from N3
    print("Calling remove_back_chain('N3')...\n")
    last_source = dag.remove_back_chain("N3")

    if last_source:
        print(f"Deletion successful! Source node of last deleted edge: {last_source}\n")
    else:
        print("No edges deleted\n")

    print("DAG state after deletion:")
    dag.print_compact()

    print("\n" + "="*70)
    print("\n=== Testing complex scenario: multiple back edges pointing to the same node ===\n")

    dag2 = ExecutionDAG("Root", "http://root.com")

    # N0 -> N1 -> N2
    dag2.add_edge("N0", "click", "Page1", "http://page1.com")
    dag2.add_edge("N1", "click", "Page2", "http://page2.com")

    # Both N0 and N1 have back edges pointing to N2 (creating branches)
    dag2.add_edge("N0", "back1", "Page2_from_N0", "http://page2.com")  # N3
    dag2.add_edge("N1", "back2", "Page2_from_N1", "http://page2.com")  # N4

    print("Initial DAG state:")
    dag2.print_compact()
    print("\n" + "="*70 + "\n")

    # Delete back chain pointing to N4 (should select the most recent N1->N4)
    print("Calling remove_back_chain('N4')...\n")
    last_source2 = dag2.remove_back_chain("N4")

    if last_source2:
        print(f"Deletion successful! Source node of last deleted edge: {last_source2}\n")
    else:
        print("No edges deleted\n")

    print("DAG state after deletion:")
    dag2.print_compact()

    print("\n" + "="*70)
    print("\n=== Test: target node has no back edges ===\n")

    dag3 = ExecutionDAG("Root", "http://root.com")
    dag3.add_edge("N0", "click only", "Page1", "http://page1.com")

    print("Initial DAG state:")
    dag3.print_compact()
    print()

    last_source3 = dag3.remove_back_chain("N1")
    if last_source3:
        print(f"Source node of last deleted edge: {last_source3}\n")
    else:
        print("Correct: no back edges, returns None\n")

    print("DAG state after deletion:")
    dag3.print_compact()

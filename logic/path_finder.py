from typing import List, Tuple, Optional

def is_valid_valve_path(valve_buttons, path_coords: List[Tuple[int, int]]) -> bool:
    """
    Checks if the given path (list of (row, col)) is valid:
    - No other path should occupy the same valve except the current path.
    - Only one valve per column can be active (except for the valve in this path).
    """
    num_rows = len(valve_buttons)
    num_cols = len(valve_buttons[0])
    for r, c in path_coords:
        if not (0 <= r < num_rows and 0 <= c < num_cols):
            return False
        # Check if the valve is already used by another path
        if valve_buttons[r][c].paths:
            return False
        # Check that only one valve is active per column (except for the valve in this path)
        for rr in range(num_rows):
            if rr != r and valve_buttons[rr][c].paths:
                return False
    return True

def find_path(start, end, valve_buttons) -> Optional[List[Tuple[int, int]]]:
    """
    Determines a valid path between start and end coordinates, given the valve_buttons grid.
    Returns a list of (row, col) tuples if a valid path exists, otherwise None.
    """
    num_rows = len(valve_buttons)
    num_cols = len(valve_buttons[0])

    # Start is a row label, end is a tank
    if start[1] == -1 and end[0] == num_rows:
        valve_row, valve_col = start[0], end[1]
        path = [(valve_row, valve_col)]
        if is_valid_valve_path(valve_buttons, path):
            return path
        return None
    # Start is a tank, end is a row label
    elif start[0] == num_rows and end[1] == -1:
        valve_row, valve_col = end[0], start[1]
        path = [(valve_row, valve_col)]
        if is_valid_valve_path(valve_buttons, path):
            return path
        return None
    # Both are row labels (e.g., Recirc to Bypass)
    elif start[1] == -1 and end[1] == -1:
        row_a, row_b = start[0], end[0]
        if {row_a, row_b} == {0, 5}:
            path = [(row_a, 0), (row_b, 0)]
            if is_valid_valve_path(valve_buttons, path):
                return path
        return None
    # Both are tanks (not supported)
    elif start[0] == num_rows and end[0] == num_rows:
        return None
    # Both are valve buttons (not supported)
    elif start[1] >= 0 and end[1] >= 0:
        return None
    else:
        return None

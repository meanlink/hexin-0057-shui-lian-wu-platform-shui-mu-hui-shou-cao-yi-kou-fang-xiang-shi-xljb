from domain.grid import linked_neighbors


def _grid():
    return [{"code": f"C{x}{y}", "x": x, "y": y}
            for x in range(3) for y in range(3)]


def test_corner_neighbors_are_required_cells():
    grid = _grid()
    around_origin = linked_neighbors(grid, "C00")
    # 四角格的侧邻与对角邻格全部纳入复核，角格漏水不再被放过
    assert around_origin == {"C00", "C01", "C10", "C11"}
    around_center = linked_neighbors(grid, "C11")
    assert len(around_center) == 9


def test_center_keeps_all_eight_surrounding_cells():
    grid = [{"code": f"C{x:02d}{y:02d}", "x": x, "y": y}
            for x in range(12) for y in range(12)]
    around = linked_neighbors(grid, "C0505")
    assert len(around) == 9
    assert {"C0404", "C0405", "C0406", "C0504", "C0505",
            "C0506", "C0604", "C0605", "C0606"} == around

from ortools.sat.python import cp_model

def main():
    model = cp_model.CpModel()

    grid = 20
    scale = 10  # 0.1m単位（離散化）

    # Variables
    x = model.NewIntVar(0, grid * scale, 'x')  # Anchor x
    y = model.NewIntVar(0, grid * scale, 'y')  # Anchor y
    width = model.NewIntVar(1, grid * scale, 'width')  # Building width
    depth = model.NewIntVar(1, grid * scale, 'depth')  # Building depth
    height = model.NewIntVar(1, grid * scale, 'height')  # Building height

    # Constraints
    # 1. 建蔽率 (Building coverage ratio)
    max_coverage_ratio = 0.6
    max_coverage_area = int(max_coverage_ratio * (grid * scale) ** 2)
    coverage_area = model.NewIntVar(0, max_coverage_area, 'coverage_area')
    model.AddMultiplicationEquality(coverage_area, [width, depth])
    model.Add(coverage_area <= max_coverage_area)

    # 2. 容積率 (Floor area ratio)
    max_floor_area_ratio = 1.5
    max_floor_area = int(max_floor_area_ratio * (grid * scale) ** 2)
    floor_area = model.NewIntVar(0, max_floor_area, 'floor_area')
    model.AddMultiplicationEquality(floor_area, [width, depth, height])
    model.Add(floor_area <= max_floor_area)

    # 3. 高さ規制 (Height restriction in low-rise residential area)
    max_height = 10 * scale  # Example: 10m
    model.Add(height <= max_height)

    # 4. Building must fit within the site
    model.Add(x + width <= grid * scale)
    model.Add(y + depth <= grid * scale)

    # 5. 希望床面積坪数 (Minimum desired floor area in tsubo)
    min_desired_tsubo = 30  # Minimum desired floor area in tsubo
    tsubo_to_m2 = 3.30579  # 1 tsubo = 3.30579 m^2
    min_desired_area = int(min_desired_tsubo * tsubo_to_m2 * (scale ** 2))
    model.Add(floor_area >= min_desired_area)

    # Objective: Maximize the building width
    model.Maximize(width)

    # Solve the model
    solver = cp_model.CpSolver()
    status = solver.Solve(model)

    if status == cp_model.OPTIMAL:
        print("Optimal solution found:")
        print(f"Anchor (x, y): ({solver.Value(x) / scale}, {solver.Value(y) / scale})")
        print(f"Width: {solver.Value(width) / scale} m")
        print(f"Depth: {solver.Value(depth) / scale} m")
        print(f"Height: {solver.Value(height) / scale} m")
        print(f"Coverage area: {solver.Value(coverage_area) / (scale ** 2)} m^2")
        print(f"Floor area: {solver.Value(floor_area) / (scale ** 2)} m^2")
    else:
        print("No optimal solution found.")

if __name__ == "__main__":
    main()

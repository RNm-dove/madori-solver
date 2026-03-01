from ortools.sat.python import cp_model

def main():
    model = cp_model.CpModel()

    grid = 20
    scale = 10  # 0.1m単位（離散化）
    num_floors = 2
    site_area = (grid * scale) ** 2  # units²

    # Variables
    x = model.NewIntVar(0, grid * scale, 'x')  # Anchor x
    y = model.NewIntVar(0, grid * scale, 'y')  # Anchor y
    min_width = 3 * scale   # 3.0m
    min_depth = 4 * scale   # 4.0m
    width = model.NewIntVar(min_width, grid * scale, 'width')
    depth = model.NewIntVar(min_depth, grid * scale, 'depth')

    # Height derived from fixed num_floors
    floor_height = 27                          # 2.7m per floor (typical in Japan), in units
    building_height = num_floors * floor_height  # e.g. 3 × 2.7m = 8.1m

    # Constraints
    # 1. 建蔽率 (Building coverage ratio, max 60%)
    max_coverage_area = int(0.6 * site_area)
    coverage_area = model.NewIntVar(0, max_coverage_area, 'coverage_area')
    model.AddMultiplicationEquality(coverage_area, [width, depth])
    model.Add(coverage_area <= max_coverage_area)

    # 2. 容積率 (Floor area ratio, max 150%)
    #    total_floor_area = coverage_area × num_floors  [units²]
    max_total_floor_area = int(1.5 * site_area)
    total_floor_area = model.NewIntVar(0, max_total_floor_area, 'total_floor_area')
    model.Add(total_floor_area == coverage_area * num_floors)
    model.Add(total_floor_area <= max_total_floor_area)

    # 3. Building must fit within the site
    model.Add(x + width <= grid * scale)
    model.Add(y + depth <= grid * scale)

    # 4. Aspect ratio: no side more than 3× the other
    model.Add(3 * depth >= width)
    model.Add(3 * width >= depth)

    # 5. Per-floor footprint minimum: width × depth ≥ 20m²
    model.Add(coverage_area >= int(20 * scale ** 2))

    # 6. 希望床面積坪数 (Minimum desired total floor area in tsubo)
    min_desired_tsubo = 30
    tsubo_to_m2 = 3.30579
    min_desired_area = int(min_desired_tsubo * tsubo_to_m2 * scale ** 2)
    model.Add(total_floor_area >= min_desired_area)

    # Objective: Maximize total floor area
    model.Maximize(total_floor_area)

    # Solve the model
    solver = cp_model.CpSolver()
    status = solver.Solve(model)

    m2_per_tsubo = 3.30579
    m2_per_jou   = 1.62

    def to_tsubo(m2): return m2 / m2_per_tsubo
    def to_jou(m2):   return m2 / m2_per_jou

    if status == cp_model.OPTIMAL:
        cov_m2   = solver.Value(coverage_area)   / scale ** 2
        total_m2 = solver.Value(total_floor_area) / scale ** 2
        print("Optimal solution found:")
        print(f"Anchor (x, y): ({solver.Value(x) / scale}, {solver.Value(y) / scale}) m")
        print(f"Width:          {solver.Value(width) / scale} m")
        print(f"Depth:          {solver.Value(depth) / scale} m")
        print(f"Floors:         {num_floors}")
        print(f"Building height:{building_height / scale} m")
        print(f"Coverage area:  {cov_m2:.2f} m²  /  {to_tsubo(cov_m2):.2f} 坪  /  {to_jou(cov_m2):.1f} 畳")
        print(f"Total floor area:{total_m2:.2f} m²  /  {to_tsubo(total_m2):.2f} 坪  /  {to_jou(total_m2):.1f} 畳")
    else:
        print("No optimal solution found.")

if __name__ == "__main__":
    main()

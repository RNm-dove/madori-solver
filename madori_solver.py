import math
import matplotlib.pyplot as plt
import matplotlib.patches as patches
import matplotlib.font_manager as fm
from ortools.sat.python import cp_model

# Use IPAGothic for Japanese character support
_JP_FONT = fm.FontProperties(fname='/usr/share/fonts/opentype/ipafont-gothic/ipag.ttf')
plt.rcParams['font.family'] = _JP_FONT.get_name()


def main():
    model = cp_model.CpModel()

    grid      = 20
    scale     = 10  # 0.1m単位（離散化）
    min_tsubo = 35  # 最小延床面積（坪）
    site_area = (grid * scale) ** 2  # units²

    def u(m):   return math.ceil(m * scale)        # metres → units (ceiling)
    def u2(m2): return math.ceil(m2 * scale ** 2)  # m² → units² (ceiling)

    # Room layout per floor: (name, min_w, min_h, min_area)
    floors_spec = [
        [  # 1F — entrance, living, wet areas
            ('genkan',  u(0.9),  u(0.9),  u2(1.65)),
            ('ldk',     u(3.0),  u(3.0),  u2(16.5)),
            ('bath',    u(1.6),  u(1.6),  u2(2.5)),
            ('toilet',  u(0.8),  u(1.0),  u2(0.8)),
            ('hallway', u(0.75), u(2.0),  0),
        ],
        [  # 2F — bedrooms
            ('bedroom', u(2.7),  u(2.7),  u2(7.4)),
            ('toilet',  u(0.8),  u(1.0),  u2(0.8)),
            ('hallway', u(0.75), u(2.0),  0),
        ],
    ]
    num_floors = len(floors_spec)

    # Building footprint — shared across all floors (same anchor x, y)
    min_width = 3 * scale   # 3.0m
    min_depth = 4 * scale   # 4.0m
    width = model.NewIntVar(min_width, grid * scale, 'width')
    depth = model.NewIntVar(min_depth, grid * scale, 'depth')

    # Building position on site (anchor — same for all floors)
    ax = model.NewIntVar(0, grid * scale, 'ax')
    ay = model.NewIntVar(0, grid * scale, 'ay')

    # Height derived from num_floors
    floor_height    = 27                           # 2.7m per floor, in units
    building_height = num_floors * floor_height

    # 1. 建蔽率 (Building coverage ratio, max 60%)
    max_coverage_area = int(0.6 * site_area)
    coverage_area = model.NewIntVar(0, max_coverage_area, 'coverage_area')
    model.AddMultiplicationEquality(coverage_area, [width, depth])
    model.Add(coverage_area <= max_coverage_area)

    # 2. 容積率 (Floor area ratio, max 150%)
    max_total_floor_area = int(1.5 * site_area)
    total_floor_area = model.NewIntVar(0, max_total_floor_area, 'total_floor_area')
    model.Add(total_floor_area == coverage_area * num_floors)
    model.Add(total_floor_area <= max_total_floor_area)

    # 3. 最小延床面積（坪指定）
    tsubo_to_m2 = 3.30579
    min_floor_area_units = math.ceil(min_tsubo * tsubo_to_m2 * scale ** 2)
    model.Add(total_floor_area >= min_floor_area_units)

    # 3. Aspect ratio: no side more than 3× the other
    model.Add(3 * depth >= width)
    model.Add(3 * width >= depth)

    # 4. Building must fit within the site
    model.Add(ax + width <= grid * scale)
    model.Add(ay + depth <= grid * scale)

    # 5. Pack rooms per floor — each floor is independent (different z-level)
    max_dim    = grid * scale
    floors_vars = []  # list of room_vars per floor

    for f_idx, rooms_spec in enumerate(floors_spec):
        x_intervals = []
        y_intervals = []
        room_vars   = []
        tag = f'f{f_idx + 1}'

        for name, min_w, min_h, min_area in rooms_spec:
            full = f'{name}_{tag}'
            rx     = model.NewIntVar(0, max_dim, f'{full}_x')
            ry     = model.NewIntVar(0, max_dim, f'{full}_y')
            rw     = model.NewIntVar(min_w, max_dim, f'{full}_w')
            rh     = model.NewIntVar(min_h, max_dim, f'{full}_h')
            rx_end = model.NewIntVar(0, max_dim, f'{full}_x_end')
            ry_end = model.NewIntVar(0, max_dim, f'{full}_y_end')

            x_intervals.append(model.NewIntervalVar(rx, rw, rx_end, f'{full}_xiv'))
            y_intervals.append(model.NewIntervalVar(ry, rh, ry_end, f'{full}_yiv'))

            # All floors share the same footprint (same x, y anchor)
            model.Add(rx_end <= width)
            model.Add(ry_end <= depth)

            if min_area > 0:
                room_area = model.NewIntVar(0, max_dim ** 2, f'{full}_area')
                model.AddMultiplicationEquality(room_area, [rw, rh])
                model.Add(room_area >= min_area)

            room_vars.append((name, rx, ry, rw, rh))

        # No overlap within this floor
        model.AddNoOverlap2D(x_intervals, y_intervals)
        floors_vars.append(room_vars)

    # Objective: minimize building footprint
    model.Minimize(coverage_area)

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = 30.0
    status = solver.Solve(model)

    m2_per_tsubo = 3.30579
    m2_per_jou   = 1.62
    def to_tsubo(m2): return m2 / m2_per_tsubo
    def to_jou(m2):   return m2 / m2_per_jou

    if status in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        cov_m2   = solver.Value(coverage_area)    / scale ** 2
        total_m2 = solver.Value(total_floor_area) / scale ** 2
        print("Solution found:")
        print(f"Width:           {solver.Value(width) / scale} m")
        print(f"Depth:           {solver.Value(depth) / scale} m")
        print(f"Floors:          {num_floors}")
        print(f"Building height: {building_height / scale} m")
        print(f"Coverage area:   {cov_m2:.2f} m²  /  {to_tsubo(cov_m2):.2f} 坪  /  {to_jou(cov_m2):.1f} 畳")
        print(f"Total floor area:{total_m2:.2f} m²  /  {to_tsubo(total_m2):.2f} 坪  /  {to_jou(total_m2):.1f} 畳")

        for f_idx, room_vars in enumerate(floors_vars):
            print(f"\n--- {f_idx + 1}F ---")
            print(f"{'Room':<10}  {'x':>5}  {'y':>5}  {'w':>5}  {'h':>5}  {'area':>8}  {'畳':>5}")
            print("-" * 55)
            for name, rx, ry, rw, rh in room_vars:
                x_m = solver.Value(rx) / scale
                y_m = solver.Value(ry) / scale
                w_m = solver.Value(rw) / scale
                h_m = solver.Value(rh) / scale
                area_m2 = w_m * h_m
                print(f"{name:<10}  {x_m:>5.1f}  {y_m:>5.1f}  {w_m:>5.1f}  {h_m:>5.1f}  {area_m2:>6.2f}m²  {to_jou(area_m2):>4.1f}")

        visualize(solver, ax, ay, width, depth, floors_vars, scale, grid,
                  building_height, cov_m2, total_m2)
    else:
        print("No solution found.")


ROOM_COLORS = {
    'genkan':  '#AED6F1',
    'ldk':     '#A9DFBF',
    'bedroom': '#F9E79F',
    'bath':    '#D7BDE2',
    'toilet':  '#FAD7A0',
    'hallway': '#D5D8DC',
}


def visualize(solver, ax_var, ay_var, width, depth, floors_vars, scale, grid,
              building_height, cov_m2, total_m2):
    AX = solver.Value(ax_var) / scale   # building anchor x on site
    AY = solver.Value(ay_var) / scale   # building anchor y on site
    W  = solver.Value(width)  / scale
    D  = solver.Value(depth)  / scale
    S  = grid                           # site size in metres
    num_floors = len(floors_vars)

    fig, axes = plt.subplots(1, num_floors,
                             figsize=(5 * num_floors, 5 + 1.5),
                             squeeze=False)

    fig.suptitle(
        f"建物 {W:.1f}m × {D:.1f}m  {num_floors}F  h={building_height / scale:.1f}m   "
        f"建築面積 {cov_m2:.1f}m²  延床 {cov_m2 * num_floors:.1f}m²  "
        f"(敷地 {S}m × {S}m)",
        fontsize=11
    )

    for f_idx, room_vars in enumerate(floors_vars):
        subplot = axes[0][f_idx]
        subplot.set_title(f"{f_idx + 1}F", fontsize=10)
        subplot.set_xlim(-0.5, S + 0.5)
        subplot.set_ylim(-0.5, S + 0.5)
        subplot.set_aspect('equal')
        subplot.set_xlabel('x (m)')
        subplot.set_ylabel('y (m)')
        subplot.grid(True, linestyle=':', linewidth=0.4, alpha=0.4)
        subplot.set_xticks(range(S + 1))
        subplot.set_yticks(range(S + 1))

        # Site boundary
        subplot.add_patch(patches.Rectangle(
            (0, 0), S, S, linewidth=2, edgecolor='#333',
            facecolor='#F0F0E8', zorder=0
        ))

        # Building footprint (garden / exterior)
        subplot.add_patch(patches.Rectangle(
            (AX, AY), W, D, linewidth=2, edgecolor='black',
            facecolor='#FDFEFE', zorder=1
        ))

        # Rooms — offset by building anchor
        for name, rx, ry, rw, rh in room_vars:
            x_m = AX + solver.Value(rx) / scale
            y_m = AY + solver.Value(ry) / scale
            w_m = solver.Value(rw) / scale
            h_m = solver.Value(rh) / scale
            color = ROOM_COLORS.get(name, '#EAECEE')
            subplot.add_patch(patches.Rectangle(
                (x_m, y_m), w_m, h_m,
                linewidth=1.2, edgecolor='#555', facecolor=color,
                alpha=0.85, zorder=2
            ))
            area_m2 = w_m * h_m
            subplot.text(
                x_m + w_m / 2, y_m + h_m / 2,
                f"{name}\n{area_m2:.1f}m²\n{area_m2 / 1.62:.1f}畳",
                ha='center', va='center', fontsize=7, zorder=3
            )

        # Anchor label
        subplot.annotate(
            f"anchor\n({AX:.1f}, {AY:.1f})",
            xy=(AX, AY), xytext=(AX + 0.3, AY - 1.5),
            fontsize=6, color='#666',
            arrowprops=dict(arrowstyle='->', color='#999', lw=0.8)
        )

    out = 'floor_plan.png'
    plt.tight_layout()
    plt.savefig(out, dpi=150)
    print(f"\nSaved: {out}")


if __name__ == "__main__":
    main()

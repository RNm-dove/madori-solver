import math
import matplotlib.pyplot as plt
import matplotlib.patches as patches
import matplotlib.font_manager as fm
from ortools.sat.python import cp_model
from room_spec import RoomSpec

# Use IPAGothic for Japanese character support
_JP_FONT = fm.FontProperties(fname='/usr/share/fonts/opentype/ipafont-gothic/ipag.ttf')
plt.rcParams['font.family'] = _JP_FONT.get_name()


def main():
    model = cp_model.CpModel()

    # ── Inputs ────────────────────────────────────────────────────────────────
    grid_w    = 13   # 敷地幅 (m)
    grid_h    = 13   # 敷地奥行き (m)
    scale     = 10   # 0.1m単位（離散化）
    min_tsubo = 35   # 最小延床面積（坪）

    # 用途地域による法規制
    coverage_ratio   = 0.60   # 建蔽率
    floor_area_ratio = 1.50   # 容積率
    max_height_m     = 10.0   # 高さ制限 (m)

    # 部屋定義 — RoomSpec で統一
    # 廊下は指定しない — フットプリントから全室を引いた残余スペースが廊下になる
    rooms = [
        RoomSpec(name='genkan',  floors=1,      min_w_m=0.9, min_h_m=0.9, min_area_m2=1.65),
        RoomSpec(name='ldk',     floors=1,      min_w_m=3.0, min_h_m=3.0, min_area_m2=16.5, max_area_m2=30.0),
        RoomSpec(name='bath',    floors=1,      min_w_m=1.6, min_h_m=1.6, max_w_m=1.6, max_h_m=1.6),
        RoomSpec(name='laundry', floors=1,      min_w_m=1.5, min_h_m=1.5, min_area_m2=2.0),
        RoomSpec(name='toilet',  floors=[1, 2], min_w_m=0.8, min_h_m=1.0, min_area_m2=0.8),
        RoomSpec(name='bedroom', floors=2,      min_w_m=2.7, min_h_m=2.7, min_area_m2=7.4, max_aspect=1.5,
                 count=(1, 3)),
    ]

    # Multi-objective weights (all terms in grid units)
    #   south_facade : 採光 — maximize building width (south-facing wall)
    #   perimeter    : 建設コスト — minimize half-perimeter (width + depth)
    #   bedrooms     : 部屋数 — maximize bedroom count
    weights = dict(
        south_facade = 1,
        perimeter    = 1,
        bedrooms     = 150,
    )
    # ──────────────────────────────────────────────────────────────────────────

    site_w    = grid_w * scale   # units
    site_h    = grid_h * scale   # units
    site_area = site_w * site_h  # units²

    def u(m):   return math.ceil(m * scale)        # metres → units (ceiling)
    def u2(m2): return math.ceil(m2 * scale ** 2)  # m² → units² (ceiling)

    # (spec, floor_idx) のフラットリストを作成
    spec_entries = []
    for spec in rooms:
        for f in spec.floor_list:
            spec_entries.append((spec, f))

    num_floors = max(f for _, f in spec_entries)
    entries_by_floor = {}
    for f in range(1, num_floors + 1):
        entries_by_floor[f] = [(s, fi) for s, fi in spec_entries if fi == f]

    # Building footprint — shared across all floors (same anchor x, y)
    min_width = 3 * scale
    min_depth = 4 * scale
    width = model.NewIntVar(min_width, site_w, 'width')
    depth = model.NewIntVar(min_depth, site_h, 'depth')

    # Building position on site (anchor — same for all floors)
    ax = model.NewIntVar(0, site_w, 'ax')
    ay = model.NewIntVar(0, site_h, 'ay')

    # Height derived from num_floors; capped by height limit
    floor_height        = 27  # units (2.7m per floor)
    max_height_units    = math.floor(max_height_m * scale)
    building_height     = min(num_floors * floor_height, max_height_units)

    # 1. 建蔽率
    max_coverage_area = int(coverage_ratio * site_area)
    coverage_area = model.NewIntVar(0, max_coverage_area, 'coverage_area')
    model.AddMultiplicationEquality(coverage_area, [width, depth])
    model.Add(coverage_area <= max_coverage_area)

    # 2. 容積率
    max_total_floor_area = int(floor_area_ratio * site_area)
    total_floor_area = model.NewIntVar(0, max_total_floor_area, 'total_floor_area')
    model.Add(total_floor_area == coverage_area * num_floors)
    model.Add(total_floor_area <= max_total_floor_area)

    # 3. 最小延床面積（坪指定）
    tsubo_to_m2 = 3.30579
    min_floor_area_units = math.ceil(min_tsubo * tsubo_to_m2 * scale ** 2)
    model.Add(total_floor_area >= min_floor_area_units)

    # 4. Aspect ratio: no side more than 3× the other
    model.Add(3 * depth >= width)
    model.Add(3 * width >= depth)

    # 5. Building must fit within the site
    model.Add(ax + width <= site_w)
    model.Add(ay + depth <= site_h)

    # 6. Pack rooms per floor
    #    room_vars entry: (name, rx, ry, rw, rh, is_present_or_None)
    #      is_present = None    → fixed room (always present)
    #      is_present = BoolVar → optional room
    max_dim       = max(site_w, site_h)
    floors_vars   = []
    bedroom_bools = []

    for floor in range(1, num_floors + 1):
        x_intervals = []
        y_intervals = []
        room_vars   = []
        tag = f'f{floor}'

        for spec, _ in entries_by_floor[floor]:
            is_optional = spec.is_optional
            asp = round(spec.max_aspect * 10)  # e.g. 2.0→20, 1.5→15
            bools_for_spec = []

            for i in range(spec.count_max):
                # Instance name
                if spec.count_max == 1:
                    inst_name = spec.name
                    full = f'{spec.name}_{tag}'
                else:
                    inst_name = f'{spec.name}_{i + 1}'
                    full = f'{spec.name}_{i + 1}_{tag}'

                rx     = model.NewIntVar(0, max_dim, f'{full}_x')
                ry     = model.NewIntVar(0, max_dim, f'{full}_y')
                rw     = model.NewIntVar(u(spec.min_w_m), max_dim, f'{full}_w')
                rh     = model.NewIntVar(u(spec.min_h_m), max_dim, f'{full}_h')
                rx_end = model.NewIntVar(0, max_dim, f'{full}_x_end')
                ry_end = model.NewIntVar(0, max_dim, f'{full}_y_end')

                if is_optional:
                    is_present = model.NewBoolVar(f'{full}_present')
                    x_intervals.append(model.NewOptionalIntervalVar(
                        rx, rw, rx_end, is_present, f'{full}_xiv'))
                    y_intervals.append(model.NewOptionalIntervalVar(
                        ry, rh, ry_end, is_present, f'{full}_yiv'))
                    model.Add(rx_end <= width).OnlyEnforceIf(is_present)
                    model.Add(ry_end <= depth).OnlyEnforceIf(is_present)
                else:
                    is_present = None
                    x_intervals.append(model.NewIntervalVar(rx, rw, rx_end, f'{full}_xiv'))
                    y_intervals.append(model.NewIntervalVar(ry, rh, ry_end, f'{full}_yiv'))
                    model.Add(rx_end <= width)
                    model.Add(ry_end <= depth)

                # Width / height upper bounds
                if spec.max_w_m is not None:
                    model.Add(rw <= u(spec.max_w_m))
                if spec.max_h_m is not None:
                    model.Add(rh <= u(spec.max_h_m))

                # Area constraints
                if spec.min_area_m2 > 0 or spec.max_area_m2 is not None:
                    room_area = model.NewIntVar(0, max_dim ** 2, f'{full}_area')
                    model.AddMultiplicationEquality(room_area, [rw, rh])
                    if spec.min_area_m2 > 0:
                        if is_present is not None:
                            model.Add(room_area >= u2(spec.min_area_m2)).OnlyEnforceIf(is_present)
                        else:
                            model.Add(room_area >= u2(spec.min_area_m2))
                    if spec.max_area_m2 is not None:
                        model.Add(room_area <= u2(spec.max_area_m2))

                # Aspect ratio (unconditional — holds regardless of presence)
                model.Add(asp * rw >= 10 * rh)
                model.Add(asp * rh >= 10 * rw)

                if is_present is not None:
                    bools_for_spec.append(is_present)
                    if spec.name == 'bedroom':
                        bedroom_bools.append(is_present)

                room_vars.append((inst_name, rx, ry, rw, rh, is_present))

            # Count constraints for optional specs
            if bools_for_spec:
                model.Add(cp_model.LinearExpr.Sum(bools_for_spec) >= spec.count_min)

        model.AddNoOverlap2D(x_intervals, y_intervals)
        floors_vars.append(room_vars)

    # 7. Minimum bedroom count (enforced per-spec above; add global guard)
    if bedroom_bools:
        model.Add(cp_model.LinearExpr.Sum(bedroom_bools) >= 1)

    # 8. Multi-objective (all terms in grid units)
    #    + w_south  × width          (採光: south facade length)
    #    − w_perim  × (width+depth)  (建設コスト: half-perimeter)
    #    + w_rooms  × Σ bedrooms     (部屋数)
    half_perimeter = model.NewIntVar(0, site_w + site_h, 'half_perimeter')
    model.Add(half_perimeter == width + depth)

    model.Maximize(
        weights['south_facade'] * width
        - weights['perimeter']    * half_perimeter
        + weights['bedrooms']     * cp_model.LinearExpr.Sum(bedroom_bools)
    )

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
        n_beds   = sum(solver.BooleanValue(b) for b in bedroom_bools)
        W        = solver.Value(width) / scale
        D        = solver.Value(depth) / scale

        status_label = "最適解" if status == cp_model.OPTIMAL else "暫定解 (タイムアウト)"
        print(f"Solution found [{status_label}]:")
        print(f"  Objective: {solver.ObjectiveValue():.1f}  (best bound: {solver.BestObjectiveBound():.1f})")
        print(f"Width:           {W} m")
        print(f"Depth:           {D} m")
        print(f"Floors:          {num_floors}")
        print(f"Building height: {building_height / scale} m")
        print(f"Coverage area:   {cov_m2:.2f} m²  /  {to_tsubo(cov_m2):.2f} 坪  /  {to_jou(cov_m2):.1f} 畳")
        print(f"Total floor area:{total_m2:.2f} m²  /  {to_tsubo(total_m2):.2f} 坪  /  {to_jou(total_m2):.1f} 畳")
        print(f"\nObjective breakdown (weights: {weights}):")
        print(f"  採光  (south facade): {W} m  × {weights['south_facade']} = {W * weights['south_facade']:.0f}")
        print(f"  コスト (half-perim):  {W + D:.1f} m  × {weights['perimeter']} = {(W + D) * weights['perimeter']:.0f}  [penalty]")
        print(f"  部屋数 (bedrooms):    {n_beds}室  × {weights['bedrooms']} = {n_beds * weights['bedrooms']}")

        hallway_per_floor = []
        for f_idx, room_vars in enumerate(floors_vars):
            print(f"\n--- {f_idx + 1}F ---")
            print(f"{'Room':<12}  {'x':>5}  {'y':>5}  {'w':>5}  {'h':>5}  {'area':>8}  {'畳':>5}")
            print("-" * 58)
            room_total_m2 = 0.0
            for name, rx, ry, rw, rh, is_present in room_vars:
                if is_present is not None and not solver.BooleanValue(is_present):
                    continue
                x_m = solver.Value(rx) / scale
                y_m = solver.Value(ry) / scale
                w_m = solver.Value(rw) / scale
                h_m = solver.Value(rh) / scale
                area_m2 = w_m * h_m
                room_total_m2 += area_m2
                opt = '' if is_present is None else ' *'
                print(f"{name + opt:<12}  {x_m:>5.1f}  {y_m:>5.1f}  {w_m:>5.1f}  {h_m:>5.1f}  {area_m2:>6.2f}m²  {to_jou(area_m2):>4.1f}")
            hallway_m2 = cov_m2 - room_total_m2
            hallway_per_floor.append(hallway_m2)
            print(f"{'廊下':<12}  {'(残余)':<28}  {hallway_m2:>6.2f}m²  {to_jou(hallway_m2):>4.1f}")

        visualize(solver, ax, ay, width, depth, floors_vars, scale, grid_w, grid_h,
                  building_height, cov_m2, total_m2, n_beds, weights,
                  hallway_per_floor)
    else:
        print("No solution found.")


ROOM_COLORS = {
    'genkan':    '#AED6F1',
    'ldk':       '#A9DFBF',
    'bath':      '#D7BDE2',
    'laundry':   '#A8D8EA',
    'toilet':    '#FAD7A0',
    'bedroom_1': '#F9E79F',
    'bedroom_2': '#FDEBD0',
    'bedroom_3': '#FADBD8',
}


def room_color(name):
    """Look up color by exact name, then by base name (before last '_')."""
    return ROOM_COLORS.get(name) or ROOM_COLORS.get(name.rsplit('_', 1)[0], '#EAECEE')


def visualize(solver, ax_var, ay_var, width, depth, floors_vars, scale, grid_w, grid_h,
              building_height, cov_m2, total_m2, n_beds, weights,
              hallway_per_floor):
    AX = solver.Value(ax_var) / scale
    AY = solver.Value(ay_var) / scale
    W  = solver.Value(width)  / scale
    D  = solver.Value(depth)  / scale
    SW = grid_w   # site width (m)
    SH = grid_h   # site height (m)
    num_floors = len(floors_vars)

    fig, axes = plt.subplots(1, num_floors,
                             figsize=(5 * num_floors, 5 + 1.5),
                             squeeze=False)

    fig.suptitle(
        f"建物 {W:.1f}m × {D:.1f}m  {num_floors}F  h={building_height / scale:.1f}m   "
        f"建築面積 {cov_m2:.1f}m²  延床 {total_m2:.1f}m²  寝室 {n_beds}室\n"
        f"weights — 採光:{weights['south_facade']}  コスト:{weights['perimeter']}  部屋数:{weights['bedrooms']}",
        fontsize=10
    )

    for f_idx, room_vars in enumerate(floors_vars):
        subplot = axes[0][f_idx]
        subplot.set_title(f"{f_idx + 1}F", fontsize=10)
        subplot.set_xlim(-0.5, SW + 0.5)
        subplot.set_ylim(-0.5, SH + 0.5)
        subplot.set_aspect('equal')
        subplot.set_xlabel('x (m)')
        subplot.set_ylabel('y (m)')
        subplot.grid(True, linestyle=':', linewidth=0.4, alpha=0.4)
        subplot.set_xticks(range(SW + 1))
        subplot.set_yticks(range(SH + 1))

        subplot.add_patch(patches.Rectangle(
            (0, 0), SW, SH, linewidth=2, edgecolor='#333',
            facecolor='#F0F0E8', zorder=0
        ))
        subplot.add_patch(patches.Rectangle(
            (AX, AY), W, D, linewidth=2, edgecolor='black',
            facecolor='#FDFEFE', zorder=1
        ))

        for name, rx, ry, rw, rh, is_present in room_vars:
            if is_present is not None and not solver.BooleanValue(is_present):
                continue
            x_m = AX + solver.Value(rx) / scale
            y_m = AY + solver.Value(ry) / scale
            w_m = solver.Value(rw) / scale
            h_m = solver.Value(rh) / scale
            color = room_color(name)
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

        # Hallway label (residual space inside footprint)
        hw_m2 = hallway_per_floor[f_idx]
        subplot.text(
            AX + W / 2, AY + D - 0.3,
            f"廊下 {hw_m2:.1f}m² / {hw_m2 / 1.62:.1f}畳",
            ha='center', va='top', fontsize=7, color='#888', style='italic',
            zorder=3
        )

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

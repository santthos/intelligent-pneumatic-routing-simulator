from logic.path_finder import find_path
from logic.pressure_simulation import start_compression, start_vehicle_refuel, stop_simulation

def simulation_step(
    simulation_running,
    zone_configs,
    tank_max_pressures,
    tank_pressures,
    vehicle_pressures,
    active_timers,
    active_connections,
    tank_buttons,
    row_label_buttons,
    handle_select_click,
    update_valve_colors,
    current_color_idx,
    path_id_counter,
    overlay,
    tank_pressure_labels,
    vehicle_pressure_labels,
    next_vehicle_buttons,
    compress_rate_input,
    refuel_rate_input,
    vehicle_rate_input,
    remove_existing_connection,
):
    """
    Run one simulation step for the Smart Bank Simulator.
    Arguments:
        simulation_running: bool
        zone_configs: list of dicts for pressure zones
        tank_max_pressures: list of floats
        tank_pressures: list of floats
        vehicle_pressures: dict
        active_timers: dict
        active_connections: set
        tank_buttons: list of SelectButton
        row_label_buttons: list of SelectButton
        handle_select_click: function
        update_valve_colors: function
        current_color_idx: int
        path_id_counter: int
        overlay: PathOverlay
        tank_pressure_labels: list of QLabel
        vehicle_pressure_labels: dict
        next_vehicle_buttons: dict
        compress_rate_input, refuel_rate_input, vehicle_rate_input: QLineEdit
        remove_existing_connection: function
    """
    if not simulation_running:
        return
    zone_configs.sort(key=lambda z: z['priority'])
    tank_labels = [f"T{i+1}" for i in range(4)]
    hy_labels = ["Hy1", "Hy2"]
    compressor_labels = ["Hi", "Lo"]

    # --- 1. Refueling: always prioritized, both Hy1 and Hy2 can refuel simultaneously ---
    # Only allow refueling if there is at least one tank with >= 800 bar
    tanks_with_800 = [i for i, p in enumerate(tank_pressures) if p >= 800]
    used_tanks = set()
    if tanks_with_800:
        refuel_assignments = []
        # Track tanks already in use by other refuelers or by compression
        tanks_in_use = set(used_tanks)
        for hy in hy_labels:
            vehicle_p = vehicle_pressures[hy]
            if vehicle_p >= 700:
                continue
            # Only assign a new refuel if there is no active connection or timer for this vehicle
            if any((tank_labels[i], hy) in active_timers or (tank_labels[i], hy) in active_connections for i in range(4)):
                continue
            # Find all tanks with at least 100 bar above vehicle pressure and not already used for refueling or by the other refueler
            valid = []
            for i, p in enumerate(tank_pressures):
                if p >= vehicle_p + 100 and (tank_labels[i], hy) not in active_timers and (tank_labels[i], hy) not in active_connections and i not in tanks_in_use:
                    # If this tank is being compressed into, stop compression so refueling can proceed
                    for compressor in compressor_labels:
                        if (compressor, tank_labels[i]) in active_timers or (compressor, tank_labels[i]) in active_connections:
                            remove_existing_connection(compressor, tank_labels[i])
                    valid.append(i)
            if valid:
                # Pick the tank with the lowest pressure above vehicle pressure
                tank_idx = min(valid, key=lambda i: tank_pressures[i])
                refuel_assignments.append((tank_idx, hy))
                used_tanks.add(tank_idx)
                tanks_in_use.add(tank_idx)
        # Assign refueling paths
        for tank_idx, hy in refuel_assignments:
            tank_label = tank_labels[tank_idx]
            for i2 in range(4):
                other_label = tank_labels[i2]
                if (other_label, hy) in active_connections or (other_label, hy) in active_timers:
                    remove_existing_connection(other_label, hy)
            if (tank_label, hy) not in active_timers and (tank_label, hy) not in active_connections:
                tank_btn = tank_buttons[tank_idx]
                hy_btn = next(b for b in row_label_buttons if b.text() == hy)
                tank_btn.setChecked(True)
                handle_select_click(tank_btn)
                hy_btn.setChecked(True)
                handle_select_click(hy_btn)

    # --- 2. Compression: maximize parallelism, allow both Hi and Lo for 1000 bar tanks, but prioritize Hi if Lo can be used elsewhere ---
    used_compressors = set()
    used_tanks_compression = set()
    # First, try to use Hi for 1000 bar tanks if Lo can be used elsewhere
    for i, p in enumerate(tank_pressures):
        max_p = tank_max_pressures[i]
        if max_p > 950 and i not in used_tanks and i not in used_tanks_compression:
            high_zone = next(z for z in zone_configs if z['name'] == 'High')
            if p < high_zone['max']:
                # Prefer Hi if available, but allow Lo if Hi is busy
                hi_free = ("Hi", tank_labels[i]) not in active_timers and ("Hi", tank_labels[i]) not in active_connections and "Hi" not in used_compressors
                lo_free = ("Lo", tank_labels[i]) not in active_timers and ("Lo", tank_labels[i]) not in active_connections and "Lo" not in used_compressors
                if hi_free:
                    comp_btn = next(b for b in row_label_buttons if b.text() == "Hi")
                    tank_btn = tank_buttons[i]
                    comp_btn.setChecked(True)
                    handle_select_click(comp_btn)
                    tank_btn.setChecked(True)
                    handle_select_click(tank_btn)
                    used_compressors.add("Hi")
                    used_tanks_compression.add(i)
                elif lo_free:
                    comp_btn = next(b for b in row_label_buttons if b.text() == "Lo")
                    tank_btn = tank_buttons[i]
                    comp_btn.setChecked(True)
                    handle_select_click(comp_btn)
                    tank_btn.setChecked(True)
                    handle_select_click(tank_btn)
                    used_compressors.add("Lo")
                    used_tanks_compression.add(i)
    # Lo: use on 500 bar tanks, only if current pressure is below 500
    for i, p in enumerate(tank_pressures):
        max_p = tank_max_pressures[i]
        if max_p <= 500 and p < 500 and ("Lo", tank_labels[i]) not in active_timers and ("Lo", tank_labels[i]) not in active_connections and i not in used_tanks and i not in used_tanks_compression:
            mid_zone = next(z for z in zone_configs if z['name'] == 'Mid')
            if p < mid_zone['max']:
                comp_btn = next(b for b in row_label_buttons if b.text() == "Lo")
                tank_btn = tank_buttons[i]
                comp_btn.setChecked(True)
                handle_select_click(comp_btn)
                tank_btn.setChecked(True)
                handle_select_click(tank_btn)
                used_compressors.add("Lo")
                used_tanks_compression.add(i)
    # Low zone: any tank, use any available compressor, maximize parallelism
    low_zone = next(z for z in zone_configs if z['name'] == 'Low')
    for i, p in enumerate(tank_pressures):
        if i in used_tanks or i in used_tanks_compression:
            continue
        max_p = tank_max_pressures[i]
        if p < low_zone['max']:
            for compressor in compressor_labels:
                if (compressor, tank_labels[i]) not in active_timers and (compressor, tank_labels[i]) not in active_connections and compressor not in used_compressors:
                    comp_btn = next(b for b in row_label_buttons if b.text() == compressor)
                    tank_btn = tank_buttons[i]
                    comp_btn.setChecked(True)
                    handle_select_click(comp_btn)
                    tank_btn.setChecked(True)
                    handle_select_click(tank_btn)
                    used_compressors.add(compressor)
                    used_tanks_compression.add(i)
                    break
    # After all zones are at max, fill all tanks to their max in parallel
    all_zones_achieved = all(
        any(tank_pressures[i] >= z['max'] and tank_max_pressures[i] >= z['max']
            for i in range(4))
        for z in zone_configs
    )
    if all_zones_achieved:
        for i in range(4):
            if tank_pressures[i] < tank_max_pressures[i] and i not in used_tanks and i not in used_tanks_compression:
                if tank_max_pressures[i] > 950:
                    if ("Hi", tank_labels[i]) not in active_timers and ("Hi", tank_labels[i]) not in active_connections:
                        comp_btn = next(b for b in row_label_buttons if b.text() == "Hi")
                        tank_btn = tank_buttons[i]
                        comp_btn.setChecked(True)
                        handle_select_click(comp_btn)
                        tank_btn.setChecked(True)
                        handle_select_click(tank_btn)
                elif tank_max_pressures[i] <= 500:
                    if ("Lo", tank_labels[i]) not in active_timers and ("Lo", tank_labels[i]) not in active_connections:
                        comp_btn = next(b for b in row_label_buttons if b.text() == "Lo")
                        tank_btn = tank_buttons[i]
                        comp_btn.setChecked(True)
                        handle_select_click(comp_btn)
                        tank_btn.setChecked(True)
                        handle_select_click(tank_btn)
                else:
                    for compressor in compressor_labels:
                        if (compressor, tank_labels[i]) not in active_timers and (compressor, tank_labels[i]) not in active_connections:
                            comp_btn = next(b for b in row_label_buttons if b.text() == compressor)
                            tank_btn = tank_buttons[i]
                            comp_btn.setChecked(True)
                            handle_select_click(comp_btn)
                            tank_btn.setChecked(True)
                            handle_select_click(tank_btn)
                            break
    update_valve_colors()
    return 
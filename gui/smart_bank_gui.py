from PyQt6.QtWidgets import QWidget, QVBoxLayout, QGridLayout, QPushButton, QLineEdit, QLabel, QFormLayout, QSpinBox, QHBoxLayout
from PyQt6.QtGui import QColor
from PyQt6.QtCore import Qt, QTimer, QPoint
from .valve_button import ValveButton
from .path_overlay import PathOverlay
from .select_button import SelectButton
from logic.event_handlers import handle_select_click
from logic.path_finder import find_path
from logic.pressure_simulation import start_compression, start_vehicle_refuel, stop_simulation
from logic.simulation_step import simulation_step

class SmartBankGUI(QWidget):
    COLORS = [QColor("orange"), QColor("orchid"), QColor("steelblue"), QColor("olive"), QColor("teal")]

    def __init__(self):
        super().__init__()
        self.setWindowTitle("Smart Bank Controller")
        self.setFixedSize(410, 650)

        self.valve_buttons = []
        self.selected_buttons = []
        self.current_color_idx = 0
        self.path_id_counter = 0
        self.start_coord = None
        self.end_coord = None
        self.tank_pressures = [0] * 4
        self.active_timers = {}  # Map (input_label, output_label) to QTimer
        self.active_connections = set()  # Track logical connections (tank_label, hy_label)
        self.vehicle_pressures = {"Hy1": 0, "Hy2": 0}  # Initialize here for linter
        self.simulation_running = False
        self.simulation_timer = QTimer(self)
        self.simulation_timer.timeout.connect(self.run_simulation_step)
        self.simulate_btn = None  # Will be set in init_ui
        self.path_map = {}  # path_id -> (path_points, color)
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout(self)
        self.grid = QGridLayout()

        row_labels = ["Recirc", "Hy1", "Hy2", "Lo", "Hi", "Bypass"]
        num_rows = len(row_labels)
        num_cols = 4
        extra_col_offset = 2  # 1 for label, 4 for valves, 1 for moved button, 1 for vehicle widgets

        self.row_label_buttons = []
        self.vehicle_pressure_labels = {}
        self.next_vehicle_buttons = {}
        for i, label in enumerate(row_labels):
            btn = SelectButton(label, (i, -1))
            btn.clicked.connect(lambda checked, b=btn: handle_select_click(self, b))
            if label in ["Recirc", "Hy1", "Hy2"]:
                # Move to the right side, after the last valve column
                self.grid.addWidget(btn, i, num_cols + 1)
                self.row_label_buttons.append(btn)
                # For Hy1 and Hy2, add vehicle pressure label and next vehicle button
                if label in ["Hy1", "Hy2"]:
                    pressure_label = QLabel("0 BAR")
                    pressure_label.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
                    pressure_label.setFixedWidth(70)
                    self.grid.addWidget(pressure_label, i, num_cols + 2)
                    self.vehicle_pressure_labels[label] = pressure_label

                    next_btn = QPushButton("Next")
                    next_btn.setFixedWidth(30)
                    self.grid.addWidget(next_btn, i, num_cols + 3)
                    self.next_vehicle_buttons[label] = next_btn
                    # Connect next button to reset vehicle pressure
                    def make_next_callback(hy_label):
                        def next_vehicle():
                            self.vehicle_pressures[hy_label] = 0
                            self.vehicle_pressure_labels[hy_label].setText("0 BAR")
                            # Revert Next button color
                            self.next_vehicle_buttons[hy_label].setStyleSheet("")
                            tank_labels = [f"T{i+1}" for i in range(4)]
                            for (tank_label, hy) in list(self.active_connections):
                                if hy == hy_label:
                                    tank_idx = int(tank_label[1]) - 1
                                    timer = self.active_timers.pop((tank_label, hy_label), None)
                                    stop_simulation(timer)
                                    def next_on_update(new_tank, new_vehicle):
                                        self.tank_pressure_labels[tank_idx].setText(f"{new_tank:.0f} BAR")
                                        self.vehicle_pressure_labels[hy_label].setText(f"{new_vehicle} BAR")
                                        if new_vehicle >= 700:
                                            self.next_vehicle_buttons[hy_label].setStyleSheet("background-color: green; color: white;")
                                        else:
                                            self.next_vehicle_buttons[hy_label].setStyleSheet("")
                                    def next_on_complete():
                                        timer = self.active_timers.pop((tank_label, hy_label), None)
                                        stop_simulation(timer)
                                    new_timer = start_vehicle_refuel(self.tank_pressures, tank_idx, self.vehicle_pressures, hy_label, float(self.refuel_rate_input.text()), float(self.vehicle_rate_input.text()), next_on_update, next_on_complete, parent=self)
                                    self.active_timers[(tank_label, hy_label)] = new_timer
                        return next_vehicle
                    next_btn.clicked.connect(make_next_callback(label))
            else:
                # Keep other labels (Lo, Hi, Bypass) on the left
                self.grid.addWidget(btn, i, 0)
                self.row_label_buttons.append(btn)

        for row in range(num_rows):
            row_buttons = []
            for col in range(num_cols):
                btn = ValveButton(row, col)
                self.grid.addWidget(btn, row, col + 1)
                row_buttons.append(btn)
            self.valve_buttons.append(row_buttons)

        self.tank_buttons = []
        self.tank_pressure_labels = []

        for col in range(num_cols):
            btn = SelectButton(f"T{col+1}", (num_rows, col))
            btn.clicked.connect(lambda checked, b=btn: handle_select_click(self, b))
            self.grid.addWidget(btn, num_rows, col + 1)
            self.tank_buttons.append(btn)

            pressure_label = QLabel("0 BAR")
            pressure_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.grid.addWidget(pressure_label, num_rows + 1, col + 1)  # below tank buttons
            self.tank_pressure_labels.append(pressure_label)

        layout.addLayout(self.grid)

        layout.addWidget(QLabel("<b>Pressure Zone Configuration:</b>"))

        zone_layout = QGridLayout()
        zone_layout.addWidget(QLabel("Zone"), 0, 0)
        zone_layout.addWidget(QLabel("Min (BAR)"), 0, 1)
        zone_layout.addWidget(QLabel("Max (BAR)"), 0, 2)
        zone_layout.addWidget(QLabel("Priority"), 0, 3)

        self.low_zone_min = QLineEdit("100")
        self.low_zone_max = QLineEdit("300")
        self.low_zone_priority = QSpinBox()
        self.low_zone_priority.setRange(1, 3)
        self.low_zone_priority.setValue(1)

        self.mid_zone_min = QLineEdit("300")
        self.mid_zone_max = QLineEdit("500")
        self.mid_zone_priority = QSpinBox()
        self.mid_zone_priority.setRange(1, 3)
        self.mid_zone_priority.setValue(2)

        self.high_zone_min = QLineEdit("500")
        self.high_zone_max = QLineEdit("950")
        self.high_zone_priority = QSpinBox()
        self.high_zone_priority.setRange(1, 3)
        self.high_zone_priority.setValue(3)

        zone_layout.addWidget(QLabel("Low"), 1, 0)
        zone_layout.addWidget(self.low_zone_min, 1, 1)
        zone_layout.addWidget(self.low_zone_max, 1, 2)
        zone_layout.addWidget(self.low_zone_priority, 3, 3)

        zone_layout.addWidget(QLabel("Mid"), 2, 0)
        zone_layout.addWidget(self.mid_zone_min, 2, 1)
        zone_layout.addWidget(self.mid_zone_max, 2, 2)
        zone_layout.addWidget(self.mid_zone_priority, 2, 3)

        zone_layout.addWidget(QLabel("High"), 3, 0)
        zone_layout.addWidget(self.high_zone_min, 3, 1)
        zone_layout.addWidget(self.high_zone_max, 3, 2)
        zone_layout.addWidget(self.high_zone_priority, 1, 3)

        layout.addLayout(zone_layout)

        # --- Simulation config ---
        layout.addWidget(QLabel("<b>Simulation Configuration:</b>"))
        sim_row = QHBoxLayout()
        self.refuel_rate_input = QLineEdit("10")  # BAR/s
        self.compress_rate_input = QLineEdit("50")  # BAR/s
        self.vehicle_rate_input = QLineEdit("100")  # BAR/s
        sim_row.addWidget(QLabel("Refueling Rate (BAR/s):"))
        sim_row.addWidget(self.refuel_rate_input)
        sim_row.addSpacing(10)
        sim_row.addWidget(QLabel("Compression Rate (BAR/s):"))
        sim_row.addWidget(self.compress_rate_input)
        sim_row.addSpacing(10)
        sim_row.addWidget(QLabel("Vehicle Rate (BAR/s):"))
        sim_row.addWidget(self.vehicle_rate_input)
        layout.addLayout(sim_row)

        # Tank max pressures
        self.tank_max_pressures = []
        tank_row1 = QHBoxLayout()
        tank_row2 = QHBoxLayout()
        tank1_input = QLineEdit("500")
        tank2_input = QLineEdit("500")
        tank3_input = QLineEdit("1000")
        tank4_input = QLineEdit("1000")
        self.tank_max_pressures.extend([tank1_input, tank2_input, tank3_input, tank4_input])
        tank_row1.addWidget(QLabel("Tank 1 Max Pressure (BAR):"))
        tank_row1.addWidget(tank1_input)
        tank_row1.addSpacing(10)
        tank_row1.addWidget(QLabel("Tank 2 Max Pressure (BAR):"))
        tank_row1.addWidget(tank2_input)
        tank_row2.addWidget(QLabel("Tank 3 Max Pressure (BAR):"))
        tank_row2.addWidget(tank3_input)
        tank_row2.addSpacing(10)
        tank_row2.addWidget(QLabel("Tank 4 Max Pressure (BAR):"))
        tank_row2.addWidget(tank4_input)
        layout.addLayout(tank_row1)
        layout.addLayout(tank_row2)

        btn_layout = QHBoxLayout()

        reset_btn = QPushButton("Reset Paths")
        reset_btn.clicked.connect(self.reset_paths)

        simulate_btn = QPushButton("Simulate")
        simulate_btn.setCheckable(True)
        simulate_btn.clicked.connect(self.toggle_simulation)
        self.simulate_btn = simulate_btn  # Store reference for later

        btn_layout.addWidget(reset_btn)
        btn_layout.addWidget(simulate_btn)

        layout.addLayout(btn_layout)

        self.overlay = PathOverlay(self)
        self.overlay.resize(self.size())
        # Ensure overlay is above valve buttons but below label buttons
        self.overlay.raise_()
        for btn in self.row_label_buttons + self.tank_buttons:
            btn.raise_()

    def resizeEvent(self, event):
        self.overlay.resize(self.size())

    def get_label_from_coord(self, coord):
        r, c = coord
        num_rows = len(self.valve_buttons)
        if c == -1:
            # Row labels (e.g. Hy1, Hi)
            return self.row_label_buttons[r].text()
        elif r == num_rows:
            # Tank labels T1..T4
            return self.tank_buttons[c].text()
        else:
            return None  # Valve buttons have no label

    def flash_buttons(self, buttons):
        for b in buttons:
            b.setStyleSheet("background-color: red; color: white;")

        def restore_styles():
            for b in buttons:
                # Restore the path color if the button is part of an active path
                if hasattr(b, 'current_path_color') and b.current_path_color:
                    b.setStyleSheet(f"background-color: {b.current_path_color.name()};")
                elif hasattr(b, 'paths') and b.paths:
                    # Use the color of the first path
                    path_id = next(iter(b.paths))
                    color = self.COLORS[path_id % len(self.COLORS)]
                    b.setStyleSheet(f"background-color: {color.name()};")
                else:
                    b.setStyleSheet("background-color: grey;")
            self.update_valve_colors()

        QTimer.singleShot(500, restore_styles)

    def add_path(self, path_coords, start_btn, end_btn):
        color = self.COLORS[self.current_color_idx]
        path_id = self.path_id_counter
        self.path_id_counter += 1
        self.current_color_idx = (self.current_color_idx + 1) % len(self.COLORS)

        for r, c in path_coords:
            self.valve_buttons[r][c].paths.add(path_id)
        self.update_valve_colors()

        start_btn.current_path_color = color
        end_btn.current_path_color = color
        start_btn.update_color()
        end_btn.update_color()

        start_center = self.button_center_from_coord(start_btn.coord)
        end_center = self.button_center_from_coord(end_btn.coord)

        path_points = [start_center]
        for r, c in path_coords:
            valve_center = self.button_center(self.valve_buttons[r][c])
            path_points.append(valve_center)
        path_points.append(end_center)

        self.path_map[path_id] = (path_points, color)
        self.overlay.add_path(path_id, path_points, color)

        # Track logical connections for tank <-> Hy1/Hy2 and tank <-> compressor
        start_label = self.get_label_from_coord(start_btn.coord)
        end_label = self.get_label_from_coord(end_btn.coord)
        tank_labels = [f"T{i+1}" for i in range(4)]
        hy_labels = ["Hy1", "Hy2"]
        compressor_labels = ["Hi", "Lo"]
        if (start_label in tank_labels and end_label in hy_labels):
            self.active_connections.add((start_label, end_label))
        elif (end_label in tank_labels and start_label in hy_labels):
            self.active_connections.add((end_label, start_label))
        elif (start_label in tank_labels and end_label in compressor_labels):
            self.active_connections.add((start_label, end_label))
        elif (end_label in tank_labels and start_label in compressor_labels):
            self.active_connections.add((end_label, start_label))

    def update_valve_colors(self):
        for row in self.valve_buttons:
            for btn in row:
                if btn.paths:
                    path_id = next(iter(btn.paths))
                    color = self.COLORS[path_id % len(self.COLORS)]
                    btn.setStyleSheet(f"background-color: {color.name()};")
                else:
                    btn.setStyleSheet("background-color: grey;")

    def button_center(self, btn):
        return btn.mapTo(self, btn.rect().center())

    def button_center_from_coord(self, coord):
        r, c = coord
        num_rows = len(self.valve_buttons)

        if c == -1:
            return self.row_label_buttons[r].mapTo(self, self.row_label_buttons[r].rect().center())
        elif r == num_rows:
            return self.tank_buttons[c].mapTo(self, self.tank_buttons[c].rect().center())
        else:
            return self.valve_buttons[r][c].mapTo(self, self.valve_buttons[r][c].rect().center())

    def get_coord_from_label(self, label):
        tank_labels = [f"T{i+1}" for i in range(4)]
        hy_labels = ["Hy1", "Hy2"]
        row_labels = ["Recirc", "Hy1", "Hy2", "Lo", "Hi", "Bypass"]
        num_rows = len(self.valve_buttons)
        if label in tank_labels:
            idx = tank_labels.index(label)
            return (num_rows, idx)
        elif label in row_labels:
            idx = row_labels.index(label)
            return (idx, -1)
        return None

    def remove_existing_connection(self, input_label, output_label):
        # Remove from active_connections
        if (input_label, output_label) in self.active_connections:
            self.active_connections.remove((input_label, output_label))
        if (output_label, input_label) in self.active_connections:
            self.active_connections.remove((output_label, input_label))

        # Stop and remove timer
        timer = self.active_timers.pop((input_label, output_label), None)
        if timer:
            stop_simulation(timer)
        timer = self.active_timers.pop((output_label, input_label), None)
        if timer:
            stop_simulation(timer)

        # Find the path_id for this connection
        start_center = self.button_center_from_coord(self.get_coord_from_label(input_label))
        end_center = self.button_center_from_coord(self.get_coord_from_label(output_label))
        path_id_to_remove = None
        for pid, (path_points, color) in self.path_map.items():
            if (path_points[0] == start_center and path_points[-1] == end_center) or \
               (path_points[0] == end_center and path_points[-1] == start_center):
                path_id_to_remove = pid
                break
        if path_id_to_remove is not None:
            self.overlay.remove_path(path_id_to_remove)
            del self.path_map[path_id_to_remove]
            for row in self.valve_buttons:
                for btn in row:
                    if path_id_to_remove in btn.paths:
                        btn.paths.remove(path_id_to_remove)
            self.update_valve_colors()

    def toggle_simulation(self):
        if not self.simulation_running:
            self.simulation_running = True
            if self.simulate_btn is not None:
                self.simulate_btn.setText("Stop Simulation")
            self.simulation_timer.start(100)  # Run simulation step every 100ms
        else:
            self.simulation_running = False
            if self.simulate_btn is not None:
                self.simulate_btn.setText("Simulate")
            self.simulation_timer.stop()

    def run_simulation_step(self):
        # Prepare arguments and call the new simulation_step function
        zone_configs = [
            {
                'name': 'Low',
                'min': float(self.low_zone_min.text()),
                'max': float(self.low_zone_max.text()),
                'priority': self.low_zone_priority.value(),
            },
            {
                'name': 'Mid',
                'min': float(self.mid_zone_min.text()),
                'max': float(self.mid_zone_max.text()),
                'priority': self.mid_zone_priority.value(),
            },
            {
                'name': 'High',
                'min': float(self.high_zone_min.text()),
                'max': float(self.high_zone_max.text()),
                'priority': self.high_zone_priority.value(),
            },
        ]
        simulation_step(
            self.simulation_running,
            zone_configs,
            [float(t.text()) for t in self.tank_max_pressures],
            self.tank_pressures,
            self.vehicle_pressures,
            self.active_timers,
            self.active_connections,
            self.tank_buttons,
            self.row_label_buttons,
            lambda btn: handle_select_click(self, btn),
            self.update_valve_colors,
            self.current_color_idx,
            self.path_id_counter,
            self.overlay,
            self.tank_pressure_labels,
            self.vehicle_pressure_labels,
            self.next_vehicle_buttons,
            self.compress_rate_input,
            self.refuel_rate_input,
            self.vehicle_rate_input,
            self.remove_existing_connection,
        )

    def reset_paths(self):
        self.simulation_running = False
        self.simulation_timer.stop()
        if self.simulate_btn is not None:
            self.simulate_btn.setChecked(False)
            self.simulate_btn.setText("Simulate")
        self.overlay.paths.clear()
        self.overlay.update()
        for row in self.valve_buttons:
            for btn in row:
                btn.paths.clear()
                btn.setStyleSheet("background-color: grey;")
        for btn in self.row_label_buttons + self.tank_buttons:
            btn.current_path_color = None
            btn.update_color()
        self.selected_buttons.clear()
        self.current_color_idx = 0
        self.path_id_counter = 0
        self.start_coord = None
        self.end_coord = None
        for t in self.active_timers.values():
            stop_simulation(t)
        self.active_timers.clear()
        self.active_connections.clear() 
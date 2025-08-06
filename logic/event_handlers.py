from PyQt6.QtWidgets import QPushButton
from .path_finder import find_path
from .pressure_simulation import start_compression, start_vehicle_refuel, stop_simulation

def handle_select_click(self, btn=None):
    if btn is None:
        btn = self.sender()
    if isinstance(btn, QPushButton) and btn.isChecked():
        if btn not in self.selected_buttons and len(self.selected_buttons) < 2:
            self.selected_buttons.append(btn)
        if len(self.selected_buttons) == 2:
            try:
                start_btn, end_btn = self.selected_buttons
                self.start_coord = start_btn.coord
                self.end_coord = end_btn.coord

                path_coords = find_path(self.start_coord, self.end_coord, self.valve_buttons)
                if path_coords:
                    start_label = self.get_label_from_coord(self.start_coord)
                    end_label = self.get_label_from_coord(self.end_coord)
                    input_label, output_label = start_label, end_label
                    compressor_labels = ["Hi", "Lo"]
                    tank_labels = [f"T{i+1}" for i in range(4)]
                    hy_labels = ["Hy1", "Hy2"]
                    if (start_label in hy_labels and end_label in tank_labels) or (start_label in tank_labels and end_label in hy_labels):
                        if start_label in tank_labels:
                            input_label, output_label = start_label, end_label
                        else:
                            input_label, output_label = end_label, start_label
                    elif (start_label in compressor_labels and end_label in tank_labels) or (start_label in tank_labels and end_label in compressor_labels):
                        if start_label in compressor_labels:
                            input_label, output_label = start_label, end_label
                        else:
                            input_label, output_label = end_label, start_label

                    # --- Prevent multiple tanks to one compressor and one dispenser to multiple tanks ---
                    # For compressor connections: only one tank per compressor
                    if (input_label in compressor_labels and output_label in tank_labels) or (input_label in tank_labels and output_label in compressor_labels):
                        compressor = input_label if input_label in compressor_labels else output_label
                        # If any active connection uses this compressor, block
                        for (active_in, active_out) in self.active_connections:
                            if compressor in (active_in, active_out):
                                self.flash_buttons(self.selected_buttons)
                                return
                    # For dispenser connections: only one tank per dispenser, and one dispenser per tank
                    if (input_label in tank_labels and output_label in hy_labels) or (input_label in hy_labels and output_label in tank_labels):
                        tank = input_label if input_label in tank_labels else output_label
                        dispenser = input_label if input_label in hy_labels else output_label
                        for (active_tank, active_disp) in self.active_connections:
                            if dispenser == active_disp or tank == active_tank:
                                self.flash_buttons(self.selected_buttons)
                                return

                    for (active_in, active_out) in self.active_timers.keys():
                        if input_label in (active_in, active_out) or output_label in (active_in, active_out):
                            self.flash_buttons(self.selected_buttons)
                            return

                    self.add_path(path_coords, start_btn, end_btn)

                    compress_rate = float(self.compress_rate_input.text())
                    refuel_rate = float(self.refuel_rate_input.text())
                    vehicle_rate = float(self.vehicle_rate_input.text())
                    tank_max_pressures = [t.text() for t in self.tank_max_pressures]

                    def get_tank_idx(label):
                        if label and label.startswith("T"):
                            return int(label[1]) - 1
                        return None

                    # Use pressure_simulation.py for timers
                    if (input_label in compressor_labels and output_label in tank_labels):
                        tank_idx = get_tank_idx(output_label)
                        compressor = input_label
                        if tank_idx is not None:
                            max_pressure = float(tank_max_pressures[tank_idx])
                            if compressor == "Lo":
                                max_pressure = min(max_pressure, 500)
                            def compression_on_update(new_pressure):
                                self.tank_pressure_labels[tank_idx].setText(f"{new_pressure:.0f} BAR")
                            def compression_on_complete():
                                timer = self.active_timers.pop((input_label, output_label), None)
                                stop_simulation(timer)
                                self.remove_existing_connection(input_label, output_label)
                            timer = start_compression(self.tank_pressures, tank_idx, max_pressure, compress_rate, compression_on_update, compression_on_complete, parent=self)
                            self.active_timers[(input_label, output_label)] = timer

                    elif (input_label in tank_labels and output_label in hy_labels):
                        tank_idx = get_tank_idx(input_label)
                        hy_label = output_label
                        if tank_idx is not None and hy_label in hy_labels:
                            def refuel_on_update(new_tank, new_vehicle):
                                self.tank_pressure_labels[tank_idx].setText(f"{new_tank:.0f} BAR")
                                self.vehicle_pressure_labels[hy_label].setText(f"{new_vehicle} BAR")
                                # Turn Next button green if vehicle is full
                                if new_vehicle >= 700:
                                    self.next_vehicle_buttons[hy_label].setStyleSheet("background-color: green; color: white;")
                                else:
                                    self.next_vehicle_buttons[hy_label].setStyleSheet("")
                            def refuel_on_complete():
                                timer = self.active_timers.pop((input_label, output_label), None)
                                stop_simulation(timer)
                                self.remove_existing_connection(input_label, output_label)
                            timer = start_vehicle_refuel(self.tank_pressures, tank_idx, self.vehicle_pressures, hy_label, refuel_rate, vehicle_rate, refuel_on_update, refuel_on_complete, parent=self)
                            self.active_timers[(input_label, output_label)] = timer

                else:
                    self.flash_buttons(self.selected_buttons)
            finally:
                for b in self.selected_buttons:
                    b.setChecked(False)
                self.selected_buttons.clear()
                self.start_coord = None
                self.end_coord = None
    elif btn in self.selected_buttons:
        self.selected_buttons.remove(btn) 
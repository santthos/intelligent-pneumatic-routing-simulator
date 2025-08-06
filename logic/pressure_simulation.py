# pressure_simulation.py

from typing import List
from PyQt6.QtCore import QTimer

# --- Tank compression logic ---
def start_compression(tank_pressures, tank_idx, max_pressure, compress_rate, on_update, on_complete, parent=None):
    def update():
        current = tank_pressures[tank_idx]
        if current < max_pressure:
            tank_pressures[tank_idx] = int(min(max_pressure, current + compress_rate))
            on_update(tank_pressures[tank_idx])
        else:
            timer.stop()
            on_complete()
    timer = QTimer(parent)
    timer.setInterval(1000)
    timer.timeout.connect(update)
    timer.start()
    return timer

# --- Vehicle refueling logic with correct last-tick cascading fill ---
def start_vehicle_refuel(tank_pressures, tank_idx, vehicle_pressures, hy_label, refuel_rate, vehicle_rate, on_update, on_complete, parent=None):
    def update():
        tank_current = tank_pressures[tank_idx]
        vehicle_current = vehicle_pressures[hy_label]
        vehicle_max = min(700, tank_current)
        vehicle_needed = vehicle_max - vehicle_current
        tank_decrement = min(refuel_rate, tank_current, vehicle_needed)
        vehicle_increment = min(vehicle_rate, vehicle_needed, tank_current)
        if tank_current > 0 and vehicle_current < vehicle_max and (tank_decrement > 0 or vehicle_increment > 0):
            new_tank = int(tank_current - tank_decrement)
            new_vehicle = int(min(vehicle_current + vehicle_increment, new_tank))
            tank_pressures[tank_idx] = new_tank
            vehicle_pressures[hy_label] = new_vehicle
            on_update(new_tank, new_vehicle)
        else:
            timer.stop()
            on_complete()
    timer = QTimer(parent)
    timer.setInterval(1000)
    timer.timeout.connect(update)
    timer.start()
    return timer

# --- Stop a running simulation timer ---
def stop_simulation(timer):
    if timer:
        timer.stop() 
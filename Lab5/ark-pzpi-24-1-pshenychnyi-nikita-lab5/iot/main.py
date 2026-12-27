"""Entry point of the IoT client: service console of the case (UART on ESP32, terminal on PC).

On ESP32 with MicroPython the real hardware layer is used, on a PC — the emulated one.
"""
import json
import sys

from api_client import ServerClient, ServerError, ServerUnavailable
from config import ConfigError, DeviceConfig
from device import CaseDevice

HELP = """Команди:
  status                 стан пристрою
  config                 поточні налаштування
  set <ключ> <значення>  змінити налаштування (перевіряється діапазон)
  save                   зберегти налаштування у config.json
  sync                   отримати з сервера план комплекту та межі температури
  measure [n]            n циклів вимірювання температури
  scan                   зчитати NFC-мітки і порівняти з планом
  return                 перевірка повернення комплекту (локально + на сервері)
  flush                  надіслати буфер показників на сервер
Лише в режимі емуляції:
  temp <°C>              задати температуру в кейсі
  spike <°C>             один хибний сплеск датчика
  put <uid> / take <uid> покласти / вийняти модуль з міткою
  online / offline       увімкнути / вимкнути мережу
  quit                   вихід"""


def create_hardware(config):
    """Real hardware on the microcontroller, emulation on a PC."""
    if sys.implementation.name == "micropython":
        from hal_esp32 import Esp32Hardware
        return Esp32Hardware(config.get("wifi_ssid"), config.get("wifi_password"))
    from hal_sim import SimulatedHardware
    return SimulatedHardware()


def show(value):
    print(json.dumps(value, ensure_ascii=False, indent=1))


def execute(device, command, args):
    """Run one console command; returns False to stop the console."""
    hardware = device.hardware
    if command == "quit":
        return False
    if command == "help":
        print(HELP)
    elif command == "status":
        show(device.status())
    elif command == "config":
        show(device.config.public_view())
    elif command == "set" and len(args) == 2:
        device.config.set(args[0], args[1])
        device.apply_settings()
        show({args[0]: device.config.get(args[0])})
    elif command == "save":
        device.config.save()
        print("saved")
    elif command == "sync":
        show(device.sync())
    elif command == "measure":
        for _ in range(int(args[0]) if args else 1):
            show(device.measure())
    elif command == "scan":
        show(device.scan())
    elif command == "return":
        show(device.report_return())
    elif command == "flush":
        show(device.flush())
    elif command == "temp" and args and hasattr(hardware, "tags"):
        hardware.temperature_c = float(args[0])
    elif command == "spike" and args and hasattr(hardware, "tags"):
        hardware.next_spike_c = float(args[0])
    elif command in ("put", "take") and args and hasattr(hardware, "tags"):
        (hardware.tags.add if command == "put" else hardware.tags.discard)(args[0])
        print("у кейсі:", sorted(hardware.tags))
    elif command in ("online", "offline") and hasattr(hardware, "tags"):
        hardware.online = command == "online"
    else:
        print("невідома команда, введіть help")
    return True


def main():
    config = DeviceConfig.load()
    device = CaseDevice(config, create_hardware(config), ServerClient(config))
    print("FieldKit Return — IoT-клієнт кейса", config.get("device_id"), "| help — команди")
    running = True
    while running:
        try:
            parts = input("> ").split()
        except EOFError:
            break
        if not parts:
            continue
        try:
            running = execute(device, parts[0], parts[1:])
        except (ConfigError, ServerError, ServerUnavailable, ValueError) as error:
            print("помилка:", error)


if __name__ == "__main__":
    main()

"""Hardware layer for ESP32 with MicroPython (not tested on a physical board).

Connection: DS18B20 temperature sensor on GPIO4, MFRC522 NFC reader on SPI
(SCK 18, MOSI 23, MISO 19, CS 5, RST 22), RGB status LED on GPIO 25/26/27.
The MFRC522 driver (mfrc522.py) is a third-party file copied to the board.
"""
import time

import ds18x20
import network
import onewire
from machine import SPI, Pin
from mfrc522 import MFRC522

LED_PINS = {"red": 25, "green": 26, "yellow": 27}


class Esp32Hardware:
    def __init__(self, ssid, password):
        self.wlan = network.WLAN(network.STA_IF)
        self.wlan.active(True)
        if ssid:
            self.wlan.connect(ssid, password)
        self.sensor = ds18x20.DS18X20(onewire.OneWire(Pin(4)))
        self.rom = self.sensor.scan()[0]
        spi = SPI(2, baudrate=1000000, sck=Pin(18), mosi=Pin(23), miso=Pin(19))
        self.reader = MFRC522(spi=spi, gpioRst=22, gpioCs=5)
        self.leds = {name: Pin(pin, Pin.OUT) for name, pin in LED_PINS.items()}
        self.led = "off"

    def read_temperature(self):
        self.sensor.convert_temp()
        time.sleep_ms(750)  # conversion time of DS18B20 at 12-bit resolution
        return self.sensor.read_temp(self.rom)

    def read_tags(self):
        """One round: read tags one by one with anticollision, then halt each of them."""
        uids = []
        for _ in range(20):
            status, _tag_type = self.reader.request(self.reader.REQIDL)
            if status != self.reader.OK:
                break
            status, raw_uid = self.reader.anticoll()
            if status != self.reader.OK:
                break
            uids.append("".join("{:02X}".format(b) for b in raw_uid[:4]))
            self.reader.select_tag(raw_uid)
            self.reader.halt()
        return sorted(set(uids))

    def set_led(self, colour):
        for name, pin in self.leds.items():
            pin.value(1 if name == colour else 0)
        self.led = colour

    def is_online(self):
        return self.wlan.isconnected()

"""Local Gizwits LAN backend for Bestway Hydrojet Pro (packetVersion 0x4).

The controller is discovered with UDP/12414 and controlled on TCP/12416.
No Bestway cloud credentials are used by this backend.
"""
from __future__ import annotations

import asyncio
import logging
import socket
import struct
import threading
import time
from typing import Any

_LOGGER = logging.getLogger(__name__)

_PREAMBLE = b"\x00\x00\x00\x03"
_DISCOVERY_REQUEST = _PREAMBLE + b"\x03\x00\x00\x03"
_UDP_PORT = 12414
_TCP_PORT = 12416


class BestwayLocalError(Exception):
    """The spa could not be reached or controlled over the LAN."""


class BestwayLocalAPI:
    """Gizwits GAgent LAN client for the Hydrojet_Pro datapoint layout."""

    is_local = True

    def __init__(self, config: dict[str, Any]):
        raw_mac = str(config.get("mac") or "")
        mac_hex = "".join(ch for ch in raw_mac if ch in "0123456789abcdefABCDEF")
        if len(mac_hex) != 12:
            raise BestwayLocalError("The Bestway account entry does not contain a valid device MAC")
        self._mac = bytes.fromhex(mac_hex)
        self._configured_ip = config.get("local_ip")
        self._host: str | None = self._configured_ip
        self._info: dict[str, str] = {}
        self._lock = threading.Lock()
        self._sequence = int(time.monotonic() * 1000) & 0xFFFFFFFF

    async def get_status(self) -> dict[str, Any]:
        return await asyncio.to_thread(self._get_status_sync)

    async def set_state(self, key: str, value: Any) -> dict[str, Any] | bool:
        """Write a datapoint and return its verified full status snapshot."""
        return await asyncio.to_thread(self._set_state_sync, key, value)

    @staticmethod
    def _frame(command: int, payload: bytes = b"") -> bytes:
        body = b"\x00" + struct.pack("!H", command) + payload
        if len(body) < 0x80:
            length = bytes((len(body),))
        else:
            length = bytes((0x80 | (len(body) >> 8), len(body) & 0xFF))
        return _PREAMBLE + length + body

    @staticmethod
    def _recv_exact(sock: socket.socket, length: int) -> bytes:
        result = bytearray()
        while len(result) < length:
            chunk = sock.recv(length - len(result))
            if not chunk:
                raise BestwayLocalError("The spa closed the LAN connection")
            result.extend(chunk)
        return bytes(result)

    @classmethod
    def _recv_frame(cls, sock: socket.socket) -> tuple[int, bytes]:
        if cls._recv_exact(sock, 4) != _PREAMBLE:
            raise BestwayLocalError("Invalid Gizwits frame preamble")
        first = cls._recv_exact(sock, 1)[0]
        if first & 0x80:
            length = ((first & 0x7F) << 8) | cls._recv_exact(sock, 1)[0]
        else:
            length = first
        body = cls._recv_exact(sock, length)
        if len(body) < 3:
            raise BestwayLocalError("Gizwits frame is too short")
        return struct.unpack("!H", body[1:3])[0], body[3:]

    def _discover(self) -> str:
        """Find the configured MAC through the documented Gizwits UDP discovery."""
        if self._host:
            return str(self._host)

        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            sock.bind(("0.0.0.0", _UDP_PORT))
            sock.settimeout(0.25)
            # Try the subnet's directed broadcast first, then limited broadcast.
            # The extra target keeps discovery working across routed /16 home LANs.
            for broadcast in ("192.168.255.255", "255.255.255.255"):
                try:
                    sock.sendto(_DISCOVERY_REQUEST, (broadcast, _UDP_PORT))
                except OSError as err:
                    _LOGGER.debug("Bestway discovery broadcast %s failed: %s", broadcast, err)

            deadline = time.monotonic() + 3.0
            while time.monotonic() < deadline:
                try:
                    packet, address = sock.recvfrom(2048)
                except socket.timeout:
                    continue
                if packet.startswith(_PREAMBLE) and self._mac in packet:
                    self._host = address[0]
                    _LOGGER.info("Discovered Bestway Hydrojet Pro on the LAN")
                    return self._host
        except OSError as err:
            raise BestwayLocalError(f"Gizwits UDP discovery failed: {err}") from err
        finally:
            sock.close()
        raise BestwayLocalError("The Bestway spa MAC was not found on the local network")

    def _connect_and_login(self) -> socket.socket:
        host = self._discover()
        try:
            sock = socket.create_connection((host, _TCP_PORT), timeout=5)
            sock.settimeout(3)
        except OSError as err:
            self._host = None
            raise BestwayLocalError(f"Cannot connect to the spa at {host}:{_TCP_PORT}: {err}") from err

        try:
            sock.sendall(self._frame(0x0006))  # passcode request
            command, payload = self._recv_frame(sock)
            if command != 0x0007 or len(payload) < 2:
                raise BestwayLocalError("The spa did not return its LAN passcode")
            passcode_length = struct.unpack("!H", payload[:2])[0]
            passcode = payload[2 : 2 + passcode_length]
            if passcode_length == 0 or len(passcode) != passcode_length:
                raise BestwayLocalError("The spa returned an invalid LAN passcode")

            sock.sendall(self._frame(0x0008, struct.pack("!H", passcode_length) + passcode))
            deadline = time.monotonic() + 3
            while time.monotonic() < deadline:
                command, payload = self._recv_frame(sock)
                if command == 0x0009:
                    if not payload or payload[0] != 0:
                        raise BestwayLocalError("The spa rejected the LAN login")
                    return sock
            raise BestwayLocalError("Timed out waiting for the spa LAN login")
        except Exception:
            sock.close()
            raise

    def _read_info(self, sock: socket.socket) -> None:
        if self._info:
            return
        sock.sendall(self._frame(0x0013))
        deadline = time.monotonic() + 3
        while time.monotonic() < deadline:
            command, payload = self._recv_frame(sock)
            if command != 0x0014 or len(payload) < 32:
                continue
            decode = lambda value: value.decode("ascii", errors="ignore").strip("\x00 ")
            self._info = {
                "wifi_hardware": decode(payload[0:8]),
                "wifi_version": decode(payload[8:16]),
                "trd_version": decode(payload[16:24]),
                "mcu_version": decode(payload[24:32]),
                "p0_version": decode(payload[32:40]) if len(payload) >= 40 else "",
            }
            return
        _LOGGER.debug("The spa did not return optional Wi-Fi module information")

    def _read_raw_status(self, sock: socket.socket) -> bytes:
        sock.sendall(self._frame(0x0090, b"\x02"))
        deadline = time.monotonic() + 4
        while time.monotonic() < deadline:
            command, payload = self._recv_frame(sock)
            if command == 0x0091 and len(payload) >= 46 and payload[0] in (0x03, 0x04):
                return payload[1:]
        raise BestwayLocalError("No Hydrojet Pro status frame was returned")

    def _normalise(self, data: bytes) -> dict[str, Any]:
        # Hydrojet_Pro product key 3d718ac2...: 29 writable attrs (bytes 0-37),
        # Tnow at 38, version at 39-40, and 32 fault bits at 41-44.
        if len(data) < 45:
            raise BestwayLocalError(f"Hydrojet Pro status is truncated ({len(data)} bytes)")
        flags = data[0]
        error_bits = int.from_bytes(data[41:45], "little")
        errors = [f"E{index + 1:02d}" for index in range(32) if index != 31 and error_bits & (1 << index)]
        return {
            "power_state": 1 if flags & 0x01 else 0,
            "temperature_unit": 1 if flags & 0x02 else 0,  # 0=F, 1=C
            "locked": 1 if flags & 0x04 else 0,
            "temperature_setting": int(data[1]),
            "heater_state": int(data[2]),
            "filter_state": int(data[3]),
            "wave_state": int(data[4]),  # 0=off, 1..100=level
            "hydrojet_state": 1 if data[5] else 0,
            "water_temperature": int(data[38]),
            "is_online": True,
            "connect_type": "LAN (Gizwits)",
            "wifi_version": self._info.get("wifi_version") or None,
            "mcu_version": self._info.get("mcu_version") or None,
            "trd_version": self._info.get("trd_version") or None,
            "ota_status": None,
            "warning": ", ".join(errors) if errors else None,
            "error_code": ", ".join(errors) if errors else 0,
        }

    def _get_status_sync(self) -> dict[str, Any]:
        with self._lock:
            sock = self._connect_and_login()
            try:
                self._read_info(sock)
                raw = self._read_raw_status(sock)
                return self._normalise(raw)
            except OSError as err:
                raise BestwayLocalError(f"LAN read failed: {err}") from err
            finally:
                sock.close()

    @staticmethod
    def _encode_value(key: str, value: Any, raw: bytes) -> tuple[int, bytearray]:
        """Return the attribute id and updated 38-byte writable value block."""
        values = bytearray(raw[:38])
        mapping = {
            "power_state": 0,
            "temperature_unit": 1,
            "locked": 2,
            "temperature_setting": 8,
            "heater_state": 9,
            "filter_state": 10,
            "wave_state": 11,
            "hydrojet_state": 12,
        }
        if key not in mapping:
            raise BestwayLocalError(f"Unsupported Hydrojet Pro local control: {key}")
        attr_id = mapping[key]

        if attr_id <= 7:
            bit = 1 << attr_id
            values[0] = (values[0] | bit) if bool(value) else (values[0] & ~bit)
        else:
            offset = attr_id - 7  # attr 8 is byte 1, attr 12 is byte 5
            if key == "temperature_setting":
                number = int(round(float(value)))
                is_celsius = bool(raw[0] & 0x02)
                low, high = (20, 40) if is_celsius else (68, 104)
                if not low <= number <= high:
                    raise BestwayLocalError(f"Target temperature must be between {low} and {high}")
                values[offset] = number
            elif key == "wave_state":
                number = int(value)
                # The ordinary switch requests 1 for ON. Use max level there;
                # the L1/L2 select sends the documented 40/100 values directly.
                if number == 1:
                    number = 100
                if not 0 <= number <= 100:
                    raise BestwayLocalError("Bubble level must be between 0 and 100")
                values[offset] = number
            else:
                values[offset] = 1 if bool(value) else 0
        return attr_id, values

    @staticmethod
    def _verify(key: str, requested: Any, status: dict[str, Any]) -> bool:
        actual = status.get(key)
        if key in ("heater_state", "filter_state"):
            return bool(actual) == bool(requested)
        if key == "wave_state":
            # A switch ON request is encoded as level 100; select values 40/100
            # must be checked exactly so L1 cannot be mistaken for L2.
            expected = 100 if int(requested) == 1 else int(requested)
            return actual == expected
        if key == "temperature_unit":
            return actual == (1 if bool(requested) else 0)
        if key == "temperature_setting":
            return actual == int(round(float(requested)))
        if key in ("power_state", "locked", "hydrojet_state"):
            return actual == (1 if bool(requested) else 0)
        return actual == requested

    def _set_state_sync(self, key: str, value: Any) -> dict[str, Any] | bool:
        with self._lock:
            sock = self._connect_and_login()
            try:
                self._read_info(sock)
                raw = self._read_raw_status(sock)
                before = self._normalise(raw).get(key)
                attr_id, values = self._encode_value(key, value, raw)
                _LOGGER.debug("Sending Hydrojet Pro LAN command %s: %r -> %r", key, before, value)
                attr_flags = (1 << attr_id).to_bytes(4, "big")
                p0 = b"\x01" + attr_flags + bytes(values)
                self._sequence = (self._sequence + 1) & 0xFFFFFFFF
                sequence = self._sequence
                sock.sendall(self._frame(0x0093, struct.pack("!I", sequence) + p0))

                acknowledged = False
                deadline = time.monotonic() + 5
                while time.monotonic() < deadline:
                    command, payload = self._recv_frame(sock)
                    if command == 0x0094 and len(payload) >= 4 and struct.unpack("!I", payload[:4])[0] == sequence:
                        acknowledged = True
                        break
                if not acknowledged:
                    raise BestwayLocalError("The spa did not acknowledge the local control command")

                # The LAN controller usually reflects changes immediately. Read
                # back to avoid treating a transport ACK as proof of a state change.
                latest: dict[str, Any] = {}
                # Some controllers acknowledge the packet before the datapoint
                # appears in their status payload. Poll for up to five seconds.
                for _ in range(10):
                    time.sleep(0.5)
                    latest = self._normalise(self._read_raw_status(sock))
                    if self._verify(key, value, latest):
                        _LOGGER.debug(
                            "Hydrojet Pro LAN command confirmed: %s %r -> %r",
                            key,
                            before,
                            latest.get(key),
                        )
                        # Return this exact frame to the coordinator. A second
                        # status request can briefly observe a stale shadow value
                        # and make Home Assistant show ON -> OFF -> ON.
                        return latest
                _LOGGER.warning(
                    "Bestway local control %s=%r was ACKed but state stayed %r (before=%r)",
                    key,
                    value,
                    latest.get(key),
                    before,
                )
                return False
            except OSError as err:
                raise BestwayLocalError(f"LAN control failed: {err}") from err
            finally:
                sock.close()

# Hydrojet Pro Gizwits LAN protocol notes

These notes document the packet layout observed on one Hydrojet Pro controller. They are implementation notes, not a public Bestway protocol specification.

## Transport and session

- UDP discovery uses port `12414` and the GAgent discovery preamble.
- A TCP session is opened on port `12416`.
- The client requests a LAN passcode (`0x0006`), receives it (`0x0007`), submits it (`0x0008`), and waits for login result (`0x0009`).
- Device information is optionally requested with `0x0013` and returned as `0x0014`.
- Status is requested with `0x0090`; status frames use `0x0091`.
- A datapoint write uses `0x0093`; its command sequence is confirmed by `0x0094`.

Every frame starts with `00 00 00 03`, followed by a variable-length body size and a body containing a zero byte, a two-byte command ID, and its payload.

## Datapoints

The status payload begins with a packet-type byte followed by the product datapoint block. For the observed packet-version-4 layout:

| Offset in datapoint block | Meaning | Interpretation |
|---:|---|---|
| 0, bits 0-2 | Power, temperature unit, lock | bit flags |
| 1 | Target temperature (`Tset`) | unsigned integer; Celsius or Fahrenheit according to bit 1 |
| 2 | Heater state | numeric phase/state; non-zero means active |
| 3 | Filter state | numeric phase/state; non-zero means active |
| 4 | Bubbles/wave | 0 off, 1-100 intensity |
| 5 | Hydrojet | 0 off, non-zero on |
| 38 | Current water temperature (`Tnow`) | unsigned integer |
| 39-40 | Version fields | controller-provided bytes |
| 41-44 | Fault bitmap | 32 bits, little-endian |

Writes include a four-byte big-endian datapoint selection mask and a 38-byte writable value block. For scalar datapoints, only the matching attribute is marked as changed.

## Safety and compatibility

Do not infer safety from a successful LAN ACK. The implementation also reads the datapoint back, but it does not bypass firmware interlocks or validate water level, filter condition, or electrical installation. Packet layouts may differ on other models or firmware revisions; keep the decoder specific to the identified product family until comparative captures prove otherwise.

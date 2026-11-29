# Hydrojet Pro hardware validation checklist

## Automated checks

Run from the repository root:

```bash
python -m unittest discover -s tests -v
python -m compileall -q custom_components/new_bestway_spa
```

The unit tests cover frame construction, packet-v4 status decoding, value encoding and read-back comparisons. They do not emulate the spa firmware.

## Hardware checks (one control at a time)

Record the timestamp, requested value, ACK result, read-back value, and the Home Assistant state for each test. Keep the spa filled and operated only according to its manual.

1. Read-only: confirm `is_online`, water temperature, target temperature, firmware sensors and `LAN (Gizwits)` connection type.
2. Power: request one transition, wait for the state to settle, then verify the app and Home Assistant agree.
3. Filter: test ON and OFF, noting any automatic cycle or delayed transition.
4. Bubbles: test `L1`, `L2`, then `Off` and confirm the numeric wave datapoint.
5. Hydrojet: test ON and OFF and check both app and HA states.
6. Heater: only test when the spa is filled and all operating conditions from the manufacturer's manual are met; verify the heating phase state rather than assuming it is a simple boolean.
7. Repeat a single transition several times while debug logging is enabled to identify state oscillation and timing.
8. Climate UI: confirm the thermostat exposes whole-degree increments only on the local Hydrojet Pro connection.

Do not batch all actuators together. Stop a test if the spa reports a fault or behaves unexpectedly.

## Known validation status

- [x] LAN discovery/login/status read on one Hydrojet Pro controller.
- [x] Correct initial status and firmware identification.
- [x] No-op write, command ACK and read-back check for power, heater, filter, bubbles, hydrojet and target temperature.
- [x] Owner tested the controls on the spa and reports that the physical functions work.
- [x] State-sync fix deployed: a confirmed write now publishes the exact read-back snapshot without immediately polling again.
- [ ] Owner confirmation that the ON → OFF → ON visual flicker is gone after the state-sync deployment.
- [ ] Owner confirmation that the thermostat UI now moves in 1 °C increments.
- [ ] Confirm Climate deprecation warnings are gone from the Home Assistant log.
- [ ] Compatibility check against a second Hydrojet Pro controller/firmware revision.

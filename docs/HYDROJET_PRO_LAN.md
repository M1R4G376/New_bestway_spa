# Hydrojet Pro: local LAN backend

## Scope

The fork retains the existing integration domain (`new_bestway_spa`) and existing entities. It adds a second transport implementation: a local Gizwits GAgent client for Hydrojet Pro. The account-based config flow still supplies the spa's MAC address; the local backend uses that MAC to discover the spa and does not send account credentials to the local controller.

The local backend is selected first for account-based entries when a MAC is present and a LAN status request succeeds. If local discovery or login fails during setup, the existing Bestway cloud account backend is used as a fallback. Once the local backend is selected, polling and writes use the LAN protocol.

## Compatibility proven so far

| Item | Observed value |
|---|---|
| Product/model | Bestway Hydrojet Pro |
| LAN protocol | Gizwits GAgent |
| Discovery | UDP 12414 |
| Control/status | TCP 12416 |
| Wi-Fi firmware | `04X3000B` |
| MCU firmware | `D3071011` |
| TRD hardware/firmware ID | `P3A30005` |
| Datapoint payload | packet version 4 |

This table describes one tested controller, not a guarantee for every Hydrojet Pro hardware revision or related Bestway model.

## Setup

1. Keep the spa paired to the Bestway Connect account used by the existing integration.
2. For this draft preview, download the [feature-branch ZIP](https://github.com/Estcool9/New_bestway_spa/archive/refs/heads/feat/hydrojet-pro-local-gizwits.zip), back up your installed integration, and copy `custom_components/new_bestway_spa` into Home Assistant's `custom_components` directory. This branch is not yet a published HACS release and is not on the fork's default branch.
3. Make sure Home Assistant and the spa are on the same reachable LAN/VLAN and that UDP `12414` broadcast and TCP `12416` traffic are not blocked.
4. Restart Home Assistant and check the integration logs. When local selection succeeds, the connection-type sensor reports `LAN (Gizwits)`.

No local IP address or device MAC should be hard-coded in this repository. The backend discovers the controller from the MAC stored in the user's config entry.

## Entity coverage

- Spa power
- Heater state
- Filter state
- Bubble/wave level (`Off`, `L1`, `L2`)
- Hydrojet state
- Target temperature
- Water temperature and controller diagnostic sensors already exposed by the integration

The physical meaning and safety interlocks for each control remain governed by the spa controller. Do not start a heater or pump unless the spa is correctly filled and installed according to Bestway's instructions.

## Intermittent state reports

The first installation reported occasional `ON -> OFF -> ON` or similar state changes. The controller's status payload is treated as authoritative; the integration does not optimistically force a switch to ON. A LAN command is considered confirmed only when it receives the matching command ACK and the requested state subsequently appears in a status read-back. If an ACK arrives but the state does not, the entity service now raises a Home Assistant error and a warning is logged.

This improves diagnosis but does **not** establish the root cause of genuine physical state cycling. More field evidence is required to distinguish a controller interlock/timer from packet timing or state decoding. See [TEST_PLAN.md](TEST_PLAN.md).

## Debug logging

Temporarily add this to `configuration.yaml`:

```yaml
logger:
  logs:
    custom_components.new_bestway_spa: debug
```

Restart Home Assistant, reproduce one control change, then remove debug logging when finished. Before publishing logs, redact account details, tokens, MAC addresses, and private IP addresses.

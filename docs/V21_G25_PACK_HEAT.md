# V21 G25: pack heat guard on board

**Status: ESTIMATE. A Lua script tested off-board in a mocked ArduPilot (lupa). Not run on the flight controller, not
flown. Not flight-ready, not waterproof.**

```
python3 tools/v21/test_g6.py        # Lua tests, including 13 new pack-heat checks: 0 FAIL
python3 tools/v21/g14.py            # 0 FAIL, 12 FLAG, 19 PASS (the pack-heat FLAG stays, see below)
python3 -m pytest tests/v21 -q      # 96 tests + 1 expected fail
```

## The problem

G14's thermal FLAG says the 4S2P pack in the sealed nose reaches its 60 °C discharge limit after about **9.8 min of
hover** with a nominal 15 mOhm cell (13.8 min with a 10 mOhm cell). A full-pack hover ends near 80 °C. ESTIMATE:
adiabatic, 26.5 A, 35 °C start.

Nothing on board knew this. Battery % and voltage still look healthy long after the cells are past their limit.

## What G25 adds: `ryujin_heat.lua`

The script runs G14's model on the flight controller, from the battery current it already measures (BATT_CURR_PIN 14):

- **Model:** T += I² × R_pack × dt / C, with R_pack = 4 × RYH_DCIR / 2 + RYH_RX for 4S2P and C = RYH_CJK. It starts at
  RYH_TAMB when the board boots.
- **Thermistor:** if the battery monitor reports a pack temperature, the higher of the two is used.
- **No cooling credit:** the estimate never falls, because the sealed nose cools too slowly to count on.

| Temperature | What happens |
|---|---|
| RYH_WARN (55 °C) | One warning, with the minutes left at the present load |
| RYH_LIMIT (60 °C), armed | A critical message every 10 s |
| RYH_LIMIT, in hover, **RYH_ACT 1** | One switch to QLAND; the pilot can take the mode back |

- **RYH_ACT is 0 by default**, so the script only warns. Whether to land or to transition to cruise (much less
  current) is the pilot's call. I've left that switch for you to turn on.
- **RYH_TEMP and RYH_MIN** show the estimate and the hover minutes left on the GCS.
- **No current reading:** it does nothing and says so once.

### Tested off-board (13 checks, all PASS)

- 5 min at 26.5 A gives the same temperature and minutes left as the G14 Python model, to 0.05.
- One warning at 55 °C, and nothing below it.
- The limit message only while armed, repeating every 10 s, not every loop.
- With RYH_ACT 0 the mode is never touched. With RYH_ACT 1 it switches to QLAND once in VTOL, and never in forward
  flight.
- A thermistor reading above the model is used.
- With no current reading it warns once and does nothing else.

This proves the logic. It does not prove that the ArduPilot bindings behave like the mock. `battery:get_temperature`,
`vehicle:get_mode` and the Plane mode number 20 for QLAND are UNCONFIRMED until the G7 bench test.

## Why the FLAG stays

The guard makes the limit visible, but it is the same untested model. The FLAG clears only when a thermocouple on the
pack at the end of the W1 full-length hover agrees with RYH_TEMP. G14's action text now says this.

## Limits

- The estimate starts at RYH_TAMB at boot. Swapping a hot pack without rebooting keeps the old (high) estimate, which
  errs on the safe side. Booting with an already-hot pack reads low. A pack thermistor covers both.
- RYH_DCIR defaults to 15 mOhm (the G14 nominal). Set it from the chosen cell's datasheet.

## Also changed

- The setup sheet's SD-card step and the bench param file notes list the script.
- The site's parameter defaults include RYH_.
- The systems blueprint's flight-controller box names it.

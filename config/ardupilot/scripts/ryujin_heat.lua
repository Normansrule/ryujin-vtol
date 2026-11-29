-- Ryujin V21 mini: pack heat guard (G25).  BENCH ONLY - NOT FLIGHT TESTED.
--
-- The 4S2P pack sits in the sealed nose and sheds almost no heat. G14 puts it at its 60 degC discharge limit after
-- about 10 min of hover with a nominal (15 mOhm) cell (tools/v21/g14.py, thermal; ESTIMATE). Nothing on board knows
-- this: battery % and voltage look fine long before the cells are hot. This script keeps a running estimate of the
-- cell temperature from the battery current, the same adiabatic I^2 R model as G14:
--
--     T += I^2 x R_pack x dt / C,   R_pack = 4 x RYH_DCIR / 2 + RYH_RX (4S2P),   C = RYH_CJK  (J/K)
--
-- starting at RYH_TAMB when the board boots. If the battery monitor reports a temperature (a thermistor on the pack),
-- the higher of the two is used. It never lets the estimate fall: the sealed nose cools too slowly to count on.
--
--   * at RYH_WARN: one warning, and the hover minutes left at the present current;
--   * at RYH_LIMIT: a critical message every 10 s while armed;
--   * RYH_ACT 1 (off by default): at RYH_LIMIT while hovering (VTOL mode) it switches once to QLAND. Whether to land
--     or to transition and cruise (less current) is the pilot's call, so the default only warns.
--   * no current reading = it does nothing and says so once.
--
-- RYH_TEMP and RYH_MIN (hover minutes left) are outputs for the GCS. Set RYH_DCIR from the chosen cell's datasheet,
-- and check the whole model against a thermocouple on the pack at the end of the W1 full-length hover (UNCONFIRMED).

local PARAM_KEY = 76
local LOOP_MS = 200                       -- 5 Hz is plenty for a time constant of minutes
local MODE_QLAND = 20                     -- ArduPlane mode number
local REPEAT_MS = 10000

assert(param:add_table(PARAM_KEY, "RYH_", 10), "RYH_: could not add the parameter table")
param:add_param(PARAM_KEY, 1, "ENABLE", 1)
param:add_param(PARAM_KEY, 2, "DCIR", 15)            -- mOhm per cell (datasheet DC internal resistance)
param:add_param(PARAM_KEY, 3, "RX", 5)               -- mOhm: nickel strip, wires, XT60
param:add_param(PARAM_KEY, 4, "CJK", 580)            -- J/K: pack heat capacity (0.58 kg x 1000 J/kgK, ESTIMATE)
param:add_param(PARAM_KEY, 5, "TAMB", 35)            -- degC at boot (a summer lake day)
param:add_param(PARAM_KEY, 6, "WARN", 55)            -- degC
param:add_param(PARAM_KEY, 7, "LIMIT", 60)           -- degC: the cell's discharge limit (datasheet)
param:add_param(PARAM_KEY, 8, "ACT", 0)              -- 0 warn only, 1 QLAND once at LIMIT while in VTOL mode
param:add_param(PARAM_KEY, 9, "TEMP", 0)             -- output: estimated cell temperature, degC
param:add_param(PARAM_KEY, 10, "MIN", 0)             -- output: minutes to LIMIT at the present current (99 = no load)

local function p(name) return param:get("RYH_" .. name) end

local temp = nil
local last_ms = nil
local warned_nocurrent = false
local warned = false
local last_limit_msg = nil
local landed_once = false

local function now_ms() return millis():toint() end

local function update()
  local t = now_ms()
  if temp == nil then
    temp = p("TAMB")
    last_ms = t
  end
  local dt = (t - last_ms) / 1000
  last_ms = t
  if p("ENABLE") == 0 then
    return update, LOOP_MS
  end
  local amps = battery:current_amps(0)
  if not amps then
    if not warned_nocurrent then
      gcs:send_text(4, "RYH: no battery current reading, pack heat guard off")
      warned_nocurrent = true
    end
    return update, LOOP_MS
  end
  local r = (4 * p("DCIR") / 2 + p("RX")) / 1000
  local c = math.max(1, p("CJK"))
  if amps > 0 and dt > 0 then
    temp = temp + amps * amps * r * dt / c
  end
  local shown = temp
  local sensed = battery:get_temperature(0)
  if sensed and sensed > shown then shown = sensed end
  local minutes = 99
  if amps > 1 then
    minutes = math.max(0, (p("LIMIT") - shown) * c / (amps * amps * r) / 60)
    if minutes > 99 then minutes = 99 end
  end
  param:set("RYH_TEMP", shown)
  param:set("RYH_MIN", minutes)

  if shown >= p("WARN") and not warned then
    gcs:send_text(4, string.format("RYH: pack about %.0f C, %.1f min of this load to %.0f C", shown, minutes, p("LIMIT")))
    warned = true
  elseif shown < p("WARN") - 2 then
    warned = false
  end
  if shown >= p("LIMIT") and arming:is_armed() then
    if last_limit_msg == nil or t - last_limit_msg >= REPEAT_MS then
      gcs:send_text(2, string.format("RYH: PACK HOT about %.0f C: cut the hover, land or cruise", shown))
      last_limit_msg = t
    end
    if p("ACT") == 1 and not landed_once and quadplane:in_vtol_mode() and vehicle:get_mode() ~= MODE_QLAND then
      vehicle:set_mode(MODE_QLAND)
      gcs:send_text(2, "RYH: pack at limit in hover: QLAND")
      landed_once = true
    end
  end
  return update, LOOP_MS
end

gcs:send_text(6, "RYH: pack heat guard loaded (BENCH ONLY)")
return update, 1000

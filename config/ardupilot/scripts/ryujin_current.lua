-- Ryujin V21 mini: battery current share (G16).  BENCH ONLY - NOT FLIGHT TESTED.
--
-- Q_M_BAT_CURR_MAX limits the LIFT motors on the total battery current. In a transition the lift fans (about 27 A at
-- the hover point) and the cruise EDF (about 59 A at full throttle) together can draw 86 A, more than the 76 A limit,
-- and ArduPilot would then cut the lift motors, which hold the aircraft up. This script makes the EDF give way first:
-- when the total battery current goes over RYC_AMAX (set below Q_M_BAT_CURR_MAX), it lowers a cap on the EDF output
-- in proportion to the excess, and lets the cap back up at RYC_REL us/s once the current is under the limit.
--
--   * mode-independent: it acts on current only, so in fixed-wing cruise (lift fans off, EDF <= 59 A) and in water
--     taxi (a few amps) it never engages;
--   * it only ever LOWERS the EDF output (never raises it), never below RYC_FLOOR, and only while armed;
--   * no current reading (sensor not set up) = it does nothing and says so once.
-- It needs BATT_CURR_PIN 14 and a calibrated BATT_AMP_PERVLT (tools/v21/g16.py --calibrate). The sizing behind the
-- numbers is tools/v21/g16.py (transition with and without the share). How this override interacts with Plane's own
-- throttle output and with ryujin_water.lua's taxi cap is checked in SITL / on the bench, not here (UNCONFIRMED).

local PARAM_KEY = 75
local LOOP_MS = 50                        -- 20 Hz
local EDF_FUNCTION = 70                   -- throttle (the cruise EDF)
local PWM_MAX = 2000

assert(param:add_table(PARAM_KEY, "RYC_", 6), "RYC_: could not add the parameter table")
param:add_param(PARAM_KEY, 1, "ENABLE", 1)
param:add_param(PARAM_KEY, 2, "AMAX", 70)            -- A, total battery current the EDF gives way at (< Q_M_BAT_CURR_MAX)
param:add_param(PARAM_KEY, 3, "KP", 10)              -- us of EDF PWM taken off per amp over, per loop
param:add_param(PARAM_KEY, 4, "REL", 400)            -- us/s the cap rises again once under the limit
param:add_param(PARAM_KEY, 5, "FLOOR", 1100)         -- us, the cap never goes below this
param:add_param(PARAM_KEY, 6, "ACTIVE", 0)           -- output: 1 while the cap is holding the EDF back

local function p(name) return param:get("RYC_" .. name) end

local cap = PWM_MAX
local warned = false

local function update()
  if p("ENABLE") == 0 or not arming:is_armed() then
    cap = PWM_MAX
    param:set("RYC_ACTIVE", 0)
    return update, LOOP_MS
  end
  local amps = battery:current_amps(0)
  if not amps then
    if not warned then
      gcs:send_text(4, "RYC: no battery current reading, current share off")
      warned = true
    end
    return update, LOOP_MS
  end
  local pwm = SRV_Channels:get_output_pwm(EDF_FUNCTION)
  local over = amps - p("AMAX")
  if over > 0 then
    local from = cap
    if pwm and pwm < from then from = pwm end
    cap = math.max(p("FLOOR"), from - p("KP") * over)
  else
    cap = math.min(PWM_MAX, cap + p("REL") * LOOP_MS / 1000)
  end
  local active = pwm ~= nil and cap < pwm
  if active then
    local ch = SRV_Channels:find_channel(EDF_FUNCTION)
    if ch then SRV_Channels:set_output_pwm_chan_timeout(ch, math.floor(cap), LOOP_MS + 50) end
  end
  param:set("RYC_ACTIVE", active and 1 or 0)
  return update, LOOP_MS
end

gcs:send_text(6, "RYC: battery current share loaded (BENCH ONLY)")
return update, 1000

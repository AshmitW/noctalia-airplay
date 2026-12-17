--!nonstrict
local labels = require("./labels.luau")
local tr = noctalia.tr

local function status()
  return noctalia.state.get("receiver") or { mode = "Personal", state = "Starting" }
end

function update()
  local s = status()
  local color = if s.state == "Connected" then "#63d597"
    elseif s.state == "Off" then "on_surface_variant"
    elseif s.mode == "Guest" or s.mode == "Discover" then "tertiary"
    elseif s.state == "Listening" or s.state == "Starting" then "primary"
    else "error"
  barWidget.setGlyph(if s.state == "Off" then "brand-apple" else "brand-apple-filled")
  barWidget.setGlyphColor(color)
  barWidget.setText(if s.mode == "Guest" or s.mode == "Discover" then labels.mode(s.mode) else "")
  local access = if s.mode == "Guest" then tr("tooltip.code")
    elseif s.mode == "Personal" and (s.state == "Listening" or s.state == "Connected") then tr("tooltip.allowed")
    else tr("tooltip.closed")
  barWidget.setTooltip({
    {labels.title(s), labels.state(s)},
    {tr("tooltip.mode"), labels.mode(s.mode)},
    if s.state == "Connected" and s.label then {tr("tooltip.device"), s.label} else {tr("tooltip.access"), access},
    {tr("tooltip.click"), if s.mode == "Off" then tr("tooltip.start") else tr("tooltip.stop")},
    {tr("tooltip.right"), tr("action.settings")},
  })
end

function onClick()
  noctalia.state.set("command", { mode = if status().mode == "Off" then "Personal" else "Off", at = noctalia.nowMs() })
end

function onRightClick()
  noctalia.togglePanel("ashmitw/airplay:AirPlay")
end

noctalia.state.watch("receiver", update)
update()

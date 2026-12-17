local function status()
  return noctalia.state.get("receiver") or { mode = "Personal", state = "Starting" }
end

function update()
  local s = status()
  local color = if s.state == "Connected" then "#63d597"
    elseif s.state == "Off" then "on_surface_variant"
    elseif s.mode == "Guest" then "tertiary"
    elseif s.state == "Listening" or s.state == "Starting" then "primary"
    else "error"
  barWidget.setGlyph(if s.state == "Off" then "brand-apple" else "brand-apple-filled")
  barWidget.setGlyphColor(color)
  barWidget.setText(if s.mode == "Guest" then "Guest" else "")
  barWidget.setTooltip({
    {"AirPlay · " .. (s.name or "AirPlay"), s.state},
    {"Mode", s.mode},
    {"Click", if s.mode == "Off" then "Start receiver" else "Stop receiver"},
    {"Right-click", "AirPlay settings"},
  })
end

function onClick()
  noctalia.state.set("command", { mode = if status().mode == "Off" then "Personal" else "Off", at = noctalia.nowMs() })
end

function onRightClick()
  noctalia.togglePanel("ashmitw/airplay:menu")
end

noctalia.state.watch("receiver", update)
update()

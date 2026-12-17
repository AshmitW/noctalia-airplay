local function choose(mode, token)
  noctalia.state.set("command", { mode = mode, token = token, at = noctalia.nowMs() })
end

local function render()
  local s = noctalia.state.get("receiver") or { mode = "Personal", state = "Starting" }
  local connected = s.state == "Connected"
  local scanning = s.mode == "Discover"
  local review = scanning and s.state == "Review"
  local hint = if review then "Allow this device only if you just tried to connect. Reconnect after approval."
    elseif s.state == "Save failed" then "Could not save this device. Check Personal devices in settings."
    elseif scanning then "Select " .. s.name .. " in Screen Mirroring within two minutes. The first connection will be declined."
    elseif connected then "Stop the receiver before changing modes."
    elseif s.state == "No devices" or s.state == "Invalid list" then "Add a device or check Personal devices in settings."
    elseif s.state == "Pairing" then "Enter this code on the guest device"
    elseif s.mode == "Guest" then "Returns to Personal after disconnect or 5 min without a guest."
    elseif s.mode == "Off" then "Start Personal to allow your devices."
    else "Open Screen Mirroring and select " .. (s.name or "AirPlay") .. "."

  local function button(mode, glyph)
    return ui.button({
      text = mode, glyph = glyph, flexGrow = 1,
      variant = if s.mode == mode then "primary" else "outline",
      enabled = not connected,
      onClick = function()
        if not connected and mode ~= s.mode then choose(mode) end
      end,
    })
  end
  local actions = if scanning then {
    ui.button({ text = "Cancel", variant = "outline", flexGrow = 1, onClick = function() choose("Personal") end }),
    ui.button({ text = "Allow device", glyph = "device-mobile-check", variant = "primary",
      enabled = review, flexGrow = 1, onClick = function() if review then choose("Allow", s.token) end end }),
  } else {
    ui.button({ text = "Add device", glyph = "device-mobile-plus", variant = "outline",
      enabled = not connected, flexGrow = 1, onClick = function() choose("Discover") end }),
    ui.button({ text = if s.mode == "Off" then "Start" else "Stop", glyph = "power", variant = "ghost",
      onClick = function() choose(if s.mode == "Off" then "Personal" else "Off") end }),
  }
  panel.render(ui.column({ padding = 16, gap = 10, flexGrow = 1 }, {
    ui.row({ gap = 8 }, {
      ui.label({ text = "AirPlay · " .. (s.name or "AirPlay"), fontSize = 15, maxLines = 1, fontWeight = "bold", flexGrow = 1 }),
      ui.label({ text = if scanning and s.state == "Listening" then "Discovering" else s.state, color = "primary", fontSize = 12 }),
      ui.button({ glyph = "settings", variant = "ghost", controlSize = "sm", tooltip = "AirPlay settings",
        onClick = function() panel.close() noctalia.openSettings() end }),
    }),
    if scanning then ui.label({ text = if review then s.label else "Add a personal device", fontSize = 17, maxLines = 1, fontWeight = "bold" })
      else ui.row({ gap = 8 }, { button("Personal", "device-mobile"), button("Guest", "users") }),
    ui.label({ text = hint, color = "on_surface_variant", maxLines = 3, fontSize = 13 }),
    ui.label({ text = if review then s.device elseif connected then s.label or "" else s.code or "",
      fontSize = if s.state == "Pairing" then 22 else 16, maxLines = 1, fontWeight = "bold", color = "primary", flexGrow = 1 }),
    ui.row({ gap = 8 }, actions),
  }))
end

function onOpen()
  render()
end
noctalia.state.watch("receiver", render)
render()

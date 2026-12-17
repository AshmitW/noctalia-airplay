local function choose(mode)
  noctalia.state.set("command", { mode = mode, at = noctalia.nowMs() })
end

local function render()
  local s = noctalia.state.get("receiver") or { mode = "Personal", state = "Starting" }
  local connected = s.state == "Connected"
  local hint = if connected then "Stop the receiver before changing modes."
    elseif s.state == "No devices" or s.state == "Invalid list" then "Check Personal devices in AirPlay settings."
    elseif s.state == "Pairing" then "Enter this code on the guest device"
    elseif s.mode == "Guest" then "Returns to Personal after disconnect or 5 min without a guest."
    elseif s.mode == "Off" then "Start Personal to allow your iPhone."
    else "On your iPhone, open Screen Mirroring and select " .. (s.name or "AirPlay") .. "."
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
  panel.render(ui.column({ padding = 16, gap = 10, flexGrow = 1 }, {
    ui.row({ gap = 8 }, {
      ui.label({ text = "AirPlay · " .. (s.name or "AirPlay"), fontSize = 15, maxLines = 1, fontWeight = "bold", flexGrow = 1 }),
      ui.label({ text = s.state, color = "primary", fontSize = 12 }),
      ui.button({ glyph = "settings", variant = "ghost", controlSize = "sm", tooltip = "AirPlay settings", onClick = function() panel.close() noctalia.openSettings() end }),
    }),
    ui.row({ gap = 8 }, { button("Personal", "device-mobile"), button("Guest", "users") }),
    ui.label({ text = hint, color = "on_surface_variant", maxLines = 2, fontSize = 13 }),
    ui.label({ text = s.code or "", fontSize = 22, fontWeight = "bold", color = "primary", flexGrow = 1 }),
    ui.button({
      text = if s.mode == "Off" then "Start receiver" else "Stop receiver",
      glyph = "power", variant = "ghost",
      onClick = function() choose(if s.mode == "Off" then "Personal" else "Off") end,
    }),
  }))
end

function onOpen()
  render()
end
noctalia.state.watch("receiver", render)
render()

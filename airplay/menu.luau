--!nonstrict
local labels = require("./labels.luau")
local tr = noctalia.tr

local function choose(mode, token)
  noctalia.state.set("command", { mode = mode, token = token, at = noctalia.nowMs() })
end

local function render()
  local s = noctalia.state.get("receiver") or { mode = "Personal", state = "Starting" }
  local connected = s.state == "Connected"
  local scanning = s.mode == "Discover"
  local review = scanning and s.state == "Review"
  local hint = if review then tr("hint.review")
    elseif s.state == "Save failed" then tr("hint.save")
    elseif s.state == "Receiver failed" or s.state == "Config error" then tr("hint.error")
    elseif scanning then tr("hint.discover", { name = s.name })
    elseif connected then tr("hint.connected")
    elseif s.state == "No devices" or s.state == "Invalid list" then tr("hint.devices")
    elseif s.state == "Pairing" then tr("hint.pairing")
    elseif s.mode == "Guest" then tr("hint.guest")
    elseif s.mode == "Off" then tr("hint.off")
    else tr("hint.listen", { name = s.name or "AirPlay" })

  local function button(mode, glyph)
    return ui.button({
      text = labels.mode(mode), glyph = glyph, flexGrow = 1,
      variant = if s.mode == mode then "primary" else "outline",
      enabled = not connected,
      onClick = function()
        if not connected and mode ~= s.mode then choose(mode) end
      end,
    })
  end
  local actions = if scanning then {
    ui.button({ text = tr("action.cancel"), variant = "outline", flexGrow = 1, onClick = function() choose("Personal") end }),
    ui.button({ text = tr("action.allow"), glyph = "device-mobile-check", variant = "primary",
      enabled = review, flexGrow = 1, onClick = function() if review then choose("Allow", s.token) end end }),
  } else {
    ui.button({ text = tr("action.add"), glyph = "device-mobile-plus", variant = "outline",
      enabled = not connected, flexGrow = 1, onClick = function() choose("Discover") end }),
    ui.button({ text = if s.mode == "Off" then tr("action.start") else tr("action.stop"), glyph = "power", variant = "ghost",
      onClick = function() choose(if s.mode == "Off" then "Personal" else "Off") end }),
  }
  panel.render(ui.column({ padding = 16, gap = 10, flexGrow = 1 }, {
    ui.row({ gap = 8 }, {
      ui.label({ text = labels.title(s), fontSize = 15, maxLines = 1, fontWeight = "bold", flexGrow = 1 }),
      ui.label({ text = labels.state(s), color = "primary", fontSize = 12 }),
      ui.button({ glyph = "settings", variant = "ghost", controlSize = "sm", tooltip = tr("action.settings"),
        onClick = function() panel.close() noctalia.openSettings() end }),
    }),
    if scanning then ui.label({ text = if review then s.label else tr("hint.add"), fontSize = 17, maxLines = 1, fontWeight = "bold" })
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

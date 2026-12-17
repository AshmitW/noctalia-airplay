--!nonstrict
local helper = noctalia.pluginDir() .. "/receiver.py"
local data = noctalia.pluginDataDir()
local path = data and data .. "/receiver.json"

local function failure()
  noctalia.state.set("receiver", { mode = "Off", state = "Receiver failed" })
end

local function command(msg)
  if not msg then return end
  if msg.mode == "Allow" and type(msg.token) == "string" and msg.token:match("^%x+$") then
    msg = { mode = "Allow:" .. msg.token }
  elseif not table.find({"Personal", "Guest", "Discover", "Off", "Reload"}, msg.mode) then return end
  noctalia.runAsync({"python3", helper, msg.mode}, function(result)
    if result.exitCode ~= 0 then failure() end
  end)
end

local function save()
  if not path then return false end
  local config = noctalia.json.encode({
    name = noctalia.getConfig("receiver_name") or "AirPlay",
    devices = noctalia.getConfig("allowed_devices") or {},
  })
  return config and noctalia.writeFile(path .. ".new", config) and noctalia.renameFile(path .. ".new", path)
end

function onConfigChanged()
  command({ mode = if save() then "Reload" else "Off" })
end

local function quote(value)
  return "'" .. value:gsub("'", "'\\''") .. "'"
end

local function start()
  if not save() then return false end
  for _, executable in ipairs({ "python3", "uxplay", "stdbuf" }) do
    if not noctalia.commandExists(executable) then return false end
  end
  noctalia.state.set("receiver", { mode = "Personal", state = "Starting" })
  return noctalia.runStream("exec python3 " .. quote(helper) .. " --config " .. quote(path), function(line)
    local event = noctalia.json.decode(line)
    if type(event) ~= "table" then return end
    noctalia.state.set("receiver", event)
    if event.code and event.code ~= "" then
      noctalia.osd.show("brand-apple", noctalia.tr("code", { code = event.code }))
    end
  end)
end

noctalia.state.watch("command", command)
if not start() then failure() end

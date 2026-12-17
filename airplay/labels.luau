--!nonstrict
local labels = {}

function labels.state(s)
  local key = if s.mode == "Discover" and s.state == "Listening" then "discovering"
    else string.lower(s.state):gsub(" ", "_")
  return noctalia.tr("state." .. key)
end

function labels.mode(mode)
  return noctalia.tr("mode." .. string.lower(mode))
end

function labels.title(s)
  return noctalia.tr("title", { name = s.name or "AirPlay" })
end

return labels

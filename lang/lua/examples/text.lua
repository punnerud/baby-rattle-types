-- baby: (name: text) -> text
local function label(name)
  return "seat " .. name
end
-- baby: (total: 0 <= self <= 1000, n: int, kind: text) -> int
local function rate(total, n, kind)
  if kind == "group" then
    return total // n -- want
  end
  return total
end

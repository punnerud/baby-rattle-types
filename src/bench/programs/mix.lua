local M = {}

-- baby: (n: 1 <= self <= 100000000) -> 0 <= self <= 1000002
function M.mix(n)
  local x = 1
  local total = 0
  local i = 1
  while i <= n do
    x = (x * 1103 + 12345) % 65536
    total = (total + x // 3) % 1000003
    i = i + 1
  end
  return total
end

return M

-- baby: (seat: {price: 0 <= self <= 1000, count: 1 <= self <= 10}) -> int
local function fa(seat)
  return seat.price // seat.count
end
-- baby: (seat: {price: int, count: int}) -> int
local function fb(seat)
  return seat.price // seat.count -- want
end
-- baby: (seat: {price: 0 <= self <= 1000, count: 1 <= self <= 10}) -> int
local function fd(seat)
  return fa(seat)
end
-- baby: (seat: {price: 0 <= self <= 1000, count: 0 <= self <= 10}) -> 0 <= self <= 1000
local function fe(seat)
  if seat.count > 0 then
    return seat.price // seat.count
  end
  return 0
end

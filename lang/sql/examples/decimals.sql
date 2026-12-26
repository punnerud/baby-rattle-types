-- rattle:type Price = 0.00 <= self <= 1000.00

-- rattle: (price: Price, seats: 0 <= self <= 100) -> 0.00 <= self <= 125000.00
create function with_tax(price numeric, seats int) returns numeric language plpgsql as $$
declare
  total numeric := 0;
begin
  total := price * seats;
  return round(total * 1.25, 2);
end; $$;

-- rattle: (price: Price, off: Price) -> Price
create function reduced(price numeric, off numeric) returns numeric language plpgsql as $$
begin
  return price - off; -- want
end; $$;

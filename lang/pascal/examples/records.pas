unit records;
interface
type TSeat = record price, count: Integer; end;
implementation
// baby: (seat: {price: 0 <= self <= 1000, count: 1 <= self <= 10}) -> int
function Fa(const seat: TSeat): Integer;
begin
  Result := seat.price div seat.count;
end;
// baby: (seat: {price: int, count: int}) -> int
function Fb(const seat: TSeat): Integer;
begin
  Result := seat.price div seat.count; // want
end;
// baby: (seat: {price: 0 <= self <= 1000, count: 1 <= self <= 10}) -> int
function Fc(var seat: TSeat): Integer; // want
begin
  seat.count := 0;
  Result := seat.price div seat.count;
end;
// baby: (seat: {price: 0 <= self <= 1000, count: 1 <= self <= 10}) -> int
function Fd(const seat: TSeat): Integer;
begin
  Result := Fa(seat);
end;
end.

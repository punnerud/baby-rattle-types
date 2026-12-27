unit Mix;

{$mode objfpc}

interface

function Run(n: Integer): Integer;

implementation

// baby: (n: 1 <= self <= 100000000) -> 0 <= self <= 1000002
function Run(n: Integer): Integer;
var
  x, total, i: Integer;
begin
  x := 1;
  total := 0;
  i := 1;
  while i <= n do
  begin
    x := (x * 1103 + 12345) mod 65536;
    total := (total + x div 3) mod 1000003;
    i := i + 1;
  end;
  Result := total;
end;

end.

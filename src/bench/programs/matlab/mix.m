1;

% baby: (n: 1 <= self <= 100000000) -> 0 <= self <= 1000002
function total = mix(n)
  x = 1;
  total = 0;
  i = 1;
  while i <= n
    x = mod(x * 1103 + 12345, 65536);
    total = mod(total + floor(x / 3), 1000003);
    i = i + 1;
  end
end

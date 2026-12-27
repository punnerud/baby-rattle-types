# baby: (n: 1 <= self <= 100000000) -> 0 <= self <= 1000002
function mix(n::Int)
    x = 1
    total = 0
    i = 1
    while i <= n
        x = (x * 1103 + 12345) % 65536
        total = (total + div(x, 3)) % 1000003
        i += 1
    end
    total
end

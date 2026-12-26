# rattle:type Price = 0.00 <= self <= 1000.00

# rattle: (price: Price, count: 0 <= self <= 100) -> 0.00 <= self <= 125000.00
function Get-WithTax([decimal]$price, [int]$count) {
    return [math]::Round($price * $count * [decimal]1.25, 2)
}

# rattle: (price: Price, off: Price) -> Price
function Get-Reduced([decimal]$price, [decimal]$off) {
    return $price - $off # want
}

# Decimals

Write the condition with decimals, and the value is counted exactly:

```python
# rattle:type Price = 0.00 <= self <= 1000.00

# rattle: (price: Price, count: 0 <= self <= 100) -> 0.00 <= self <= 125000.00
def with_tax(price, count):
    return round(price * count * Decimal("1.25"), 2)
```

`0.00` says that the value has at most two decimals. `decimal(2)` says only that.

| Language | Type | Written out | Rounded |
|---|---|---|---|
| Python | `Decimal` | `Decimal("1.25")` | `round(x, 2)` |
| C# | `decimal` | `1.25m` | `Math.Round(x, 2)`, `Math.Round(x, 2, MidpointRounding.AwayFromZero)` |
| Java | `BigDecimal` | `new BigDecimal("1.25")` | `x.setScale(2, RoundingMode.HALF_UP)` |
| Kotlin | `BigDecimal` | `BigDecimal("1.25")` | `x.setScale(2, RoundingMode.HALF_UP)` |
| Scala | `BigDecimal` | `BigDecimal("1.25")` | `x.setScale(2, BigDecimal.RoundingMode.HALF_UP)` |
| Ruby | `BigDecimal` | `BigDecimal("1.25")` | `x.round(2)`, `floor(2)`, `truncate(2)` |
| PowerShell | `[decimal]` | `[decimal]1.25` | `[math]::Round($x, 2)` |

- `double` and `float` are refused, for 0.1 is not in them. In the other languages, count in the smallest unit, such as cents.
- `+ - *` and comparisons are exact. More decimals than the line says is a problem: round where you mean to.
- `/` is refused, for it rounds by itself. In Java and Kotlin, `a.divide(b, 2, RoundingMode.HALF_UP)` is read.
- Java and Kotlin: `2.0` does not equal `2.00`, so `equals` (and Kotlin's `==`) is refused. Write `a.compareTo(b) == 0`.
- PowerShell: `[decimal]0.1` is a double first, and becomes 0.1000000000000000055. Only numbers that a double holds exactly are read, such as `[decimal]1.25`.
- Python, C#, PowerShell and Scala keep 28 or 34 digits. A result that may have more is a problem. In Python the usual context is taken for granted.
- In Python and Ruby nothing in the code says that a parameter is a decimal. There the line is a promise that the caller keeps.

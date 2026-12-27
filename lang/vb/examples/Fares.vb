Public Module Fares
    ' baby: (base: Money, off: Percent) -> Money
    Public Function Fare(base As Integer, off As Integer) As Integer
        Return base * (100 - off) \ 100
    End Function

    ' baby: (total: Money, seats: Seats) -> int
    Public Function PerSeat(total As Integer, seats As Integer) As Integer
        Return total \ seats
    End Function

    ' baby: (sold: Count, seats: Seats) -> Percent
    Public Function Fill(sold As Integer, seats As Integer) As Integer
        If sold >= seats Then Return 100
        Return Math.Min(100, sold * 100 \ seats)
    End Function

    ' baby: (start: Hour, hours: Count) -> Hour
    Public Function Arrival(start As Integer, hours As Integer) As Integer
        Return (start + hours) Mod 24
    End Function

    ' baby: (base: Money, people: int) -> int
    Public Function Share(base As Integer, people As Integer) As Integer
        If people > 500 Then
            Return 0
        End If
        Return PerSeat(Fare(base, 50), people) ' want
    End Function

    ' baby: (total: Money, people: int) -> int
    Public Function Split(total As Integer, people As Integer) As Integer
        Return total \ people ' want
    End Function
End Module

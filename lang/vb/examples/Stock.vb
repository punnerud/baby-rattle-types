Public Module Stock
    ' baby: (xs: [Money], i: int) -> int
    Public Function At(xs As Integer(), i As Integer) As Integer
        If i < 0 OrElse i >= xs.Length Then Return -1
        Return xs(i)
    End Function

    ' baby: (xs: [Money]) -> int
    Public Function Best(xs As Integer()) As Integer
        Dim most As Integer = 0
        For Each x As Integer In xs
            If x > most Then most = x
        Next
        Return most
    End Function

    ' baby: (xs: [Money]) -> int
    Public Function Capped(xs As Integer()) As Integer
        Dim sum As Integer = 0
        For i As Integer = 0 To xs.Length - 1
            If sum <= 1000000 Then
                sum += xs(i)
            End If
        Next
        Return sum
    End Function

    ' baby: (hours: Hour) -> 0 <= self <= 3
    Public Function PartOfDay(hours As Integer) As Integer
        Select Case hours
            Case 0 To 5
                Return 0
            Case 6, 7, 8, 9, 10, 11
                Return 1
            Case Is < 18
                Return 2
            Case Else
                Return 3
        End Select
    End Function

    ' baby: (xs: [Money]) -> int
    Public Function Last(xs As Integer()) As Integer
        Return xs(xs.Length - 1) ' want
    End Function

    ' baby: (sum: Money, xs: [Money]) -> int
    Public Function Mean(sum As Integer, xs As Integer()) As Integer
        Return sum \ xs.Length ' want
    End Function
End Module

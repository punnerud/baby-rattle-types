Public Module Mix
    ' baby: (n: 1 <= self <= 100000000) -> 0 <= self <= 1000002
    Public Function Run(n As Integer) As Integer
        Dim x As Integer = 1
        Dim total As Integer = 0
        Dim i As Integer = 1
        While i <= n
            x = (x * 1103 + 12345) Mod 65536
            total = (total + x \ 3) Mod 1000003
            i = i + 1
        End While
        Return total
    End Function
End Module

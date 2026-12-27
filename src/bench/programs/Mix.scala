object Mix {
  // baby: (n: 1 <= self <= 100000000) -> 0 <= self <= 1000002
  def mix(n: Int): Int = {
    var x = 1
    var total = 0
    var i = 1
    while (i <= n) {
      x = (x * 1103 + 12345) % 65536
      total = (total + x / 3) % 1000003
      i = i + 1
    }
    total
  }
}

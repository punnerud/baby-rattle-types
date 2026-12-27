# baby: (n: 1 <= self <= 100000000) -> 0 <= self <= 1000002
mix <- function(n) {
  x <- 1L
  total <- 0L
  i <- 1L
  while (i <= n) {
    x <- (x * 1103L + 12345L) %% 65536L
    total <- (total + x %/% 3L) %% 1000003L
    i <- i + 1L
  }
  total
}

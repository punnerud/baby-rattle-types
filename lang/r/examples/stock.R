# baby: (xs: [Money], i: int) -> int
at <- function(xs, i) {
  if (i < 1L || i > length(xs)) return(-1L)
  xs[i]
}

# baby: (xs: [Money]) -> int
best <- function(xs) {
  most <- 0L
  for (x in xs) {
    if (x > most) most <- x
  }
  most
}

# baby: (xs: [Money]) -> int
capped <- function(xs) {
  sum <- 0L
  for (i in seq_along(xs)) {
    if (sum <= 1000000L) sum <- sum + xs[i]
  }
  sum
}

# baby: (xs: [Money]) -> int
last <- function(xs) {
  xs[length(xs)] # want
}

# baby: (sum: Money, xs: [Money]) -> int
mean <- function(sum, xs) {
  sum %/% length(xs) # want
}

object Text {
// baby: (name: text) -> text
def label(name: String): String = {
  "seat " + name
}
// baby: (total: 0 <= self <= 1000, n: int, kind: text) -> int
def rate(total: Int, n: Int, kind: String): Int = {
  if (kind == "group") {
    total / n // want
  } else {
    total
  }
}
}

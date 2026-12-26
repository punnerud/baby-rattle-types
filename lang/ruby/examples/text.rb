# baby: (name: text) -> text
def label(name)
  "seat " + name
end
# baby: (total: 0 <= self <= 1000, n: int, kind: text) -> int
def rate(total, n, kind)
  if kind == "group"
    return total / n # want
  end
  total
end

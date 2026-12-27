; baby: (base: Money, off: Percent) -> Money
(defn fare [base off]
  (quot (* base (- 100 off)) 100))

; baby: (total: Money, seats: Seats) -> int
(defn each [total seats]
  (quot total seats))

; baby: (sold: Count, seats: Seats) -> Percent
(defn fill [sold seats]
  (if (>= sold seats)
    100
    (min 100 (quot (* sold 100) seats))))

; baby: (start: Hour, hours: Count) -> Hour
(defn arrival [start hours]
  (mod (+ start hours) 24))

; baby: (base: Money, people: int) -> int
(defn share [base people]
  (if (> people 500)
    0
    (each (fare base 50) people))) ; want

; baby: (total: Money, people: int) -> int
(defn split [total people]
  (quot total people)) ; want

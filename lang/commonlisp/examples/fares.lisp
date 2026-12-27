; baby: (base: Money, off: Percent) -> Money
(defun fare (base off)
  (floor (* base (- 100 off)) 100))

; baby: (total: Money, seats: Seats) -> int
(defun each (total seats)
  (floor total seats))

; baby: (sold: Count, seats: Seats) -> Percent
(defun filled (sold seats)
  (if (>= sold seats)
      100
      (min 100 (floor (* sold 100) seats))))

; baby: (start: Hour, hours: Count) -> Hour
(defun arrival (start hours)
  (mod (+ start hours) 24))

; baby: (base: Money, people: int) -> int
(defun share (base people)
  (if (> people 500)
      0
      (each (fare base 50) people))) ; want

; baby: (total: Money, people: int) -> int
(defun split (total people)
  (floor total people)) ; want

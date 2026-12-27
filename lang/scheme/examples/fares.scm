; baby: (base: Money, off: Percent) -> Money
(define (fare base off)
  (quotient (* base (- 100 off)) 100))

; baby: (total: Money, seats: Seats) -> int
(define (each total seats)
  (quotient total seats))

; baby: (sold: Count, seats: Seats) -> Percent
(define (fill sold seats)
  (if (>= sold seats)
      100
      (min 100 (quotient (* sold 100) seats))))

; baby: (start: Hour, hours: Count) -> Hour
(define (arrival start hours)
  (modulo (+ start hours) 24))

; baby: (base: Money, people: int) -> int
(define (share base people)
  (if (> people 500)
      0
      (each (fare base 50) people))) ; want

; baby: (total: Money, people: int) -> int
(define (split total people)
  (quotient total people)) ; want

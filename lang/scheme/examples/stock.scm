; baby: (xs: [Money], i: int) -> int
(define (at xs i)
  (if (or (< i 0) (>= i (vector-length xs)))
      -1
      (vector-ref xs i)))

; baby: (xs: [Money]) -> int
(define (best xs)
  (let loop ((i 0) (most 0))
    (if (= i (vector-length xs))
        most
        (loop (+ i 1) (max most (vector-ref xs i))))))

; baby: (xs: [Money]) -> int
(define (total xs)
  (fold + 0 xs))

; baby: (xs: [Money]) -> int
(define (large xs)
  (do ((i 0 (+ i 1))
       (n 0 (if (> (vector-ref xs i) 100) (+ n 1) n)))
      ((>= i (vector-length xs)) n)))

; baby: (xs: [Money]) -> int
(define (last-one xs)
  (vector-ref xs (- (vector-length xs) 1))) ; want

; baby: (sum: Money, xs: [Money]) -> int
(define (mean sum xs)
  (quotient sum (length xs))) ; want

; baby: (n: 1 <= self <= 100000000) -> 0 <= self <= 1000002
(define (mix n)
  (do ((i 1 (+ i 1))
       (x 1 (modulo (+ (* x 1103) 12345) 65536))
       (total 0 (modulo (+ total (quotient (modulo (+ (* x 1103) 12345) 65536) 3)) 1000003)))
      ((> i n) total)))

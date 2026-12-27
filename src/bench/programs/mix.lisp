; baby: (n: 1 <= self <= 100000000) -> 0 <= self <= 1000002
(defun mix (n)
  (let ((x 1) (total 0))
    (dotimes (i n total)
      (setf x (mod (+ (* x 1103) 12345) 65536))
      (setf total (mod (+ total (floor x 3)) 1000003)))))

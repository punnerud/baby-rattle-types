; baby: (xs: [Money], i: int) -> int
(defun at (xs i)
  (if (or (< i 0) (>= i (length xs)))
      -1
      (aref xs i)))

; baby: (xs: [Money]) -> int
(defun best (xs)
  (let ((most 0))
    (dolist (x xs most)
      (when (> x most)
        (setf most x)))))

; baby: (xs: [Money]) -> int
(defun total (xs)
  (reduce #'+ xs))

; baby: (xs: [Money]) -> int
(defun large (xs)
  (loop for x across xs count (> x 100)))

; baby: (xs: [Money]) -> int
(defun last-one (xs)
  (aref xs (1- (length xs)))) ; want

; baby: (sum: Money, xs: [Money]) -> int
(defun mean (sum xs)
  (floor sum (length xs))) ; want

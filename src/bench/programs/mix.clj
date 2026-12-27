; baby: (n: 1 <= self <= 100000000) -> 0 <= self <= 1000002
(defn mix [n]
  (loop [i 1 x 1 total 0]
    (if (> i n)
      total
      (let [y (mod (+ (* x 1103) 12345) 65536)]
        (recur (+ i 1) y (mod (+ total (quot y 3)) 1000003))))))

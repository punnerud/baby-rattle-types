; baby: (xs: [Money], i: int) -> int
(defn at [xs i]
  (if (or (neg? i) (>= i (count xs)))
    -1
    (nth xs i)))

; baby: (xs: [Money]) -> int
(defn best [xs]
  (loop [i 0 most 0]
    (if (< i (count xs))
      (recur (inc i) (max most (nth xs i)))
      most)))

; baby: (xs: [Money; n], n: 0 <= self <= 100) -> int
(defn dearest [xs n]
  (reduce max 0 xs))

; baby: (xs: [Money]) -> int
(defn best-reduced [xs]
  (->> xs
       (filter #(> % 100))
       (map (fn [x] (quot x 2)))
       (reduce max 0)))

; baby: (xs: [Money]) -> int
(defn last-one [xs]
  (nth xs (dec (count xs)))) ; want

; baby: (sum: Money, xs: [Money]) -> int
(defn mean [sum xs]
  (quot sum (count xs))) ; want

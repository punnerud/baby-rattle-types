package mix

// baby: (n: 1 <= self <= 100000000) -> 0 <= self <= 1000002
func Mix(n int32) int32 {
	x := int32(1)
	total := int32(0)
	i := int32(1)
	for i <= n {
		x = (x*1103 + 12345) % 65536
		total = (total + x/3) % 1000003
		i = i + 1
	}
	return total
}

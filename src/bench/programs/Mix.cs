public static class Mix {
    // baby: (n: 1 <= self <= 100000000) -> 0 <= self <= 1000002
    public static int Run(int n) {
        int x = 1, total = 0, i = 1;
        while (i <= n) {
            x = (x * 1103 + 12345) % 65536;
            total = (total + x / 3) % 1000003;
            i = i + 1;
        }
        return total;
    }
}

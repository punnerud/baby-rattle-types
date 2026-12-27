-- baby: (n: 1 <= self <= 100000000) -> 0 <= self <= 1000002
CREATE FUNCTION mix(n integer) RETURNS integer AS $$
DECLARE
  x integer := 1;
  total integer := 0;
BEGIN
  FOR i IN 1..n LOOP
    x := (x * 1103 + 12345) % 65536;
    total := (total + x / 3) % 1000003;
  END LOOP;
  RETURN total;
END;
$$ LANGUAGE plpgsql;

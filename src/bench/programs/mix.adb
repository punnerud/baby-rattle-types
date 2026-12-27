package body Mix is

   -- baby: (n: 1 <= self <= 100000000) -> 0 <= self <= 1000002
   function Run (N : Integer) return Integer is
      X     : Integer := 1;
      Total : Integer := 0;
   begin
      for I in 1 .. N loop
         X := (X * 1103 + 12345) mod 65536;
         Total := (Total + X / 3) mod 1000003;
      end loop;
      return Total;
   end Run;

end Mix;

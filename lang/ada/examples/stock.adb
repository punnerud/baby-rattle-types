package body Stock is

   type Prices is array (Positive range <>) of Integer;

   -- baby: (xs: [Money], i: int) -> int
   function At_Place (Xs : Prices; I : Integer) return Integer is
   begin
      if I < 1 or else I > Xs'Length then
         return -1;
      end if;
      return Xs (I);
   end At_Place;

   -- baby: (xs: [Money]) -> int
   function Best (Xs : Prices) return Integer is
      Most : Integer := 0;
   begin
      for I in Xs'Range loop
         if Xs (I) > Most then
            Most := Xs (I);
         end if;
      end loop;
      return Most;
   end Best;

   -- baby: (xs: [Money]) -> int
   function Capped (Xs : Prices) return Integer is
      Sum : Integer := 0;
      I   : Integer := 1;
   begin
      while I <= Xs'Length loop
         if Sum <= 1_000_000 then
            Sum := Sum + Xs (I);
         end if;
         exit when I = Xs'Length;
         I := I + 1;
      end loop;
      return Sum;
   end Capped;

   -- baby: (xs: [Money]) -> int
   function Last (Xs : Prices) return Integer is
   begin
      return Xs (Xs'Length); -- want
   end Last;

   -- baby: (sum: Money, xs: [Money]) -> int
   function Mean (Sum : Integer; Xs : Prices) return Integer is
   begin
      return Sum / Xs'Length; -- want
   end Mean;

end Stock;

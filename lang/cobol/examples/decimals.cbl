      * rattle:type Price = 0.00 <= self <= 1000.00

      * rattle: (price: Price, seats: 0 <= self <= 100) -> 0.00 <= self <= 125000.00
       IDENTIFICATION DIVISION.
       PROGRAM-ID. WITH-TAX.
       DATA DIVISION.
       LINKAGE SECTION.
       01 PRICE PIC S9(7)V99.
       01 SEATS PIC 9(3).
       01 TOTAL PIC S9(7)V99.
       PROCEDURE DIVISION USING PRICE SEATS TOTAL.
           COMPUTE TOTAL ROUNDED = PRICE * SEATS * 1.25.
           GOBACK.
       END PROGRAM WITH-TAX.

      * rattle: (price: Price, off: Price) -> Price
       IDENTIFICATION DIVISION.
       PROGRAM-ID. REDUCED.
       DATA DIVISION.
       LINKAGE SECTION.
       01 PRICE PIC S9(7)V99.
       01 OFF PIC S9(7)V99.
       01 REST PIC 9(7)V99.
       PROCEDURE DIVISION USING PRICE OFF REST.
           COMPUTE REST = PRICE - OFF. *> want
           GOBACK.
       END PROGRAM REDUCED.

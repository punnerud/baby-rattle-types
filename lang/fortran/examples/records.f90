module records
  implicit none
  type :: seat
    integer :: price, count
  end type seat
contains
  ! baby: (s: {price: Money, count: 1 <= self <= 10}) -> int
  integer function each_of(s)
    type(seat), intent(in) :: s
    each_of = s%price / s%count
  end function each_of

  ! baby: (s: {price: Money, count: int}) -> int
  integer function split_of(s)
    type(seat), intent(in) :: s
    split_of = s%price / s%count ! want
  end function split_of

  ! baby: (s: {price: Money, count: 1 <= self <= 10}) -> int
  integer function half_of(s)
    type(seat), intent(in) :: s
    half_of = each_of(s) / 2
  end function half_of
end module records

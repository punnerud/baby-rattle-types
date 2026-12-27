module mix_
  implicit none
contains

  ! baby: (n: 1 <= self <= 100000000) -> 0 <= self <= 1000002
  integer function mix(n)
    integer, intent(in) :: n
    integer :: x
    integer :: i
    x = 1
    mix = 0
    do i = 1, n
      x = mod(x * 1103 + 12345, 65536)
      mix = mod(mix + x / 3, 1000003)
    end do
  end function
end module

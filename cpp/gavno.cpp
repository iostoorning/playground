#include "zalupe.hpp"
#include <iostream>
#include <cassert>

int main() {
    using models::Driver;
    using models::Customer;

    Driver d(1, 1234567890LL, "ivan_petrov", 34, 10, 4.75, "Moscow", "2026-01-01T00:00:00Z", "2026-01-02T00:00:00Z");
    assert(d.id() == 1);
    assert(d.autoInfo() == 1234567890LL);
    assert(d.name() == "ivan_petrov");
    assert(d.getAge() == 34);
    assert(d.experience() == 10);
    assert(std::abs(d.getRating() - 4.75) < 1e-9);
    d.setLocation("Saint Petersburg");
    assert(d.getLocation() == "Saint Petersburg");

    Customer c(2, "+79270001122", "anna_k");
    assert(c.id() == 2);
    assert(c.phone() == "+79270001122");
    assert(c.name() == "anna_k");

    std::cout << "Driver: " << d.to_string() << "\n";
    std::cout << "Customer: " << c.to_string() << "\n";
    std::cout << "All tests passed.\n";
    return 0;
}

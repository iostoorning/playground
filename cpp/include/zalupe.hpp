#ifndef ZALUPE_HPP
#define ZALUPE_HPP

#include <cstdint>
#include <string>
#include <sstream>

namespace models {

class Driver {
public:
    Driver() = default;
    Driver(int64_t id, int64_t autoInfo, std::string username, uint16_t age,
           int experience, double rating, std::string location,
           std::string createdAt = {}, std::string updatedAt = {})
        : driver_id(id), auto_info(autoInfo), username(std::move(username)),
          age(age), exp(experience), rating(rating), location(std::move(location)),
          created_at(std::move(createdAt)), updated_at(std::move(updatedAt)) {}

    int64_t id() const { return driver_id; }
    int64_t autoInfo() const { return auto_info; }
    const std::string& name() const { return username; }
    uint16_t getAge() const { return age; }
    int experience() const { return exp; }
    double getRating() const { return rating; }
    const std::string& getLocation() const { return location; }
    const std::string& createdAt() const { return created_at; }
    const std::string& updatedAt() const { return updated_at; }

    void setLocation(const std::string& loc) { location = loc; }
    void setRating(double r) { rating = r; }

    std::string to_string() const {
        std::ostringstream ss;
        ss << "Driver(id=" << driver_id
           << ", username=" << username
           << ", auto_info=" << auto_info
           << ", age=" << age
           << ", exp=" << exp
           << ", rating=" << rating
           << ", location=" << location
           << ", created_at=" << created_at
           << ", updated_at=" << updated_at
           << ")";
        return ss.str();
    }

private:
    int64_t driver_id{};
    int64_t auto_info{};
    std::string username;
    uint16_t age{};
    int exp{};
    double rating{};
    std::string location;
    std::string created_at;
    std::string updated_at;
};

class Customer {
public:
    Customer() = default;
    Customer(int64_t id, std::string phoneNumber, std::string username,
             std::string createdAt = {}, std::string updatedAt = {})
        : customer_id(id), phone_number(std::move(phoneNumber)), username(std::move(username)),
          created_at(std::move(createdAt)), updated_at(std::move(updatedAt)) {}

    int64_t id() const { return customer_id; }
    const std::string& phone() const { return phone_number; }
    const std::string& name() const { return username; }
    const std::string& createdAt() const { return created_at; }
    const std::string& updatedAt() const { return updated_at; }

    void setPhone(const std::string& p) { phone_number = p; }

    std::string to_string() const {
        std::ostringstream ss;
        ss << "Customer(id=" << customer_id
           << ", username=" << username
           << ", phone=" << phone_number
           << ", created_at=" << created_at
           << ", updated_at=" << updated_at
           << ")";
        return ss.str();
    }

private:
    int64_t customer_id{};
    std::string phone_number;
    std::string username;
    std::string created_at;
    std::string updated_at;
};

} // namespace models

#endif // ZALUPE_HPP

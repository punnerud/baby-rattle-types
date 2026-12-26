#include <map>
#include <string>

// baby: (prices: [text: Money], name: text) -> Money
int price(const std::map<std::string, int>& prices, const std::string& name) {
    if (prices.contains(name)) { return prices.at(name); }
    return 0;
}

// baby: (prices: [text: Money], name: text) -> Money
int sure(const std::map<std::string, int>& prices, const std::string& name) {
    return prices.at(name); // want
}

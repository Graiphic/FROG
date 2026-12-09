#pragma once

#include "frog/sdk/runtime_contract.hpp"

#include <algorithm>
#include <bit>
#include <iterator>
#include <mutex>

namespace frog::sdk::runtime::compound_detail {

// Sorted, immutable pages for collections whose entries have no child
// authority. Updating a key replaces only its page and the page index.
class OrderedIntegers {
public:
    using Entry = std::pair<RuntimeValue, RuntimeValue>;
    using Word = std::uint64_t;
    struct Row { Word key, value; };
    struct Position { std::size_t page, offset; bool found; };
    using Page = std::vector<Row>;
    using Pages = std::vector<std::shared_ptr<const Page>>;

    static constexpr std::size_t ownedByteLimit = 16'000'000;
    static constexpr std::size_t pageSize = 64;

    static bool integer(const ValueType &type) noexcept {
        return (type.category == ValueCategory::SignedInteger ||
                type.category == ValueCategory::UnsignedInteger) &&
               (type.bitWidth == 8 || type.bitWidth == 16 ||
                type.bitWidth == 32 || type.bitWidth == 64);
    }

    static std::size_t maximumEntries(bool map) noexcept {
        return map ? 65'536 : 131'072;
    }

    static std::optional<Word> encode(const RuntimeValue &value, const ValueType &type) noexcept {
        if (!integer(type)) return {};
        if (type.category == ValueCategory::SignedInteger) {
            const auto *number = std::get_if<std::int64_t>(&value);
            if (!number) return {};
            if (type.bitWidth < 64) {
                const auto limit = std::int64_t{1} << (type.bitWidth - 1);
                if (*number < -limit || *number >= limit) return {};
            }
            return std::bit_cast<Word>(*number) ^ signBit;
        }
        const auto *number = std::get_if<Word>(&value);
        if (!number || (type.bitWidth < 64 && *number >= (Word{1} << type.bitWidth))) return {};
        return *number;
    }

    static RuntimeValue decode(Word word, const ValueType &type) noexcept {
        if (type.category == ValueCategory::SignedInteger)
            return std::bit_cast<std::int64_t>(word ^ signBit);
        return word;
    }

    static std::shared_ptr<const OrderedIntegers> create(const ValueType &key,
        const ValueType &value, bool map, std::span<const RuntimeValue> elements,
        std::span<const Entry> entries) {
        const auto count = map ? entries.size() : elements.size();
        if (count > maximumEntries(map)) return {};
        Page rows;
        rows.reserve(count);
        for (std::size_t i = 0; i < count; ++i) {
            const auto k = encode(map ? entries[i].first : elements[i], key);
            const auto v = map ? encode(entries[i].second, value) : std::optional<Word>{0};
            if (!k || !v) return {};
            rows.push_back({*k, *v});
        }
        // Stable ordering retains the last mapped value of a duplicate key.
        std::stable_sort(rows.begin(), rows.end(), byKey);
        std::size_t unique = 0;
        for (const auto row : rows) {
            if (!unique || rows[unique - 1].key != row.key) rows[unique++] = row;
            else if (map) rows[unique - 1] = row;
        }
        Pages pages;
        pages.reserve((unique + pageSize - 1) / pageSize);
        for (std::size_t offset = 0; offset < unique; offset += pageSize) {
            const auto end = (std::min)(offset + pageSize, unique);
            pages.push_back(std::make_shared<const Page>(rows.begin() + offset, rows.begin() + end));
        }
        return make(std::move(pages), unique, map);
    }

    std::size_t size() const noexcept { return size_; }
    std::size_t bytes() const noexcept { return bytes_; }

    Position find(Word key) const noexcept {
        if (pages_.empty()) return {0, 0, false};
        const auto foundPage = std::lower_bound(pages_.begin(), pages_.end(), key,
            [](const auto &page, Word word) { return page->back().key < word; });
        const auto page = foundPage == pages_.end() ? std::prev(foundPage) : foundPage;
        const auto &rows = **page;
        const auto row = std::lower_bound(rows.begin(), rows.end(), Row{key, 0}, byKey);
        return {static_cast<std::size_t>(page - pages_.begin()),
                static_cast<std::size_t>(row - rows.begin()), row != rows.end() && row->key == key};
    }

    Word mapped(Position pos) const noexcept { return (*pages_[pos.page])[pos.offset].value; }
    Word extreme(bool maximum) const noexcept {
        return maximum ? pages_.back()->back().key : pages_.front()->front().key;
    }

    std::shared_ptr<const OrderedIntegers> edit(Word key, std::optional<Word> value, bool map) const {
        const auto pos = find(key);
        const auto size = size_ + std::size_t(value && !pos.found) - std::size_t(!value && pos.found);
        if (size > maximumEntries(map) || (!value && !pos.found)) return {};
        if (pages_.empty())
            return make({std::make_shared<const Page>(Page{{key, *value}})}, size, map);
        const auto &old = *pages_[pos.page];
        Page page;
        page.reserve(old.size() + std::size_t(value && !pos.found) - std::size_t(!value && pos.found));
        page.insert(page.end(), old.begin(), old.begin() + pos.offset);
        if (value) page.push_back({key, *value});
        page.insert(page.end(), old.begin() + pos.offset + std::size_t(pos.found), old.end());
        Pages pages;
        pages.reserve(pages_.size() + std::size_t(page.size() > pageSize) - std::size_t(page.empty()));
        pages.insert(pages.end(), pages_.begin(), pages_.begin() + pos.page);
        if (page.size() > pageSize) {
            const auto middle = page.begin() + page.size() / 2;
            pages.push_back(std::make_shared<const Page>(page.begin(), middle));
            pages.push_back(std::make_shared<const Page>(middle, page.end()));
        } else if (!page.empty()) {
            pages.push_back(std::make_shared<const Page>(std::move(page)));
        }
        pages.insert(pages.end(), pages_.begin() + pos.page + 1, pages_.end());
        return make(std::move(pages), size, map);
    }

    std::span<const RuntimeValue> elements(const ValueType &key) const {
        std::call_once(projection_, [&] {
            std::vector<RuntimeValue> elements;
            elements.reserve(size_);
            for (const auto &page : pages_)
                for (const auto row : *page) elements.push_back(decode(row.key, key));
            elements_ = std::move(elements);
        });
        return elements_;
    }

    std::span<const Entry> entries(const ValueType &key, const ValueType &value) const {
        std::call_once(projection_, [&] {
            std::vector<Entry> entries;
            entries.reserve(size_);
            for (const auto &page : pages_)
                for (const auto row : *page) entries.emplace_back(decode(row.key, key), decode(row.value, value));
            entries_ = std::move(entries);
        });
        return entries_;
    }

private:
    static constexpr Word signBit = Word{1} << 63;
    static bool byKey(Row a, Row b) noexcept { return a.key < b.key; }

    static std::shared_ptr<const OrderedIntegers> make(Pages pages, std::size_t size, bool map) {
        // Include all retained pages and reserve the compatibility projection
        // up front. Sharing never credits an allocation twice within a value,
        // and inventory can conservatively charge each independently live root.
        const auto bytes = 256 + pages.capacity() * sizeof(Pages::value_type) +
            pages.size() * 64 + size * (sizeof(Row) + (map ? sizeof(Entry) : sizeof(RuntimeValue)));
        if (bytes > ownedByteLimit - 256) return {};
        return std::shared_ptr<const OrderedIntegers>(new OrderedIntegers(std::move(pages), size, bytes));
    }

    OrderedIntegers(Pages pages, std::size_t size, std::size_t bytes)
        : pages_(std::move(pages)), size_(size), bytes_(bytes) {}
    const Pages pages_;
    const std::size_t size_, bytes_;
    mutable std::once_flag projection_;
    mutable std::vector<RuntimeValue> elements_;
    mutable std::vector<Entry> entries_;
};

} // namespace frog::sdk::runtime::compound_detail

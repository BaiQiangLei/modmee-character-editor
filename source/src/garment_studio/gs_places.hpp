// SPDX-License-Identifier: GPL-3.0-or-later
// The places of the page "Import a garment file": the player's own folders and the drives (0.42.5). Until 0.42.4 the game's
// thread asked for them at the click and every three seconds after it, one after the other: a click on that page once held
// the game for 8 seconds. Now each question runs by itself: a drive that does not answer is left out of the list, the others
// are there, and it is not asked again before it has answered. Game-free: tests/folders_beside.py.
#pragma once
#include <array>
#include <atomic>
#include <cstdint>
#include <filesystem>
#include <functional>
#include <memory>
#include <mutex>
#include <string>
#include <utility>
#include <vector>

namespace mgs::ui {

using PlaceList = std::vector<std::pair<std::string, std::filesystem::path>>;

class Places {
public:
    // What Windows is asked. Each of them can take any time.
    struct Asks {
        std::function<PlaceList()> folders;                    // Downloads, Documents, Desktop
        std::function<PlaceList(const PlaceList&)> imports;    // Modmee's own import folder in them, when it is there
        std::function<uint32_t()> letters;                     // the drive letters in use (bit 0: A)
        std::function<bool(int)> drive;                        // a drive to show: fixed or removable
        // 0.42.7: a question that still has no answer when it would be asked again, for the log (once in a game)
        std::function<void(const std::string&)> silent = {};
    };
    using Give = std::function<bool(std::function<void()>)>;   // false: there is no thread, the caller asks here and now
    static constexpr double AGAIN = 3000;                      // ms: asked again

    explicit Places(Asks a) : asks_(std::make_shared<const Asks>(std::move(a))) {}

    // The places known now. Never waits when `give` takes the work.
    PlaceList list(double now, const Give& give)
    {
        const auto b = board_;
        const auto a = asks_;
        if (due(folders_at_, now) && !under_way(b->folders_asked, folders_named_, "Windows' answer for Downloads, Documents and Desktop"))
            ask(give, [a, b] {
                Guard g{b->folders_asked};
                PlaceList f = a->folders();
                {
                    std::lock_guard lk(b->mx);
                    b->folders = f, b->folders_known = true;
                }
                PlaceList i = a->imports(f);  // (a look into Documents: after the folders are known)
                std::lock_guard lk(b->mx);
                b->imports = std::move(i);
            });
        if (due(letters_at_, now) && !under_way(b->letters_asked, letters_named_, "the question for the drive letters"))
            ask(give, [a, b] {
                Guard g{b->letters_asked};
                const uint32_t l = a->letters();
                std::lock_guard lk(b->mx);
                b->letters = l;
            });
        uint32_t letters = 0;
        {
            std::lock_guard lk(b->mx);
            letters = b->letters;
        }
        for (int i = 0; i < 26; ++i)
            if (letters >> i & 1 && due(drive_at_[size_t(i)], now) &&
                !under_way(b->drive_asked[size_t(i)], drive_named_[size_t(i)], std::string("drive ") + char('A' + i) + ":"))
                ask(give, [a, b, i] {
                    Guard g{b->drive_asked[size_t(i)]};
                    const bool show = a->drive(i);
                    std::lock_guard lk(b->mx);
                    b->shown = show ? b->shown | 1u << i : b->shown & ~(1u << i);
                });
        PlaceList out;
        std::lock_guard lk(b->mx);
        out = b->folders;
        out.insert(out.end(), b->imports.begin(), b->imports.end());
        for (int i = 0; i < 26; ++i)
            if (b->letters & b->shown & 1u << i)
                out.push_back({std::string("Drive ") + char('A' + i) + ":", std::filesystem::path(std::string(1, char('A' + i)) + ":\\")});
        return out;
    }
    // Has Windows named the player's own folders? The first one of the list is Downloads then.
    bool known() const
    {
        std::lock_guard lk(board_->mx);
        return board_->folders_known;
    }

private:
    struct Board {
        std::mutex mx;
        PlaceList folders, imports;
        uint32_t letters = 0, shown = 0;
        bool folders_known = false;
        std::atomic<bool> folders_asked{false}, letters_asked{false};
        std::array<std::atomic<bool>, 26> drive_asked{};
    };
    struct Guard {  // answered, or the question ended with an error: it may be asked again
        std::atomic<bool>& asked;
        ~Guard() { asked = false; }
    };
    static bool due(double& at, double now)
    {
        if (at >= 0 && now - at < AGAIN)
            return false;
        at = now;
        return true;
    }
    // Its last question has no answer yet: it is not asked a second time, and the log says so once.
    bool under_way(std::atomic<bool>& asked, bool& named, const std::string& what) const
    {
        if (!asked.exchange(true))
            return false;
        if (!std::exchange(named, true) && asks_->silent)
            asks_->silent(what);
        return true;
    }
    template <class F> static void ask(const Give& give, F job)
    {
        const auto safe = [job] {
            try {
                job();
            } catch (...) {
            }
        };
        if (!give(safe))
            safe();
    }
    std::shared_ptr<const Asks> asks_;
    std::shared_ptr<Board> board_ = std::make_shared<Board>();
    double folders_at_ = -1, letters_at_ = -1;
    bool folders_named_ = false, letters_named_ = false;
    std::array<bool, 26> drive_named_{};
    std::array<double, 26> drive_at_ = [] {
        std::array<double, 26> a;
        a.fill(-1);
        return a;
    }();
};

}  // namespace mgs::ui

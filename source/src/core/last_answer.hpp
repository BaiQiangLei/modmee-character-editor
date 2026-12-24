#pragma once
#include <atomic>
#include <chrono>
#include <cstdint>
#include <memory>
#include <optional>
#include <thread>
#include <utility>

namespace modmee {
// What a page of F5 shows of the player's own files (0.42.5). The page draws the last answer, and the files are looked at
// again beside the game (a thread of Asker's). One look at a time: a disk that does not answer is not asked a second time.
// `about` says whose files they are (a character): an answer about somebody else is dropped, and so is one that was asked
// for before the mod changed the files itself.
template <class T> class LastAnswer {
    struct Box {
        std::optional<T> got;
        std::atomic<bool> over{false};  // the look is done: from here on `got` belongs to the one who asked
    };
    std::shared_ptr<Box> box;  // the look on its way (its thread holds the box too)
    uint64_t asked=0, shown=0;
    bool known=false;
public:
    // The mod has read the files itself just now, after a change of its own: a look on its way is older than that.
    void own(uint64_t about) { box.reset(); known=true; shown=about; }
    // The files were changed: the look on its way may have missed it.
    void again() { box.reset(); }
    // There is nothing to show about them yet.
    bool reading(uint64_t about) const { return !known || shown!=about; }
    bool on_its_way() const { return box!=nullptr; }
    uint64_t asked_about() const { return asked; }

    // look() runs on another thread: it reads files and touches nothing else. False: nobody can do that (no thread).
    template <class Give, class Look> bool ask(uint64_t about, Give&& give, Look look) {
        auto b=std::make_shared<Box>();
        if (!give([b,look=std::move(look)]() mutable {
            try { b->got.emplace(look()); } catch (...) { /* no answer: asked again later */ }
            b->over.store(true,std::memory_order_release);
        })) return false;
        box=std::move(b);
        asked=about;
        return true;
    }
    // The answer, once, when it is there. most: so long the caller waits for it at the most. It looks again and again until
    // then: Windows' own timed waits may take 15 ms where 4 were asked for.
    std::optional<T> take(uint64_t about, std::chrono::microseconds most={}) {
        if (!box) return {};
        if (asked!=about) { box.reset(); return {}; }
        if (!box->over.load(std::memory_order_acquire)) {
            if (most.count()<=0) return {};
            const auto end=std::chrono::steady_clock::now()+most;
            while (!box->over.load(std::memory_order_acquire)) {
                if (std::chrono::steady_clock::now()>=end) return {};
                std::this_thread::yield();
            }
        }
        std::optional<T> got=std::move(box->got);
        box.reset();
        if (got) { known=true; shown=about; }
        return got;
    }
};
}
